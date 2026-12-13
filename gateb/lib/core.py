"""Gate B probe suite: shared machinery (context, running under a mode, building, judging helpers).

Python 3.6+ (Rocky 8 has 3.6), standard library only. Run through ../run-probes.sh, always with `python3 -I`.
"""
import hashlib
import json
import os
import platform
import re
import shutil
import signal
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SRC = os.path.join(ROOT, "src")

FSPY_LINE = re.compile(r"^\s*fspy: (\d+) accesses\. status: (.*)$", re.M)


class Skip(Exception):
    """A probe (or one of its modes) can't run here; the message says why."""


class BuildError(Exception):
    pass


def signame(n):
    try:
        return signal.Signals(n).name[3:]
    except (ValueError, AttributeError):
        return str(n)


def status_from_rc(rc):
    return "exit:%d" % rc if rc >= 0 else "signal:" + signame(-rc)


def status_from_fspy(text):
    """'exit status: 0' -> exit:0; 'signal: 6 (SIGABRT) (core dumped)' -> signal:ABRT."""
    m = re.match(r"exit status: (-?\d+)", text)
    if m:
        return "exit:" + m.group(1)
    m = re.match(r"signal: (\d+)", text)
    if m:
        return "signal:" + signame(int(m.group(1)))
    return "unknown:" + text.strip()


def sha(data):
    return hashlib.sha256(data if isinstance(data, bytes) else data.encode("utf-8", "surrogateescape")).hexdigest()[:16]


def tail(s, n=600):
    return s if len(s) <= n else "..." + s[-n:]


class R(object):
    """Result of one run."""

    def __init__(self, **kw):
        self.status = "?"
        self.out = ""
        self.err = ""
        self.csv = None
        self.strace = None
        self.accesses = None
        self.elapsed = 0.0
        self.rundir = None
        self.__dict__.update(kw)


