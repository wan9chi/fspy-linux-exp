"""§4.1 sigaltstack virtualization (#1106) probes."""
import glob
import os
import re
import subprocess

from core import Probe, SimpleProbe, Skip, judge_keys, maps_ok, read, sha, short, tail

ESBUILD_VERSION = "0.28.2"
TSGO_VERSION = "7.0.0-dev.20260707.2"
TYPEFEST_TAG = "v4.41.0"  # sindresorhus/type-fest, pure type-level TypeScript


class RustOverflow(Probe):
    section = "4.1"
    why = "std's SA_ONSTACK SIGSEGV handler now runs on the runtime's stack"
    rule = "same 'has overflowed its stack' message (thread name) and SIGABRT as untracked"
    compare = ("status", "msg")

    def __init__(self, where):
        self.where = where
        self.name = "rust-overflow-" + where

    def prepare(self, ctx):
        self.bin = ctx.build_rust("overflow", "overflow.rs")

    def run(self, ctx, mode, i, rd):
        r = ctx.run([self.bin, self.where], mode, rd, timeout=120)
        m = re.search(r"thread '([^']*)'(?: \(\d+\))? has overflowed its stack", r.err)
        return {"status": r.status, "msg": ("overflowed: thread '%s'" % m.group(1)) if m else "no message",
                "err_tail": tail(r.err, 300)}

    def judge_base(self, ctx, obs):
        if obs["status"] != "signal:ABRT" or obs["msg"] == "no message":
            return "untracked did not overflow as expected"

    def brief(self, obs):
        return "%s, %s" % (obs.get("status"), obs.get("msg"))


class GoBurn(SimpleProbe):
    name = "go-preempt"
    section = "4.1"
    why = "Go installs a stack per M and calls sigaltstack in its handlers; async preemption (SIGURG)"
    rule = "same output (checksum, ticks and GCs happened) and exit as untracked; inherently timed (~10 s), timeout 600 s"
    timeout = 600

    def prepare(self, ctx):
        self.bin = ctx.build_go("goburn", "goburn")
        self.iters = os.environ.get("GATEB_GOBURN_ITERS", "8000000000")

    def argv(self, ctx, rd):
        return [self.bin, self.iters]


class Esbuild(Probe):
    name = "esbuild-bundle"
    section = "4.1"
    why = "Go runtime (esbuild) under the virtual sigaltstack"
    rule = "exit 0 and byte-identical bundle as untracked"
    compare = ("status", "bundle")
    timeout = 300

    def prepare(self, ctx):
        node = ctx.need("node")
        d = ctx.npm_deps("esbuild", {"esbuild": ESBUILD_VERSION})
        bins = glob.glob(os.path.join(d, "node_modules/@esbuild/linux-*/bin/esbuild"))
        if not bins:
            raise Skip("no native esbuild binary for this platform in %s" % d)
        self.bin = bins[0]
        self.app = os.path.join(ctx.deps, "app-1500")
        if not os.path.exists(os.path.join(self.app, "src/app.tsx")):
            subprocess.run([node, os.path.join(ctx_src(), "js/gen-app.mjs"), self.app, "1500"], check=True)

    def run(self, ctx, mode, i, rd):
        out = os.path.join(rd, "out.js")
        r = ctx.run([self.bin, os.path.join(self.app, "src/app.tsx"), "--bundle", "--minify", "--outfile=" + out,
                     "--log-level=warning"], mode, rd, timeout=self.timeout)
        data = read(out, binary=True)
        return {"status": r.status, "bundle": sha(data) if data else "missing", "size": len(data or b""),
                "err_tail": tail(r.err, 300), "elapsed": r.elapsed}

    def brief(self, obs):
        return "%s bundle %s (%s B, %ss)" % (obs.get("status"), obs.get("bundle"), obs.get("size"), obs.get("elapsed"))


def ctx_src():
    from core import SRC
    return SRC


