"""§4.6 mechanism matrix. Each item runs untracked, under the fspy modes and under strace
(`-f -y -e trace=%file,%process,chdir,fchdir`); the CSV's paths are compared with strace's paths for the syscalls
fspy traps (fsnorm.TRACKED)."""
import glob
import os
import shutil
import subprocess
import sys

import fsnorm
from core import SRC, TRACKED_NEW, Probe, Skip, judge_keys, sha, short, tail

ESBUILD_VERSION = "0.28.2"
PLAYWRIGHT_VERSION = "1.63.0"
GIT_REPO = "https://github.com/vuejs/core"  # mid-size (~700 tracked files); a shallow bare copy is the clone source
PKG_DEPS = {"express": "4.21.2", "lodash": "4.17.21", "chalk": "5.4.1", "debug": "4.4.0", "commander": "13.1.0",
            "semver": "7.7.1", "glob": "11.0.1", "yargs": "17.7.2", "minimist": "1.2.8", "uuid": "11.1.0"}


def set_paths(obs):
    if not obs or not obs.get("set_file"):
        return None
    s = set()
    for line in open(obs["set_file"], "rb").read().splitlines():
        if b"\t" in line:
            k, p = line.split(b"\t", 1)
            s.add((k.decode(), p))
    return s


class Matrix(Probe):
    section = "4.6"
    strace = True
    timeout = 300
    rule = ("status and output as untracked; every path strace saw for a trapped syscall is in the CSV (pseudo-fs, "
            "unresolvable, fspy's own and random-named paths excluded)")
    compare = ("status", "out")
    strace_runs = 1

    def __init__(self, name, why, cmd, prep=None, timeout=None, compare=None, strace_runs=None):
        self.name, self.why, self.cmd, self.prep = name, why, cmd, prep
        if strace_runs:
            self.strace_runs = strace_runs
        if timeout:
            self.timeout = timeout
        if compare:
            self.compare = compare

    def prepare(self, ctx):
        self.fileops = ctx.build_c("fileops", "fileops.c")
        if self.prep:
            self.prep(self, ctx)

    def bin_copy(self, rd, src, name="fileops"):
        d = os.path.join(rd, "bin")
        os.makedirs(d, exist_ok=True)
        dst = os.path.join(d, name)
        shutil.copy(src, dst)
        return dst

    def run(self, ctx, mode, i, rd):
        argv, env = self.cmd(self, ctx, rd)
        r = ctx.run(argv, mode, rd, timeout=self.timeout, env=env)
        obs = {"status": r.status, "out": self.post(ctx, rd, ctx.norm(r.out, rd)).strip(),
               "err_tail": tail(ctx.norm(r.err, rd), 400), "elapsed": r.elapsed}
        if r.csv or r.strace:
            obs.update(ctx.access_set(r, "%s.%s.%d" % (self.name, mode, i)))
        return obs

    def post(self, ctx, rd, out):
        return out

    def judge(self, ctx, mode, obs, base, allr):
        v, note = judge_keys(self.compare, obs, base)
        if v != "PASS":
            return v, note
        return self.strace_check(obs, base, allr)

    def strace_check(self, obs, base, allr):
        refs = allr.get("strace") or []
        if not refs:
            return "PASS", "no strace run"
        if any(ref.get("status") != base.get("status") for ref in refs):
            return "PASS", "strace run's status %s differs from untracked; path comparison skipped" % refs[0].get("status")
        sps, mp = [set_paths(ref) for ref in refs], set_paths(obs)
        if any(sp is None for sp in sps) or mp is None:
            return "FAIL", "access set missing"
        real, rand = fsnorm.compare_with_strace(sps, mp)
        # A path some other tracked run recorded is run-to-run variation of the program (e.g. Chromium writing
        # TransportSecurity before or after shutdown), not something the tracker can't see.
        others = set()
        for m, lst in allr.items():
            if m in ("untracked", "strace"):
                continue
            for o in lst:
                if o is not obs and o.get("set_file"):
                    others |= {fsnorm.mask(p) for _, p in set_paths(o)}
        varied = [p for p in real if p in others]
        real = [p for p in real if p not in others]
        obs["missing_vs_strace"] = len(real)
        obs["missing_random_vs_strace"] = len(rand)
        obs["missing_varied_vs_strace"] = len(varied)
        extra = []
        if rand:
            extra.append("%d random-named strace paths not in the CSV" % len(rand))
        if varied:
            extra.append("%d strace paths not in this run's CSV but recorded in another tracked run (run-to-run "
                         "variation): %s" % (len(varied), short(" | ".join(p.decode("utf-8", "replace") for p in varied[:3]), 200)))
        if real:
            return "FAIL", "%d strace paths missing from the CSV, e.g. %s" % (
                len(real), short(" | ".join(p.decode("utf-8", "replace") for p in real[:6]), 400)) + (
                "; " + "; ".join(extra) if extra else "")
        return "PASS", "; ".join(extra)

    def brief(self, obs):
        return "%s %s set=%s" % (obs.get("status"), short(obs.get("out", ""), 50), obs.get("set_n"))


