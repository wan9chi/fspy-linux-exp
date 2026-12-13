"""§4.2 /proc identity probes (piece 0, #1111, #1112, #1113)."""
import os
import re
import shutil
import signal
import subprocess
import time

from core import SRC, Probe, SimpleProbe, Skip, judge_keys, kill_group, read, set_cmp, short, tail, wait_for

OBS = os.path.join(SRC, "sh", "ident-observe.sh")
LAUNCHER = re.compile(r"\S*/fspy_preload_[0-9A-Za-z]+")


def kvlines(text):
    d = {}
    for l in text.splitlines():
        if "=" in l:
            k, v = l.split("=", 1)
            d[k.strip()] = v.strip()
    return d


def untracked_view(pid):
    """What an observer outside fspy sees."""
    st = read("/proc/%s/stat" % pid, "")
    m = re.match(r"^\d+ \((.*)\) [A-Za-z] ", st, re.S)
    status = read("/proc/%s/status" % pid, "")
    nm = re.search(r"^Name:\s*(.*)$", status, re.M)
    try:
        exe = os.readlink("/proc/%s/exe" % pid)
    except OSError as e:
        exe = "err:%s" % e.errno
    return {"u_comm": (read("/proc/%s/comm" % pid, "") or "").strip(), "u_stat_comm": m.group(1) if m else "?",
            "u_status_name": nm.group(1) if nm else "?", "u_exe": exe,
            "u_cmdline": (read("/proc/%s/cmdline" % pid, "") or "").replace("\0", " ").rstrip()}