class Tsgo(Probe):
    name = "tsgo-typecheck"
    section = "4.1"
    why = "TypeScript 7's tsgo (Go) on a real repo"
    rule = "same exit status and diagnostics as untracked"
    compare = ("status", "diag")
    timeout = 600

    def prepare(self, ctx):
        git = ctx.need("git")
        d = ctx.npm_deps("tsgo", {"@typescript/native-preview": TSGO_VERSION})
        bins = glob.glob(os.path.join(d, "node_modules/@typescript/native-preview-linux-*/lib/tsgo"))
        if not bins:
            raise Skip("no native tsgo for this platform in %s" % d)
        self.bin = bins[0]
        repo = os.path.join(ctx.deps, "type-fest")  # untrusted data in its own dir; only read by tsgo
        if not os.path.exists(os.path.join(repo, "index.d.ts")):
            subprocess.run([git, "clone", "-q", "--depth", "1", "--branch", TYPEFEST_TAG,
                            "https://github.com/sindresorhus/type-fest", repo], check=True)
        self.commit = subprocess.run([git, "-C", repo, "rev-parse", "HEAD"], stdout=subprocess.PIPE).stdout.decode().strip()
        proj = os.path.join(ctx.deps, "tsgo-proj")
        os.makedirs(proj, exist_ok=True)
        import json
        with open(os.path.join(proj, "tsconfig.json"), "w") as f:
            json.dump({"compilerOptions": {"strict": True, "noEmit": True, "skipLibCheck": False, "target": "es2022",
                                           "module": "nodenext", "types": [], "lib": ["es2023"]},
                       "files": [os.path.join(repo, "index.d.ts")]}, f)
        self.proj = proj

    def run(self, ctx, mode, i, rd):
        r = ctx.run([self.bin, "-p", os.path.join(self.proj, "tsconfig.json"), "--pretty", "false", "--checkers", "4"],
                    mode, rd, timeout=self.timeout)
        diag = ctx.norm(r.out, rd).strip()
        return {"status": r.status, "diag": sha(diag), "diag_lines": len(diag.splitlines()), "commit": self.commit,
                "err_tail": tail(r.err, 300), "elapsed": r.elapsed}

    def brief(self, obs):
        return "%s, %s diagnostic lines (%ss)" % (obs.get("status"), obs.get("diag_lines"), obs.get("elapsed"))


class Asan(Probe):
    section = "4.1"
    why = "ASan unmaps whatever stack a query reports; its SEGV handler runs on its alternate stack"
    rule = "same ASan report kind (or clean 'ok') and exit status as untracked"
    compare = ("status", "asan", "out")

    def __init__(self, variant):
        self.variant = variant
        self.name = "asan-" + variant

    def prepare(self, ctx):
        try:
            self.bin = ctx.build_c("asan", "asan.c", ["-fsanitize=address", "-fno-omit-frame-pointer"])
        except Exception as e:  # noqa: BLE001
            raise Skip("ASan build failed (no ASan runtime for %s?): %s" % (ctx.cc, short(str(e), 200)))

    def run(self, ctx, mode, i, rd):
        # verify_asan_link_order=0 so main's LD_PRELOAD doesn't make ASan refuse to start; same for every mode
        r = ctx.run([self.bin, self.variant], mode, rd, timeout=120, env={"ASAN_OPTIONS": "verify_asan_link_order=0"})
        m = re.search(r"ERROR: AddressSanitizer: ([a-zA-Z-]+)", r.err)
        return {"status": r.status, "asan": m.group(1) if m else "none", "out": r.out.strip()[:40],
                "err_tail": tail(r.err, 400)}

    def judge_base(self, ctx, obs):
        if self.variant == "overflow" and obs["asan"] != "stack-overflow":
            return "untracked did not report a stack-overflow"

    def brief(self, obs):
        return "%s asan=%s %s" % (obs.get("status"), obs.get("asan"), obs.get("out"))