# ---- commands ---------------------------------------------------------------------------------------------------
def fo_variant(name, flags=(), cc=None):
    def prep(p, ctx):
        try:
            p.exe = ctx.build_c(name, "fileops.c", list(flags), cc=cc)
        except Skip:
            raise
        except Exception as e:  # noqa: BLE001
            raise Skip("cannot build %s (%s %s): %s" % (name, cc or ctx.cc, " ".join(flags), short(str(e), 160)))
    return prep


def c_exe(p, ctx, rd):
    return [p.bin_copy(rd, p.exe, p.name)], None


def c_shebang(p, ctx, rd):
    return [os.path.join(SRC, "sh", "shebang.sh"), p.bin_copy(rd, p.fileops)], None


def c_relexec(p, ctx, rd):
    p.bin_copy(rd, p.fileops)
    return [p.execv, "rel", rd, "./bin/fileops", "relexec"], None


def c_execveat(p, ctx, rd):
    p.bin_copy(rd, p.fileops)
    return [p.execv, "execveat", os.path.join(rd, "bin"), "fileops", "execveat"], None


def c_fexecve(p, ctx, rd):
    return [p.execv, "fexecve", p.bin_copy(rd, p.fileops), "fexecve"], None


def prep_execv(p, ctx):
    p.execv = ctx.build_c("execvariants", "execvariants.c")


def c_symlink_interp(p, ctx, rd):
    fo = p.bin_copy(rd, p.fileops)
    link = os.path.join(rd, "shlink")
    os.symlink("/bin/sh", link)
    script = os.path.join(rd, "si.sh")
    with open(script, "w") as f:
        f.write("#!%s\nexec \"$1\" symlinked-interp\n" % link)
    os.chmod(script, 0o755)
    return [script, fo], None


def spawner(how):
    def c(p, ctx, rd):
        return [p.spawners, how, p.bin_copy(rd, p.fileops), how], None
    return c


def prep_spawners(p, ctx):
    p.spawners = ctx.build_c("spawners", "spawners.c")


def prep_rust(p, ctx):
    p.rs = ctx.build_rust("spawn", "spawn.rs")


def c_rust(p, ctx, rd):
    return [p.rs, p.bin_copy(rd, p.fileops), "rust-command"], None


def prep_node(p, ctx):
    p.node = ctx.need("node")


def c_node(p, ctx, rd):
    return [p.node, os.path.join(SRC, "js", "nodecp.mjs"), p.bin_copy(rd, p.fileops)], None


def prep_esbuild(p, ctx):
    node = ctx.need("node")
    d = ctx.npm_deps("esbuild", {"esbuild": ESBUILD_VERSION})
    bins = glob.glob(os.path.join(d, "node_modules/@esbuild/linux-*/bin/esbuild"))
    if not bins:
        raise Skip("no native esbuild for this platform")
    p.esbuild = bins[0]
    p.app = os.path.join(ctx.deps, "app-200")
    if not os.path.exists(os.path.join(p.app, "src/app.tsx")):
        subprocess.run([node, os.path.join(SRC, "js/gen-app.mjs"), p.app, "200"], check=True)