class Ctx(object):
    def __init__(self, a):
        self.bin_dir = os.path.abspath(a.bin_dir)
        self.out = os.path.abspath(a.out)
        self.work = os.path.abspath(a.work)
        self.modes = a.modes
        self.cpus = a.cpus
        self.cc = a.cc
        self.keep = a.keep
        self.repeat = a.repeat_failing
        self.tmp = os.path.join(self.work, "tmp")
        self.build = os.path.join(self.work, "build")
        self.deps = os.path.join(self.work, "deps")
        self.runs = os.path.join(self.work, "runs")
        for d in (self.out, self.tmp, self.build, self.deps, self.runs, os.path.join(self.out, "logs"),
                  os.path.join(self.out, "sets")):
            os.makedirs(d, exist_ok=True)
        self.env = dict(os.environ)
        self.env["TMPDIR"] = self.tmp
        self.arch = platform.machine()
        self.kernel = platform.release()
        self.libc = self._libc()
        self.taskset = shutil.which("taskset") if self.cpus else None
        self.strace_bin = self.which("strace")
        self.probe = None  # current probe name (for log paths)
        self._fspy = {}

    # ---- environment ------------------------------------------------------------------------------------------
    def _libc(self):
        try:
            out = subprocess.run(["ldd", "--version"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT).stdout
            out = out.decode("utf-8", "replace")
            if "musl" in out:
                return "musl"
            m = re.search(r"(\d+\.\d+)\s*$", out.splitlines()[0]) if out else None
            return "glibc " + (m.group(1) if m else "?")
        except OSError:
            return "?"

    def which(self, name):
        if os.path.isabs(name):
            return name if os.access(name, os.X_OK) else None
        return shutil.which(name, path=self.env.get("PATH", os.defpath))

    def need(self, *names):
        paths = []
        for n in names:
            p = self.which(n)
            if not p:
                raise Skip("%s not found" % n)
            paths.append(p)
        return paths[0] if len(paths) == 1 else paths

    def fspy(self, mode):
        if mode not in self._fspy:
            p = None
            for cand in ("fspy-cli-" + mode, "fspy-cli-%s-musl" % mode):
                c = os.path.join(self.bin_dir, cand)
                if os.access(c, os.X_OK):
                    p = c
                    break
            self._fspy[mode] = p
        return self._fspy[mode]

    def rundir(self, probe, mode, i, label=""):
        d = os.path.join(self.runs, probe, "%s-%d%s" % (mode, i, ("-" + label) if label else ""))
        if os.path.lexists(d):
            shutil.rmtree(d, ignore_errors=True)
        os.makedirs(d)
        return d

    # ---- building ---------------------------------------------------------------------------------------------
    def _cached(self, out, key, build):
        stamp = out + ".key"
        if os.path.exists(out) and os.path.exists(stamp) and open(stamp).read() == key:
            return out
        build()
        with open(stamp, "w") as f:
            f.write(key)
        return out

    def _sh(self, argv, cwd=None, env=None, what="build", timeout=900):
        e = dict(self.env)
        e.update(env or {})
        p = subprocess.run(argv, cwd=cwd, env=e, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout)
        if p.returncode != 0:
            raise BuildError("%s failed (%s): %s" % (what, " ".join(argv[:4]), tail(p.stdout.decode("utf-8", "replace"), 1500)))
        return p.stdout.decode("utf-8", "replace")

    def build_c(self, name, src, flags=(), cc=None, libs=()):
        cc = cc or self.cc
        ccp = self.need(cc)
        srcp = os.path.join(SRC, "c", src)
        common = open(os.path.join(SRC, "c", "common.h"), "rb").read()
        key = sha(open(srcp, "rb").read() + common + repr((ccp, list(flags), list(libs))).encode())
        out = os.path.join(self.build, name)
        return self._cached(out, key, lambda: self._sh(
            [ccp, "-O1", "-g", "-o", out, srcp] + list(flags) + ["-lpthread"] + list(libs), what="cc " + name))

    def build_rust(self, name, src):
        rustc = self.need("rustc")
        srcp = os.path.join(SRC, "rust", src)
        key = sha(open(srcp, "rb").read() + rustc.encode())
        out = os.path.join(self.build, name)
        return self._cached(out, key, lambda: self._sh(
            [rustc, "--edition", "2021", "-C", "opt-level=0", "-o", out, srcp], what="rustc " + name))

    def build_go(self, name, pkgdir):
        go = self.need("go")
        srcd = os.path.join(SRC, "go", pkgdir)
        data = b"".join(open(os.path.join(srcd, f), "rb").read() for f in sorted(os.listdir(srcd)))
        key = sha(data + go.encode())
        out = os.path.join(self.build, name)
        env = {"GOCACHE": os.path.join(self.work, "gocache"), "GOPATH": os.path.join(self.work, "gopath"),
               "CGO_ENABLED": "0", "GOFLAGS": "-mod=mod", "GOTOOLCHAIN": "local"}
        return self._cached(out, key, lambda: self._sh([go, "build", "-p", "4", "-o", out, "."], cwd=srcd, env=env,
                                                       what="go build " + name))

    def npm_deps(self, name, deps):
        """Installs `deps` ({pkg: version}) into work/deps/<name> (untrusted: own dir, --ignore-scripts)."""
        npm = self.need("npm")
        d = os.path.join(self.deps, name)
        os.makedirs(d, exist_ok=True)
        pj = json.dumps({"name": "gateb-" + name, "private": True, "dependencies": deps}, sort_keys=True)
        ok = os.path.join(d, ".gateb-ok")
        if os.path.exists(ok) and open(ok).read() == pj:
            return d
        with open(os.path.join(d, "package.json"), "w") as f:
            f.write(pj)
        self._sh([npm, "install", "--no-audit", "--no-fund", "--ignore-scripts", "--loglevel=error"], cwd=d,
                 what="npm install " + name, env={"npm_config_cache": os.path.join(self.work, "npm-cache")})
        with open(ok, "w") as f:
            f.write(pj)
        return d

    # ---- running ----------------------------------------------------------------------------------------------
    def wrap(self, mode, rd, label=""):
        """argv prefix for a mode, and the CSV / strace log path."""
        pre = [self.taskset, "-c", self.cpus] if self.taskset else []
        if mode == "untracked":
            return pre, None, None
        if mode == "strace":
            log = os.path.join(rd, "strace%s.log" % label)
            return pre + [self.strace_bin, "-f", "-qq", "-y", "-s", "4096", "-o", log,
                          "-e", "trace=%file,%process,chdir,fchdir"], None, log
        cli = self.fspy(mode)
        if not cli:
            raise Skip("no fspy-cli for mode %s" % mode)
        csv = os.path.join(rd, "%s%s.csv" % (mode, label))
        return pre + [cli, "-o", csv], csv, None

    def resolve(self, argv):
        argv = list(argv)
        p = self.which(argv[0])
        if not p:
            raise Skip("%s not found" % argv[0])
        argv[0] = os.path.abspath(p)
        return argv

    def start(self, argv, mode, rd, env=None, cwd=None, label="", stdin=None):
        argv = self.resolve(argv)
        pre, csv, slog = self.wrap(mode, rd, label)
        e = dict(self.env)
        e.update(env or {})
        p = subprocess.Popen(pre + argv, stdin=stdin if stdin is not None else subprocess.DEVNULL,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=e, cwd=cwd or rd,
                             start_new_session=True, preexec_fn=default_signals)
        return {"p": p, "csv": csv, "slog": slog, "t0": time.time(), "argv": pre + argv, "mode": mode, "rd": rd,
                "label": label}

    def finish(self, h, timeout=180, input=None, log=True):
        p = h["p"]
        timed_out = False
        try:
            out, err = p.communicate(input, timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            kill_group(p.pid)
            out, err = p.communicate()
        kill_group(p.pid)
        out = out.decode("utf-8", "surrogateescape")
        err = err.decode("utf-8", "surrogateescape")
        csv = h["csv"]
        r = R(out=out, err=err, csv=csv, strace=h["slog"], elapsed=round(time.time() - h["t0"], 2), rundir=h["rd"],
              rc=p.returncode)
        if timed_out:
            r.status = "timeout"
        elif csv:
            m = None
            for m in FSPY_LINE.finditer(err):
                pass
            if m:
                r.status = status_from_fspy(m.group(2))
                r.accesses = int(m.group(1))
                r.err = FSPY_LINE.sub("", err).rstrip("\n")
            else:
                r.status = "cli-error:%s" % status_from_rc(p.returncode)
        else:
            r.status = status_from_rc(p.returncode)
        if log:
            self.log(h["mode"], h["rd"], h["label"], r, h["argv"])
        return r

    def run(self, argv, mode, rd, timeout=180, env=None, cwd=None, input=None, label="", log=True):
        h = self.start(argv, mode, rd, env=env, cwd=cwd, label=label,
                       stdin=subprocess.PIPE if input is not None else None)
        return self.finish(h, timeout=timeout, input=input, log=log)

    def access_set(self, r, name, extra_subs=()):
        """Normalised access set of a run (CSV for fspy modes, strace log for strace) -> obs fields."""
        import fsnorm
        subs = [(r.rundir, "$RUN"), (self.tmp, "$TMP"), (self.work, "$WORK"), (os.path.expanduser("~"), "$HOME")]
        subs += list(extra_subs)
        nz = fsnorm.Normaliser(subs)
        unresolved = denied = 0
        if r.csv:
            if not os.path.exists(r.csv):
                return {"set_n": None}
            raw = fsnorm.load_csv(r.csv)
        elif r.strace:
            if not os.path.exists(r.strace):
                return {"set_n": None}
            raw, unresolved, denied = fsnorm.parse_strace(r.strace, os.fsencode(r.rundir))
        else:
            return {}
        s = set()
        for k, p in raw:
            q = re.sub(rb"fspy_preload_[0-9A-Za-z]+", b"fspy_preload_H", nz(p))
            s.add((k, q))
        path = os.path.join(self.out, "sets", "%s.tsv" % name)
        import fsnorm as f2
        f2.dump_set(path, s)
        paths = sorted({p for _, p in s})
        return {"set_file": path, "set_n": len(s), "set_hash": sha(b"\n".join(k.encode() + b" " + p for k, p in sorted(s))),
                "paths_hash": sha(b"\n".join(paths)), "unresolved": unresolved, "seccomp_denied": denied}

    def log(self, mode, rd, label, r, argv):
        d = os.path.join(self.out, "logs", self.probe or "misc")
        os.makedirs(d, exist_ok=True)
        base = os.path.join(d, "%s%s" % (os.path.basename(rd), ("-" + label) if label else ""))
        with open(base + ".log", "w", encoding="utf-8", errors="replace") as f:
            f.write("argv: %s\nstatus: %s elapsed: %ss accesses: %s\n--- stdout\n%s\n--- stderr\n%s\n" % (
                " ".join(argv), r.status, r.elapsed, r.accesses, tail(r.out, 20000), tail(r.err, 20000)))

    def norm(self, text, rd):
        """Replace run-specific paths and pids in program output."""
        for prefix, name in ((rd, "$RUN"), (self.work, "$WORK"), (os.path.expanduser("~"), "$HOME")):
            text = text.replace(prefix, name)
        return text


def default_signals():
    """Children start with default SIGINT/SIGQUIT and no blocked signals, even when the driver itself was started
    in the background (a non-interactive shell's `&` ignores SIGINT and SIGQUIT, which Go and others keep)."""
    for s in (signal.SIGINT, signal.SIGQUIT, signal.SIGTERM):
        signal.signal(s, signal.SIG_DFL)
    signal.pthread_sigmask(signal.SIG_SETMASK, [])


def kill_group(pgid, sig=signal.SIGKILL):
    try:
        os.killpg(pgid, sig)
    except (ProcessLookupError, PermissionError):
        pass


def wait_for(cond, timeout, step=0.01):
    """Synchronisation helper (not a pass rule): polls cond() until true or timeout seconds."""
    t0 = time.time()
    while time.time() - t0 < timeout:
        v = cond()
        if v:
            return v
        time.sleep(step)
    return None


def read(path, default=None, binary=False):
    try:
        with open(path, "rb" if binary else "r") as f:
            return f.read()
    except (OSError, UnicodeDecodeError):
        return default


# ---- judging --------------------------------------------------------------------------------------------------
TRACKED_NEW = ("new1", "new2", "new3", "pr13", "pr14", "pr15")


def judge_keys(keys, obs, base):
    diffs = []
    for k in keys:
        if obs.get(k) != base.get(k):
            diffs.append("%s: untracked=%s got=%s" % (k, short(base.get(k)), short(obs.get(k))))
    return ("PASS", "") if not diffs else ("FAIL", "; ".join(diffs))


def short(v, n=160):
    s = v if isinstance(v, str) else json.dumps(v)
    s = s.replace("\n", "⏎")
    return s if len(s) <= n else s[:n] + "…"


def maps_ok(val, base_val):
    """Criterion 10's bound for the churn/fork probes: peak maps <= untracked x 1.5 + 200."""
    return val is not None and base_val is not None and val <= base_val * 1.5 + 200


class Probe(object):
    name = ""
    section = ""
    why = ""
    rule = "same status and output as untracked"
    runs = 1
    timeout = 180
    strace = False  # also run under strace (mechanism matrix)
    compare = ("status", "out")
    only_modes = None  # restrict modes (e.g. for probes that make no sense untracked)

    def prepare(self, ctx):
        pass

    def run(self, ctx, mode, i, rd):
        raise NotImplementedError

    def judge(self, ctx, mode, obs, base, allr):
        return judge_keys(self.compare, obs, base)

    def judge_base(self, ctx, obs):
        """Sanity check of the untracked run (the probe itself works here)."""
        return None

    def brief(self, obs):
        return short(obs.get("status", ""), 40)


class SimpleProbe(Probe):
    """Runs argv(ctx, rd) and compares status and normalised stdout with untracked."""

    def argv(self, ctx, rd):
        raise NotImplementedError

    def env(self, ctx, rd):
        return None

    def filt(self, text):
        return text

    def run(self, ctx, mode, i, rd):
        r = ctx.run(self.argv(ctx, rd), mode, rd, timeout=self.timeout, env=self.env(ctx, rd))
        return {"status": r.status, "out": self.filt(ctx.norm(r.out, rd)).strip(), "err_tail": tail(ctx.norm(r.err, rd), 400),
                "elapsed": r.elapsed, "accesses": r.accesses}

    def brief(self, obs):
        return "%s %s" % (obs.get("status"), short(obs.get("out", ""), 70))


def set_cmp(a_obs, b_obs, n=6):
    """Compare two access sets (path + kind) by their dump files. -> (equal, note)."""
    if a_obs.get("set_hash") is None or b_obs.get("set_hash") is None:
        return False, "access set missing"
    if a_obs["set_hash"] == b_obs["set_hash"]:
        return True, ""
    a = set(open(a_obs["set_file"], "rb").read().splitlines())
    b = set(open(b_obs["set_file"], "rb").read().splitlines())
    only_a = sorted(a - b)[:n]
    only_b = sorted(b - a)[:n]
    return False, "only in reference (%d): %s; only here (%d): %s" % (
        len(a - b), short(b" | ".join(only_a).decode("utf-8", "replace"), 400), len(b - a),
        short(b" | ".join(only_b).decode("utf-8", "replace"), 400))