def kv(text):
    d = {}
    for tok in re.findall(r"(\w+)=([^\s]+)", text):
        d[tok[0]] = tok[1]
    return d


class Churn(Probe):
    name = "altstack-churn"
    section = "4.1"
    why = "stacks are reused after the owner exits"
    rule = "exit 0, every thread's signal handled; peak maps <= untracked x 1.5 + 200 (criterion 10)"
    timeout = 600

    def prepare(self, ctx):
        self.bin = ctx.build_c("altstack-churn", "altstack-churn.c")

    def run(self, ctx, mode, i, rd):
        r = ctx.run([self.bin, "20000", "200"], mode, rd, timeout=self.timeout)
        d = kv(r.out)
        info = kv(r.err)
        return {"status": r.status, "threads": d.get("threads"), "handled": d.get("handled"),
                "peak": int(d["peak"]) if "peak" in d else None, "first": d.get("first"), "last": d.get("last"),
                "on_registered": info.get("handler_on_registered_stack"), "elapsed": r.elapsed,
                "err_tail": tail(r.err, 300)}

    def judge(self, ctx, mode, obs, base, allr):
        v, note = judge_keys(("status", "threads", "handled"), obs, base)
        if v != "PASS":
            return v, note
        if not maps_ok(obs["peak"], base["peak"]):
            return "FAIL", "maps peak %s > untracked %s x 1.5 + 200" % (obs["peak"], base["peak"])
        if obs.get("on_registered") != base.get("on_registered"):
            return "D4", "handlers on the runtime's stack: on registered stack %s (untracked %s)" % (
                obs.get("on_registered"), base.get("on_registered"))
        return "PASS", ""

    def brief(self, obs):
        return "%s handled %s/%s, maps peak %s" % (obs.get("status"), obs.get("handled"), obs.get("threads"), obs.get("peak"))


class Race(Probe):
    name = "altstack-race64"
    section = "4.1"
    why = "lock-free list, takeover after tgkill ESRCH"
    rule = "5 runs: exit 0, no hang (watchdog 300 s), query always returns the stack just set (as untracked)"
    runs = 5
    timeout = 300

    def prepare(self, ctx):
        self.bin = ctx.build_c("altstack-race", "altstack-race.c")

    def run(self, ctx, mode, i, rd):
        r = ctx.run([self.bin, "10", "64", "200"], mode, rd, timeout=self.timeout)
        d = kv(r.out)
        return {"status": r.status, "done": d.get("done"), "query_mismatch": d.get("query_mismatch"),
                "signals": d.get("signals_handled_nonzero"), "maps_last": d.get("last"), "elapsed": r.elapsed,
                "err_tail": tail(r.err, 300)}

    compare = ("status", "done", "query_mismatch", "signals")

    def brief(self, obs):
        return "%s done=%s mismatch=%s (%ss)" % (obs.get("status"), obs.get("done"), obs.get("query_mismatch"), obs.get("elapsed"))


class Fork500(Probe):
    name = "fork500"
    section = "4.1"
    why = "fork children don't reuse inherited stacks"
    rule = "all 500 children exit 0; parent and child maps peaks <= untracked x 1.5 + 200"
    timeout = 600

    def prepare(self, ctx):
        self.bin = ctx.build_c("fork500", "fork500.c")

    def run(self, ctx, mode, i, rd):
        data = os.path.join(rd, "data.txt")
        with open(data, "w") as f:
            f.write("fork500 data\n")
        r = ctx.run([self.bin, "32", "500", data], mode, rd, timeout=self.timeout)
        d = kv(r.out)
        return {"status": r.status, "children_ok": d.get("children_ok"),
                "parent_peak": int(d["parent_peak"]) if "parent_peak" in d else None,
                "child_peak": int(d["child_peak"]) if "child_peak" in d else None, "elapsed": r.elapsed,
                "err_tail": tail(r.err, 300)}

    def judge(self, ctx, mode, obs, base, allr):
        v, note = judge_keys(("status", "children_ok"), obs, base)
        if v != "PASS":
            return v, note
        for k in ("parent_peak", "child_peak"):
            if not maps_ok(obs[k], base[k]):
                return "FAIL", "%s %s > untracked %s x 1.5 + 200" % (k, obs[k], base[k])
        return "PASS", ""

    def brief(self, obs):
        return "%s %s, maps parent %s child %s" % (obs.get("status"), obs.get("children_ok"), obs.get("parent_peak"),
                                                  obs.get("child_peak"))