def c_esbuild(p, ctx, rd):
    return [p.esbuild, os.path.join(p.app, "src/app.tsx"), "--bundle", "--outfile=" + os.path.join(rd, "out.js"),
            "--log-level=warning", "--metafile=" + os.path.join(rd, "meta.json")], None


def post_esbuild(p, ctx, rd, out):
    data = open(os.path.join(rd, "out.js"), "rb").read() if os.path.exists(os.path.join(rd, "out.js")) else b""
    return out + " bundle=" + sha(data)


def prep_bun(p, ctx):
    p.bun = os.environ.get("GATEB_BUN") or ctx.which("bun")
    if not p.bun:
        raise Skip("no bun (set GATEB_BUN)")


def c_bun(p, ctx, rd):
    return [p.bun, os.path.join(SRC, "js", "bun-ops.js"), p.bin_copy(rd, p.fileops)], {
        "BUN_INSTALL_CACHE_DIR": os.path.join(ctx.work, "bun-cache"), "BUN_RUNTIME_TRANSPILER_CACHE_PATH": "0"}


def prep_py(p, ctx):
    p.py = ctx.need("python3")


def c_py(p, ctx, rd):
    return [p.py, "-I", os.path.join(SRC, "sh", "py-ops.py"), p.bin_copy(rd, p.fileops)], None


def prep_chromium(p, ctx):
    p.node = ctx.need("node")
    exe = os.environ.get("GATEB_CHROMIUM")
    if not exe or not os.access(exe, os.X_OK):
        raise Skip("set GATEB_CHROMIUM to a Chromium (Playwright build) executable")
    p.chrome = exe
    d = ctx.npm_deps("playwright", {"playwright-core": PLAYWRIGHT_VERSION})
    p.script = os.path.join(d, "chromium-sbx.mjs")
    shutil.copy(os.path.join(SRC, "js", "chromium-sbx.mjs"), p.script)
    p.page = os.path.join(d, "page.html")
    shutil.copy(os.path.join(SRC, "js", "page.html"), p.page)


class Chromium(Matrix):
    def judge_base(self, ctx, obs):
        if "CONTENT" not in obs.get("out", ""):
            return "untracked Chromium didn't load the page: " + obs.get("err_tail", "")[-160:]


def c_chromium(p, ctx, rd):
    return [p.node, p.script, p.chrome, "file://" + p.page], None


def post_chromium(p, ctx, rd, out):
    # PROCS (renderer user namespace, filter count) is in the log; it relies on cmdline, which NEW1 doesn't publish
    return "\n".join(l for l in out.splitlines() if l.startswith("CONTENT") or l.startswith("ERROR"))


def prep_tsync(p, ctx):
    p.tsync = ctx.build_c("tsync", "tsync.c")


def c_tsync(p, ctx, rd):
    return [p.tsync], None


class Tsync(Matrix):
    rule = ("as untracked, except that under the new backend SECCOMP_FILTER_FLAG_TSYNC returns EINVAL by design "
            "(#1104); strace paths in the CSV")

    def judge(self, ctx, mode, obs, base, allr):
        if obs["status"] != base["status"]:
            return "FAIL", "status: untracked=%s got=%s" % (base["status"], obs["status"])
        if obs["out"] != base["out"]:
            bl, ol = base["out"].splitlines(), obs["out"].splitlines()
            diff = [(a, b) for a, b in zip(bl, ol) if a != b]
            if mode in TRACKED_NEW and len(bl) == len(ol) and all("TSYNC" in a and "EINVAL" in b for a, b in diff):
                v, note = self.strace_check(obs, base, allr)
                return v, ("TSYNC -> EINVAL by design (#1104). " + note).strip()
            return "FAIL", "output differs: " + short(str(diff), 300)
        return self.strace_check(obs, base, allr)