class Ident(Probe):
    """A traced observer (ident-observe.sh, run under the mode) starts TARGET and inspects it; the driver inspects
    it too from outside fspy (untracked observer)."""
    section = "4.2"
    why = "#1111"
    keys = ("ps_comm", "top_name", "pgrep_x", "stat_comm", "status_name", "exe", "u_comm", "u_stat_comm",
            "u_status_name", "target_status", "pid_is_child")
    d1_keys = ("u_exe",)  # untracked observer's exe: launcher accepted (D1)
    gdb = False

    def __init__(self, name, why, rule, target, pname, keys=None):
        self.name, self.why, self.rule, self.target, self.pname = name, why, rule, target, pname
        if keys:
            self.keys = keys

    def prepare(self, ctx):
        self.sleeper = ctx.build_c("sleeper", "sleeper.c")
        self.sleeper_static = None
        try:
            self.sleeper_static = ctx.build_c("sleeper-static", "sleeper.c", ["-static"])
        except Exception:  # noqa: BLE001
            pass
        self.execv = ctx.build_c("execvariants", "execvariants.c")
        self.wrap = ctx.build_c("seccomp-wrap", "seccomp-wrap.c")
        if self.gdb:
            self.gdbp = ctx.need("gdb")
        self.extra_prepare(ctx)

    def extra_prepare(self, ctx):
        pass

    def run(self, ctx, mode, i, rd):
        ready, release = os.path.join(rd, "ready"), os.path.join(rd, "release")
        argv = self.target(self, ctx, rd, ready, release)
        env = {"GATEB_GDB": self.gdbp} if self.gdb else None
        h = ctx.start(["/bin/sh", OBS, rd, self.pname] + argv, mode, rd, env=env)
        got = wait_for(lambda: os.path.exists(os.path.join(rd, "traced-done")) or h["p"].poll() is not None, 120)
        uv = {}
        if got and os.path.exists(os.path.join(rd, "traced-done")):
            pid = (read(ready, "") or "").split("\n")[0].strip()
            if pid:
                uv = untracked_view(pid)
                if self.gdb:
                    g = subprocess.run([self.gdbp, "-p", pid, "-batch", "-nx", "-ex", "info proc exe", "-ex", "bt"],
                                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
                    t = g.stdout.decode("utf-8", "replace")
                    uv["u_gdb_bt_has_func"] = "yes" if "gateb_wait_here" in t else "no"
                    m = re.search(r"^exe = '(.*)'", t, re.M)
                    uv["u_gdb_exe"] = m.group(1) if m else "?"
        open(os.path.join(rd, "driver-done"), "w").close()
        r = ctx.finish(h, timeout=120)
        obs = {"status": r.status}
        obs.update(kvlines(r.out))
        obs.update(uv)
        for k, v in list(obs.items()):
            if isinstance(v, str):
                v = ctx.norm(v, rd)
                obs[k] = LAUNCHER.sub("LAUNCHER", v)
        obs["err_tail"] = tail(ctx.norm(r.err, rd), 300)
        return obs

    def judge(self, ctx, mode, obs, base, allr):
        v, note = judge_keys(("status",) + tuple(self.keys), obs, base)
        if v != "PASS":
            return v, note
        d1 = []
        for k in self.d1_keys:
            if k in base and obs.get(k) != base.get(k):
                if obs.get(k) == "LAUNCHER" or "LAUNCHER" in str(obs.get(k)):
                    d1.append("%s=%s (D1 residual)" % (k, obs.get(k)))
                else:
                    return "FAIL", "%s: untracked=%s got=%s" % (k, base.get(k), obs.get(k))
        return "PASS", "; ".join(d1)

    def brief(self, obs):
        ks = [k for k in ("stat_comm", "ps_comm", "pgrep_x", "exe", "cmdline", "fspy_launch_in_environ") if k in obs]
        return ", ".join("%s=%s" % (k, short(obs[k], 40)) for k in ks[:4])


def t_dyn(p, ctx, rd, ready, release):
    dst = os.path.join(rd, "gsleep")
    shutil.copy(p.sleeper, dst)
    return [dst, ready, release]


def t_static(p, ctx, rd, ready, release):
    if not p.sleeper_static:
        raise Skip("no static libc (cc -static failed)")
    dst = os.path.join(rd, "gsleep-static")
    shutil.copy(p.sleeper_static, dst)
    return [dst, ready, release]


def t_script(p, ctx, rd, ready, release):
    dst = os.path.join(rd, "gscript.sh")
    shutil.copy(os.path.join(SRC, "sh", "gscript.sh"), dst)
    os.chmod(dst, 0o755)
    return [dst, ready, release]


def t_long(p, ctx, rd, ready, release):
    dst = os.path.join(rd, "gateb-very-long-program-name")
    shutil.copy(p.sleeper, dst)
    return [dst, ready, release]


def t_fexecve(p, ctx, rd, ready, release):
    dst = os.path.join(rd, "fexec-target")
    shutil.copy(p.sleeper, dst)
    return [p.execv, "fexecve", dst, ready, release]


def t_title_node(p, ctx, rd, ready, release):
    node = ctx.need("node")
    return [node, os.path.join(SRC, "js", "title-child.mjs"), ready, release, "gateb-title-xyz"]


def t_rewrite(p, ctx, rd, ready, release):
    dst = os.path.join(rd, "gsleep")
    shutil.copy(p.sleeper, dst)
    return [dst, "-t", "gateb-rewritten-title", ready, release]


def t_environ(p, ctx, rd, ready, release):
    dst = os.path.join(rd, "gsleep")
    shutil.copy(p.sleeper, dst)
    return [dst, "-e", ready, release]


def t_mmdenied(p, ctx, rd, ready, release):
    dst = os.path.join(rd, "gsleep")
    shutil.copy(p.sleeper, dst)
    return [p.wrap, "deny-mm", dst, "-t", "gateb-rewritten-title", "-e", ready, release]


def t_gdb(p, ctx, rd, ready, release):
    dst = os.path.join(rd, "gsleep")
    shutil.copy(p.sleeper, dst)
    return [dst, "-p", ready, release]


NAMES_RULE = "ps/top/pgrep -x and the stat/status names as untracked, for traced and untracked observers"


class MmDenied(Ident):
    def judge(self, ctx, mode, obs, base, allr):
        v, note = judge_keys(("status", "target_status", "stat_comm", "status_name", "ps_comm", "u_comm"), obs, base)
        if v != "PASS":
            return v, note
        rec = "traced observer sees exe=%s, cmdline=%s, FSPY_LAUNCH in environ=%s" % (
            obs.get("exe"), short(obs.get("cmdline", ""), 40), obs.get("fspy_launch_in_environ"))
        return "PASS", rec


class Gdb(Ident):
    gdb = True
    keys = ("gdb_bt_has_func", "gdb_exe", "target_status")
    d1_keys = ("u_gdb_exe", "u_gdb_bt_has_func", "u_exe")

    def judge(self, ctx, mode, obs, base, allr):
        v, note = judge_keys(("status",) + tuple(self.keys), obs, base)
        if v != "PASS":
            return v, note
        d1 = []
        for k in self.d1_keys:
            if obs.get(k) != base.get(k):
                d1.append("%s=%s (untracked %s; D1 residual)" % (k, obs.get(k), base.get(k)))
        return "PASS", "; ".join(d1)


class Auxv(Probe):
    name = "ident-auxv-startstack"
    section = "4.2"
    why = "#1112 publishes auxv and startstack"
    rule = "/proc/self/auxv agrees with getauxval for every entry; startstack inside [stack]; startcode in the program's mapping (as untracked)"
    compare = ("status", "out")

    def prepare(self, ctx):
        self.dyn = ctx.build_c("auxv-check", "auxv-check.c")
        try:
            self.static = ctx.build_c("auxv-check-static", "auxv-check.c", ["-static"])
        except Exception:  # noqa: BLE001
            self.static = None

    def run(self, ctx, mode, i, rd):
        outs, st = [], []
        for label, b in (("dyn", self.dyn), ("static", self.static)):
            if not b:
                continue
            r = ctx.run([b], mode, rd, timeout=60, label=label)
            st.append("%s:%s" % (label, r.status))
            outs.append("[%s]\n%s" % (label, ctx.norm(r.out, rd).strip()))
        return {"status": " ".join(st), "out": "\n".join(outs)}

    def brief(self, obs):
        m = re.findall(r"auxv_mismatches=(\d+)", obs.get("out", ""))
        s = re.findall(r"startstack_mapping=(\S+)", obs.get("out", ""))
        return "%s mismatches=%s startstack=%s" % (obs.get("status"), ",".join(m), ",".join(s))


class ExeRace(Probe):
    name = "ident-exe-race"
    section = "4.2"
    why = "#1113's lookup shows the launcher until the child publishes with PR_SET_MM_MAP"
    rule = ("from the child's first output on, readlink/task readlink/dirfd readlinkat/stat/open of /proc/<pid>/exe "
            "name the program and exec through it runs the program (200 children); launcher window recorded")
    compare = ("status", "out")
    timeout = 300

    def prepare(self, ctx):
        self.bin = ctx.build_c("exe-race", "exe-race.c")
        self.first = ctx.build_c("firstout", "firstout.c")

    def run(self, ctx, mode, i, rd):
        r = ctx.run([self.bin, "200", self.first], mode, rd, timeout=self.timeout)
        info = re.search(r"INFO (.*)", r.err)
        return {"status": r.status, "out": r.out.strip(), "launcher": info.group(1) if info else "",
                "err_tail": tail(r.err, 300)}

    def judge(self, ctx, mode, obs, base, allr):
        v, note = judge_keys(self.compare, obs, base)
        return v, (note + " " if note else "") + obs.get("launcher", "")

    def brief(self, obs):
        m = re.search(r"violations_after_output (.*)", obs.get("out", ""))
        return "%s %s" % (obs.get("status"), m.group(1) if m else "")


class ExeOthers(Probe):
    name = "ident-exe-others"
    section = "4.2"
    why = "#1113's other paths"
    rule = "exe lookups on an untraced process, a zombie and an exited process as untracked"
    compare = ("status", "out")

    def prepare(self, ctx):
        self.bin = ctx.build_c("exe-others", "exe-others.c")
        self.first = ctx.build_c("firstout", "firstout.c")
        self.sleeper = ctx.build_c("sleeper", "sleeper.c")

    def run(self, ctx, mode, i, rd):
        tgt = os.path.join(rd, "untraced-sleeper")
        shutil.copy(self.sleeper, tgt)
        ready, release = os.path.join(rd, "u-ready"), os.path.join(rd, "u-release")
        u = subprocess.Popen([tgt, ready, release], start_new_session=True)
        try:
            if not wait_for(lambda: os.path.exists(ready), 30):
                return {"status": "harness-error", "error": "untraced sleeper not ready"}
            r = ctx.run([self.bin, str(u.pid), tgt, self.first], mode, rd, timeout=120)
        finally:
            open(release, "w").close()
            try:
                u.wait(30)
            except subprocess.TimeoutExpired:
                kill_group(u.pid)
        return {"status": r.status, "out": LAUNCHER.sub("LAUNCHER", ctx.norm(r.out, rd)).strip(), "err_tail": tail(r.err, 300)}

    def brief(self, obs):
        return "%s %s" % (obs.get("status"), short(obs.get("out", ""), 90))


class NodePsList(SimpleProbe):
    name = "ident-node-pslist"
    section = "4.2"
    why = "real readers of /proc: Node process.title, a pm2-style process list (ps-list + pidusage-style reads)"
    rule = "same fields as untracked (ps-list name/cmd, stat comm/ppid, cmdline = process.title)"

    def prepare(self, ctx):
        self.node = ctx.need("node")
        self.dir = ctx.npm_deps("pslist", {"ps-list": "9.0.0"})

    def argv(self, ctx, rd):
        return [self.node, os.path.join(SRC, "js", "pslist.mjs"), self.dir]

    def filt(self, text):
        return LAUNCHER.sub("LAUNCHER", text)


def mkpath_long(rd, total):
    """A directory under rd whose program path (dir + '/pathprobe') is about `total` bytes."""
    d = rd
    while len(d) + 1 + 200 + len("/pathprobe") < total:
        d = os.path.join(d, "L" * 200)
    rest = total - len(d) - 1 - len("/pathprobe")
    if rest > 0:
        d = os.path.join(d, "M" * rest)
    os.makedirs(d)
    return d


class OddPaths(Probe):
    name = "ident-odd-paths"
    section = "4.2"
    why = "piece 0's FSPY_LAUNCH format: long paths, ':' and non-UTF-8 bytes"
    rule = "runs as untracked (root exec and nested exec of each path); NEW2/pr* access set (path+kind) equals NEW1's"
    compare = ("status", "out")

    def prepare(self, ctx):
        self.bin = ctx.build_c("pathprobe", "pathprobe.c")

    def run(self, ctx, mode, i, rd):
        dirs = [mkpath_long(rd, 4000), os.path.join(rd, "colon:dir:x"), os.fsdecode(os.fsencode(rd) + b"/nonutf8-\xff\xfe")]
        progs = []
        for d in dirs:
            os.makedirs(d, exist_ok=True)
            pp = os.path.join(d, "pathprobe")
            shutil.copy(self.bin, pp)
            with open(os.path.join(d, "data.txt"), "w") as f:
                f.write("odd-ok")
            progs.append(pp)
        outs, st, sets = [], [], []
        for k, pp in enumerate(progs):
            r = ctx.run([pp], mode, rd, timeout=60, label="root%d" % k)
            st.append(r.status)
            outs.append(r.out.strip())
            sets.append(r)
        r = ctx.run(["/bin/sh", "-c", '"$0"; "$1"; "$2"'] + progs, mode, rd, timeout=60, label="nested")
        st.append(r.status)
        outs.append(r.out.strip())
        obs = {"status": " ".join(st), "out": "\n".join(outs), "err_tail": tail(r.err, 300)}
        if r.csv:
            # one set over all four runs
            merged = os.path.join(rd, "merged.csv")
            with open(merged, "wb") as m:
                for x in sets + [r]:
                    if x.csv and os.path.exists(x.csv):
                        m.write(open(x.csv, "rb").read())
            r.csv = merged
            obs.update(ctx.access_set(r, "%s.%s.%d" % (self.name, mode, i)))
        return obs

    def judge(self, ctx, mode, obs, base, allr):
        v, note = judge_keys(self.compare, obs, base)
        if v != "PASS":
            return v, note
        if mode in ("new2", "new3", "pr13", "pr14", "pr15"):
            # NEW3 re-check: NEW3 is compared with NEW2 when NEW2 ran, else with NEW1
            ref = ((allr.get("new2") if mode == "new3" else None) or allr.get("new1") or [None])[0]
            if not ref:
                return "PASS", "no NEW1 run to compare the access set with"
            eq, n = set_cmp(ref, obs)
            if not eq:
                return "FAIL", "access set differs from NEW1: " + n
            return "PASS", "access set = NEW1's (%s entries)" % obs.get("set_n")
        return "PASS", ""

    def brief(self, obs):
        return "%s, set %s" % (obs.get("status"), obs.get("set_n"))


class Nest20(OddPaths):
    name = "ident-nest20"
    why = "piece 0's format through 20 levels of nested exec (execv, relative, sh -c, fexecve)"
    rule = "runs as untracked; NEW2/pr* access set (path+kind) equals NEW1's"

    def prepare(self, ctx):
        self.bin = ctx.build_c("nest", "nest.c")

    def run(self, ctx, mode, i, rd):
        d = os.path.join(rd, "bin")
        os.makedirs(d)
        shutil.copy(self.bin, os.path.join(d, "nest"))
        data = os.path.join(rd, "data.txt")
        with open(data, "w") as f:
            f.write("nest")
        r = ctx.run([os.path.join(d, "nest"), "20", data], mode, rd, timeout=120)
        obs = {"status": r.status, "out": r.out.strip(), "err_tail": tail(r.err, 300)}
        if r.csv:
            obs.update(ctx.access_set(r, "%s.%s.%d" % (self.name, mode, i)))
        return obs


PROBES = [
    Ident("ident-names-dynamic", "#1111", NAMES_RULE, t_dyn, "gsleep"),
    Ident("ident-names-static", "#1111", NAMES_RULE, t_static, "gsleep-static"),
    Ident("ident-names-shebang", "#1111", NAMES_RULE, t_script, "gscript.sh"),
    Ident("ident-names-longname", "#1111 (comm keeps 15 bytes)", NAMES_RULE, t_long, "gateb-very-long"),
    Ident("ident-names-fexecve", "#1111 (AT_EMPTY_PATH: comm = file name on 6.14+)", NAMES_RULE, t_fexecve, "fexec-target"),
    Ident("ident-cmdline-title", "#1112", "child's cmdline after Node process.title, for traced and untracked observers, as untracked",
          t_title_node, "node", keys=("cmdline", "u_cmdline", "target_status")),
    Ident("ident-cmdline-rewrite", "#1112", "cmdline after an in-place argv rewrite (C) as untracked, both observers",
          t_rewrite, "gsleep", keys=("cmdline", "u_cmdline", "target_status")),
    Ident("ident-environ", "#1112", "environ equals the program's own environment and has no FSPY_LAUNCH (as untracked)",
          t_environ, "gsleep", keys=("environ_equal_own", "fspy_launch_in_environ", "target_status")),
    Auxv(),
    MmDenied("ident-mm-denied", "sandboxes, kernels without CONFIG_CHECKPOINT_RESTORE (PR_SET_MM -> EPERM)",
             "program runs; comm (stat/status/ps) as untracked; what a traced observer sees as exe is recorded",
             t_mmdenied, "gsleep"),
    ExeRace(),
    ExeOthers(),
    NodePsList(),
    Gdb("ident-gdb-attach", "real readers of /proc: gdb -p attach and bt",
        "traced-observer gdb: bt shows the program's function and 'info proc exe' as untracked; untracked-observer gdb recorded (D1)",
        t_gdb, "gsleep"),
    OddPaths(),
    Nest20(),
]