class BlockSig(Probe):
    """NEW3 re-check: threads that block every signal and then trap (#1117 lends them an alternate stack)."""
    section = "4.1"
    why = "#1117: a thread blocking every signal is lent a runtime alternate stack when it traps"
    rule = "exit 0, every thread's trapped open/read worked; peak maps <= untracked x 1.5 + 200 (criterion 10); RSS recorded"
    timeout = 300

    def __init__(self, n):
        self.n = n
        self.name = "blocksig-threads%d" % n

    def prepare(self, ctx):
        self.bin = ctx.build_c("blocksig-threads", "blocksig-threads.c")

    def run(self, ctx, mode, i, rd):
        data = os.path.join(rd, "data.txt")
        with open(data, "w") as f:
            f.write("blocksig data\n")
        r = ctx.run([self.bin, str(self.n), data], mode, rd, timeout=self.timeout)
        d = kv(r.out)
        num = lambda k: int(d[k]) if k in d else None
        return {"status": r.status, "threads": d.get("threads"), "ok": d.get("ok"), "maps": num("maps"),
                "maps_after": num("maps_after"), "rss_kb": num("rss_kb"), "hwm_kb": num("hwm_kb"), "elapsed": r.elapsed,
                "err_tail": tail(r.err, 300)}

    def judge(self, ctx, mode, obs, base, allr):
        v, note = judge_keys(("status", "threads", "ok"), obs, base)
        if v != "PASS":
            return v, note
        if not maps_ok(obs["maps"], base["maps"]):
            return "FAIL", "maps peak %s > untracked %s x 1.5 + 200" % (obs["maps"], base["maps"])
        return "PASS", "maps %s (untracked %s, bound %d), RSS %s kB (untracked %s)" % (
            obs["maps"], base["maps"], int(base["maps"] * 1.5 + 200), obs["rss_kb"], base["rss_kb"])

    def brief(self, obs):
        return "%s ok %s/%s, maps %s after %s, rss %s kB" % (obs.get("status"), obs.get("ok"), obs.get("threads"),
                                                         obs.get("maps"), obs.get("maps_after"), obs.get("rss_kb"))


class D4Simple(SimpleProbe):
    """Output differences with the same exit are D4 (listed limits); crashes or exit changes fail."""

    def judge(self, ctx, mode, obs, base, allr):
        if obs["status"] != base["status"]:
            return "FAIL", "status: untracked=%s got=%s" % (base["status"], obs["status"])
        if obs["out"] != base["out"]:
            return "D4", "output differs: %s" % short(diff_lines(base["out"], obs["out"]), 300)
        return "PASS", ""


def diff_lines(a, b):
    al, bl = a.splitlines(), b.splitlines()
    out = []
    for i in range(max(len(al), len(bl))):
        x = al[i] if i < len(al) else "<none>"
        y = bl[i] if i < len(bl) else "<none>"
        if x != y:
            out.append("untracked[%s] vs [%s]" % (x, y))
    return "; ".join(out)


class VforkSas(D4Simple):
    name = "vfork-sigaltstack"
    section = "4.1"
    why = "listed limit: a vfork child's sigaltstack changes the parent's record"
    rule = "parent's next query as untracked, else the difference is recorded under D4; no crash"

    def prepare(self, ctx):
        self.bin = ctx.build_c("vfork-sas", "vfork-sas.c")

    def argv(self, ctx, rd):
        return [self.bin]