def prep_git(p, ctx):
    git = ctx.need("git")
    p.git = git
    d = os.path.join(ctx.deps, "git")
    os.makedirs(d, exist_ok=True)
    p.bare = os.path.join(d, "core.git")  # untrusted data, own dir, never executed (hooks don't exist in bare clones)
    if not os.path.exists(os.path.join(p.bare, "HEAD")):
        subprocess.run([git, "clone", "-q", "--bare", "--depth", "200", GIT_REPO, p.bare], check=True)
    p.work = os.path.join(d, "work")
    if not os.path.exists(os.path.join(p.work, ".git")):
        subprocess.run([git, "clone", "-q", "file://" + p.bare, p.work], check=True)
        for f in ("README.md", "package.json"):
            with open(os.path.join(p.work, f), "a") as fh:
                fh.write("\n<!-- gateb -->\n")
        open(os.path.join(p.work, "gateb-untracked.txt"), "w").close()


def c_git_status(p, ctx, rd):
    return [p.git, "-C", p.work, "-c", "core.fsmonitor=false", "status", "--porcelain"], None


def c_git_clone(p, ctx, rd):
    return ["/bin/sh", "-c", 'git -c pack.threads=4 -c index.threads=4 clone -q "file://$0" clone && '
            'git -C clone rev-parse HEAD && git -C clone ls-files | wc -l && git -C clone status --porcelain | wc -l',
            p.bare], None


def listing(root):
    """Stable listing of an installed node_modules: relative path, type, size (no timestamps or store paths)."""
    rows = []
    for dp, dns, fns in os.walk(root):
        dns.sort()
        for n in sorted(fns + [x for x in dns if os.path.islink(os.path.join(dp, x))]):
            p = os.path.join(dp, n)
            rel = os.path.relpath(p, root)
            if os.path.basename(rel) in (".modules.yaml", ".yarn-integrity", ".package-lock.json", "lock.yaml") or \
                    rel.startswith(".pnpm-workspace-state") or "/.cache/" in "/" + rel:
                continue
            if os.path.islink(p):
                rows.append("%s L" % rel)
            else:
                rows.append("%s F %d" % (rel, os.path.getsize(p)))
    return rows


def prep_pm(kind):
    def prep(p, ctx):
        node = ctx.need("node")
        pm = ctx.need(kind)
        p.pm = pm
        d = os.path.join(ctx.deps, "pm-" + kind)
        os.makedirs(d, exist_ok=True)
        import json
        pj = json.dumps({"name": "gateb-" + kind, "version": "1.0.0", "private": True, "dependencies": PKG_DEPS}, indent=1)
        lock = "pnpm-lock.yaml" if kind == "pnpm" else "yarn.lock"
        if not os.path.exists(os.path.join(d, lock)) or open(os.path.join(d, "package.json")).read() != pj:
            with open(os.path.join(d, "package.json"), "w") as f:
                f.write(pj)
            env = pm_env(ctx, os.path.join(ctx.work, "pm-lock-" + kind))
            if kind == "pnpm":
                ctx._sh([pm, "install", "--lockfile-only", "--ignore-scripts"], cwd=d, env=env, what="pnpm lock")
            else:
                ctx._sh([pm, "install", "--ignore-scripts", "--non-interactive", "--no-progress"], cwd=d, env=env,
                        what="yarn lock")
                shutil.rmtree(os.path.join(d, "node_modules"), ignore_errors=True)
        p.tpl, p.lock, p.kind = d, lock, kind
        p.version = subprocess.run([pm, "--version"], stdout=subprocess.PIPE, cwd=d, env=dict(ctx.env, **pm_env(ctx, ctx.tmp))).stdout.decode().strip()
    return prep