class NestedSas(Probe):
    name = "nested-autodisarm"
    section = "4.1"
    why = "Go adopts the reported stack; SS_AUTODISARM nesting"
    rule = ("every query's flags and whether the handler's sp lies in the reported stack as untracked; the reported "
            "stack itself being the runtime's (not the registered one) inside handlers is D4")
    compare = ("status",)

    def prepare(self, ctx):
        self.bin = ctx.build_c("nested-sas", "nested-sas.c")

    def run(self, ctx, mode, i, rd):
        r = ctx.run([self.bin], mode, rd, timeout=60)
        return {"status": r.status, "out": r.out.strip(), "err_tail": tail(r.err, 300)}

    @staticmethod
    def strip(out, keys):
        lines = []
        for l in out.splitlines():
            for k in keys:
                l = re.sub(r" %s=\S+" % k, "", l)
            lines.append(l)
        return "\n".join(lines)

    def judge(self, ctx, mode, obs, base, allr):
        if obs["status"] != base["status"]:
            return "FAIL", "status: untracked=%s got=%s" % (base["status"], obs["status"])
        a = self.strip(base["out"], ("reported", "sp_in_registered"))
        b = self.strip(obs["out"], ("reported", "sp_in_registered"))
        if a != b:
            return "FAIL", diff_lines(a, b)
        if obs["out"] != base["out"]:
            return "D4", diff_lines(base["out"], obs["out"])
        return "PASS", ""

    def brief(self, obs):
        return obs.get("status")


class Boehm(D4Simple):
    name = "boehm-gc-altstack"
    section = "4.1"
    why = "listed limits; Boehm GC scans registered alternate stacks during stop-the-world"
    rule = "same exit and output as untracked, else recorded under D4 (crash = FAIL)"

    def prepare(self, ctx):
        try:
            self.bin = ctx.build_c("boehm", "boehm.c", libs=["-lgc"])
        except Exception as e:  # noqa: BLE001
            raise Skip("Boehm GC (libgc-dev / gc-dev) not available: %s" % short(str(e), 160))

    def argv(self, ctx, rd):
        return [self.bin]


class Dotnet(D4Simple):
    name = "dotnet-hello"
    section = "4.1"
    why = "listed limits; the CLR registers alternate stacks per thread"
    rule = "same exit and output as untracked, else recorded under D4 (crash = FAIL)"
    timeout = 300

    def prepare(self, ctx):
        dn = os.environ.get("GATEB_DOTNET") or ctx.which("dotnet")
        if not dn:
            raise Skip("no dotnet (set GATEB_DOTNET to a dotnet with an SDK)")
        sdks = subprocess.run([dn, "--list-sdks"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout.decode().strip()
        if not sdks:
            raise Skip("%s has no SDK (--list-sdks empty), so no hello world can be built" % dn)
        d = os.path.join(ctx.deps, "dotnet-hello")
        env = {"DOTNET_CLI_TELEMETRY_OPTOUT": "1", "DOTNET_NOLOGO": "1"}
        if not glob.glob(os.path.join(d, "bin/Release/*/hello.dll")):
            ctx._sh([dn, "new", "console", "-o", d, "-n", "hello", "--force"], env=env, what="dotnet new")
            ctx._sh([dn, "build", "-c", "Release", d], env=env, what="dotnet build")
        self.dll = glob.glob(os.path.join(d, "bin/Release/*/hello.dll"))[0]
        self.dn = dn

    def argv(self, ctx, rd):
        return [self.dn, self.dll]

    def env(self, ctx, rd):
        return {"DOTNET_CLI_TELEMETRY_OPTOUT": "1"}


PROBES = [RustOverflow("main"), RustOverflow("thread"), GoBurn(), Esbuild(), Tsgo(), Asan("clean"), Asan("overflow"),
          Churn(), Race(), Fork500(), BlockSig(64), BlockSig(512), VforkSas(), NestedSas(), Boehm(), Dotnet()]