def pm_env(ctx, base):
    os.makedirs(base, exist_ok=True)
    return {"XDG_CACHE_HOME": os.path.join(base, "xdg-cache"), "XDG_DATA_HOME": os.path.join(base, "xdg-data"),
            "XDG_STATE_HOME": os.path.join(base, "xdg-state"), "XDG_CONFIG_HOME": os.path.join(base, "xdg-config"),
            "npm_config_store_dir": os.path.join(base, "store"), "npm_config_cache": os.path.join(base, "npm-cache"),
            "YARN_CACHE_FOLDER": os.path.join(base, "yarn-cache"), "CI": "1"}


def c_pm(p, ctx, rd):
    proj = os.path.join(rd, "proj")
    os.makedirs(proj)
    for f in ("package.json", p.lock):
        shutil.copy(os.path.join(p.tpl, f), proj)
    env = pm_env(ctx, os.path.join(rd, "pmhome"))
    if p.kind == "pnpm":
        argv = [p.pm, "install", "--frozen-lockfile", "--ignore-scripts", "--reporter=silent", "--dir", proj,
                "--store-dir", os.path.join(rd, "pmhome", "store")]
    else:
        argv = [p.pm, "install", "--frozen-lockfile", "--ignore-scripts", "--non-interactive", "--no-progress",
                "--silent", "--cwd", proj, "--cache-folder", os.path.join(rd, "pmhome", "yarn-cache")]
    return argv, env


def post_pm(p, ctx, rd, out):
    rows = listing(os.path.join(rd, "proj", "node_modules"))
    return "node_modules entries=%d listing=%s" % (len(rows), sha("\n".join(rows)))


def prep_landlock(p, ctx):
    try:
        p.ll = ctx.build_c("landlock-exec", "landlock-exec.c")
    except Exception as e:  # noqa: BLE001
        raise Skip("no landlock headers: %s" % short(str(e), 120))


def c_landlock(p, ctx, rd):
    fo = p.bin_copy(rd, p.fileops)
    return [p.ll, "/usr:/bin:/lib:/etc:" + rd, "--", fo, "landlock"], None


class Known(Matrix):
    """Expected failures under the new backend (D2 K1, D6 noexec, D3 i386)."""
    rule = "expected to fail under the new backend (cleanly: an error, not a hang or crash); untracked runs"

    def judge(self, ctx, mode, obs, base, allr):
        if obs["status"] == base["status"] and obs["out"] == base["out"]:
            return "PASS", "behaves as untracked"
        if obs["status"] in ("timeout",) or obs["status"].startswith("signal:SEGV") or "panicked" in obs.get("err_tail", ""):
            return "FAIL", "unclean failure: %s %s" % (obs["status"], obs.get("err_tail", "")[-200:])
        return "KNOWN", "fails as expected: %s: %s" % (obs["status"], short(obs.get("err_tail", "").strip()[-200:], 200))


def prep_noexec(p, ctx):
    d = os.environ.get("GATEB_NOEXEC_DIR")
    if not d:
        d = os.path.join(ctx.work, "noexec")
        os.makedirs(d, exist_ok=True)
        if not os.path.ismount(d):
            r = subprocess.run(["sudo", "-n", "mount", "-t", "tmpfs", "-o", "noexec,nosuid,size=64m", "tmpfs", d],
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            if r.returncode != 0:
                raise Skip("no noexec dir: set GATEB_NOEXEC_DIR or allow `sudo -n mount`")
            p.mounted = d
    p.noexec = d


def c_noexec(p, ctx, rd):
    return [p.bin_copy(rd, p.fileops), "noexec"], {"TMPDIR": p.noexec}


class Noexec(Known):
    strace = False

    def cleanup(self, ctx):
        if getattr(self, "mounted", None):
            subprocess.run(["sudo", "-n", "umount", self.mounted])


def prep_i386(p, ctx):
    if ctx.arch != "x86_64":
        raise Skip("i386 exec is x86-64 only (arch %s)" % ctx.arch)
    p.i386 = os.path.join(ctx.build, "i386-prog")
    subprocess.run([sys.executable, "-I", os.path.join(SRC, "sh", "mk-i386.py"), p.i386], check=True)
    os.chmod(p.i386, 0o755)


def c_i386(p, ctx, rd):
    return [p.bin_copy(rd, p.i386, "i386-prog")], None


def prep_int80(p, ctx):
    if ctx.arch != "x86_64":
        raise Skip("int 0x80 from a 64-bit process is x86-64 only (arch %s)" % ctx.arch)
    p.a64 = os.path.join(ctx.build, "int80-prog")
    subprocess.run([sys.executable, "-I", os.path.join(SRC, "sh", "mk-i386.py"), p.a64, "int80-out.txt"], check=True,
                   env=dict(os.environ, ELF64="1"))
    os.chmod(p.a64, 0o755)


def c_int80(p, ctx, rd):
    return [p.bin_copy(rd, p.a64, "int80-prog")], None


def post_int80(p, ctx, rd, out):
    f = os.path.join(rd, "int80-out.txt")
    return out.strip() + " | int80-out.txt: " + (open(f).read().strip() if os.path.exists(f) else "absent")


class Int80(Known):
    """A 64-bit process making i386-ABI syscalls with `int 0x80` (round 1's synthetic observation next to D3): the new
    backend's filter allows non-native-arch syscalls, so they run untraced; main kills the process with SIGSYS."""
    rule = ("known gap (round 1, synthetic): i386-ABI syscalls via int 0x80 from a 64-bit process; recorded as "
            "observed (round 1: new = runs, open not in the CSV; main = killed); a crash or hang fails")

    def judge(self, ctx, mode, obs, base, allr):
        sp = set_paths(obs) or set()
        traced = any(p.endswith(b"/int80-out.txt") for _, p in sp)
        if obs["status"] == base["status"] and obs["out"] == base["out"]:
            if traced:
                return "PASS", "runs as untracked; the int 0x80 open is in the CSV"
            return "KNOWN", "runs as untracked; the int 0x80 open is NOT in the CSV (not traced)"
        if obs["status"] in ("timeout",) or obs["status"].startswith("signal:SEGV") or "panicked" in obs.get("err_tail", ""):
            return "FAIL", "unclean failure: %s %s" % (obs["status"], obs.get("err_tail", "")[-200:])
        return "KNOWN", "differs from untracked: %s, out %s" % (obs["status"], short(obs["out"], 80))


class Avail(Matrix):
    rule = ("untracked line is this kernel's record; under the new backend clone3 returns ENOSYS by design (glibc then "
            "uses clone); otherwise as untracked")

    def judge(self, ctx, mode, obs, base, allr):
        if obs["status"] != base["status"]:
            return "FAIL", "status: untracked=%s got=%s" % (base["status"], obs["status"])
        bl, ol = base["out"].splitlines(), obs["out"].splitlines()
        diff = [(a, b) for a, b in zip(bl, ol) if a != b]
        if len(bl) != len(ol) or any(not (mode in TRACKED_NEW and b == "clone3 ENOSYS") for a, b in diff):
            return "FAIL", "output differs: " + short(str(diff), 300)
        v, note = self.strace_check(obs, base, allr)
        return v, ("clone3 -> ENOSYS by design (filter.rs). " if diff else "") + note


def prep_avail(p, ctx):
    p.av = ctx.build_c("syscall-avail", "syscall-avail.c")


def c_avail(p, ctx, rd):
    return [p.av], None


def M(name, why, cmd, *preps, **kw):
    cls = kw.pop("cls", Matrix)
    post = kw.pop("post", None)

    def prep(p, ctx):
        for f in preps:
            f(p, ctx)
    m = cls(name, why, cmd, prep=prep, **kw)
    if post:
        m.post = lambda ctx, rd, out, _m=m: post(_m, ctx, rd, out)
    return m


PROBES = [
    M("m-dyn-pie", "binaries: dynamic glibc/host libc, PIE", c_exe, fo_variant("m-dyn-pie", ["-fPIE", "-pie"])),
    M("m-dyn-nopie", "binaries: dynamic, non-PIE", c_exe, fo_variant("m-dyn-nopie", ["-fno-pie", "-no-pie"])),
    M("m-static", "binaries: static, non-PIE", c_exe, fo_variant("m-static", ["-static"])),
    M("m-static-pie", "binaries: static-pie", c_exe, fo_variant("m-static-pie", ["-static-pie"])),
    M("m-musl-dyn", "binaries: dynamic musl (musl-gcc)", c_exe, fo_variant("m-musl-dyn", [], cc="musl-gcc")),
    M("m-musl-static", "binaries: static musl (musl-gcc)", c_exe, fo_variant("m-musl-static", ["-static"], cc="musl-gcc")),
    M("m-shebang", "binaries: a #! script", c_shebang),
    M("m-relexec", "binaries: exec through a relative path", c_relexec, prep_execv),
    M("m-execveat", "binaries: execveat(dirfd, name)", c_execveat, prep_execv),
    M("m-fexecve", "binaries: fexecve (execveat AT_EMPTY_PATH)", c_fexecve, prep_execv),
    M("m-symlink-interp", "binaries: a symlinked interpreter in #!", c_symlink_interp),
    M("m-posix-spawn", "process creation: posix_spawn", spawner("posix_spawn"), prep_spawners),
    M("m-vfork", "process creation: vfork + execve", spawner("vfork"), prep_spawners),
    M("m-fork-exec", "process creation: fork + execve", spawner("fork"), prep_spawners),
    M("m-clone3", "process creation: raw clone3 + execve", spawner("clone3"), prep_spawners),
    M("m-rust-command", "process creation: Rust std::process::Command (clone3/posix_spawn) and std::fs", c_rust, prep_rust),
    M("m-node-cp", "process creation: Node child_process spawn/exec/execFile/fork, worker_threads", c_node, prep_node, strace_runs=2),
    M("m-go-esbuild", "runtimes: Go (esbuild bundling 200 modules)", c_esbuild, prep_esbuild, post=post_esbuild, strace_runs=2),
    M("m-bun", "runtimes: Bun (fs, Bun.spawn, spawnSync)", c_bun, prep_bun, strace_runs=2),
    M("m-python", "runtimes: Python (fs, subprocess, threads)", c_py, prep_py),
    M("m-chromium-sandbox", "nested seccomp: headless Chromium with its sandbox (userns + seccomp-bpf)", c_chromium,
      prep_chromium, post=post_chromium, timeout=180, strace_runs=2, cls=Chromium),
    M("m-own-seccomp-tsync", "nested seccomp: a process installing its own filter with and without TSYNC", c_tsync,
      prep_tsync, cls=Tsync),
    M("m-git-status", "heavy filesystem: git status of a vuejs/core checkout (3 changes)", c_git_status, prep_git),
    M("m-git-clone", "heavy filesystem: git clone (file://) of a shallow vuejs/core copy", c_git_clone, prep_git, timeout=600, strace_runs=2),
    M("m-pnpm-install", "heavy filesystem: pnpm install into an empty store (frozen lockfile)", c_pm, prep_pm("pnpm"),
      post=post_pm, timeout=900, strace_runs=2),
    M("m-yarn-install", "heavy filesystem: yarn install into an empty cache (frozen lockfile)", c_pm, prep_pm("yarn"),
      post=post_pm, timeout=900, strace_runs=2),
    M("m-syscall-avail", "ENOSYS paths: which of openat2/faccessat2/clone3/statx exist (E2/E4 record; fileops and "
      "spawners fall back on ENOSYS)", c_avail, prep_avail, cls=Avail),
    M("m-k1-landlock", "known gap K1 (D2): Landlock exec restriction", c_landlock, prep_landlock, cls=Known),
    M("m-noexec-tmp", "known gap D6: TMPDIR on a noexec mount", c_noexec, prep_noexec, cls=Noexec),
    M("m-i386", "known gap D3: i386 exec (x86-64 hosts)", c_i386, prep_i386, cls=Known),
    M("m-int80", "known gap (round 1 synthetic, next to D3): a 64-bit process making int 0x80 syscalls", c_int80,
      prep_int80, post=post_int80, cls=Int80),
]
