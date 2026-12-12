"""§4.4 signals delivered to a traced tree (D5).

Each scenario: sigwrap (run under the mode) starts the workload as the leader of its own process group and records
its exit status. The driver waits for the workload's ready marker (all processes up), delivers the signal, lets
the survivors finish by creating the `go` marker, then checks statuses, output files and leftover processes
(found by a unique GATEB_TAG in their environment). No sleeps decide anything; waits are synchronisation with
generous timeouts.
"""
import os
import signal
import uuid

from core import SRC, Probe, Skip, judge_keys, kill_group, read, sha, short, tail, wait_for


def tagged(tag):
    """pids (with comm and state) whose environment carries GATEB_TAG=tag; zombies have no environment."""
    needle = ("GATEB_TAG=" + tag).encode() + b"\0"
    out = {}
    for d in os.listdir("/proc"):
        if not d.isdigit():
            continue
        try:
            with open("/proc/%s/environ" % d, "rb") as f:
                env = f.read()
            if needle not in env:
                continue
            st = open("/proc/%s/stat" % d).read()
            r = st.rindex(")")
            out[int(d)] = (st[st.index("(") + 1:r], st[r + 2])
        except (OSError, ValueError):
            continue
    return out


def group(pgid):
    """{pid: state} of processes in process group pgid."""
    res = {}
    for d in os.listdir("/proc"):
        if not d.isdigit():
            continue
        try:
            st = open("/proc/%s/stat" % d).read()
            r = st.rindex(")")
            f = st[r + 2:].split()
            if int(f[2]) == pgid:
                res[int(d)] = f[0]
        except (OSError, ValueError, IndexError):
            continue
    return res


def gone(pid):
    try:
        st = open("/proc/%d/stat" % pid).read()
        return st[st.rindex(")") + 2] in "ZX"
    except OSError:
        return True


class Sig(Probe):
    section = "4.4"
    why = "D5: signals delivered to a traced tree"
    rule = "same top-process exit status, output files and leftover processes (none) as untracked"
    compare = ("top_status", "outputs", "leftovers", "stop_ok")
    timeout = 120

    def __init__(self, workload, sig):
        self.workload, self.sig = workload, sig
        self.name = "sig-%s-%s" % (workload, sig.lower())
        self.why = {"node": "a Node build with worker_threads and child processes",
                    "go": "a Go tool with goroutines and child processes",
                    "pipe": "a shell pipeline of three sh processes"}[workload] + " — " + {
            "INT": "SIGINT to its process group (Ctrl-C)", "TERM": "SIGTERM to the top process",
            "KILL1": "SIGKILL to one child", "STOPCONT": "SIGSTOP then SIGCONT to the group"}[sig]

    def prepare(self, ctx):
        self.sigwrap = ctx.build_c("sigwrap", "sigwrap.c")
        if self.workload == "node":
            self.cmd = [ctx.need("node"), os.path.join(SRC, "js", "sig-node.mjs")]
        elif self.workload == "go":
            self.cmd = [ctx.build_go("sigtree", "sigtree")]
        else:
            self.cmd = [ctx.need("sh"), os.path.join(SRC, "sh", "sig-pipe.sh")]
        self.cmd[0] = os.path.abspath(self.cmd[0])

    def ready(self, out):
        if self.workload == "pipe":
            return all(os.path.exists(os.path.join(out, "ready.%d" % n)) for n in (1, 2, 3))
        return os.path.exists(os.path.join(out, "ready"))

    def victim(self, out):
        if self.workload == "pipe":
            return int(read(os.path.join(out, "ready.2")).strip())
        return int(read(os.path.join(out, "ready")).split()[0])

    def run(self, ctx, mode, i, rd):
        out = os.path.join(rd, "out")
        os.makedirs(out)
        tag = uuid.uuid4().hex
        status = os.path.join(rd, "status")
        h = ctx.start([self.sigwrap, status] + self.cmd + [out], mode, rd, env={"GATEB_TAG": tag})
        obs = {"stop_ok": "n/a"}
        try:
            if not wait_for(lambda: self.ready(out) or h["p"].poll() is not None, 60) or not self.ready(out):
                r = ctx.finish(h, timeout=5)
                return {"status": "not-ready", "top_status": read(status, "").strip(), "err_tail": tail(r.err, 400)}
            top = int(read(status + ".pid").strip())
            obs["procs_before"] = len(tagged(tag))
            if self.sig == "INT":
                os.killpg(top, signal.SIGINT)
            elif self.sig == "TERM":
                os.kill(top, signal.SIGTERM)
            elif self.sig == "KILL1":
                v = self.victim(out)
                os.kill(v, signal.SIGKILL)
                wait_for(lambda: gone(v), 30)
            elif self.sig == "STOPCONT":
                os.killpg(top, signal.SIGSTOP)
                st = wait_for(lambda: (lambda g: g and all(s in "TtZ" for s in g.values()))(group(top)), 30)
                os.killpg(top, signal.SIGCONT)
                ct = wait_for(lambda: not any(s in "Tt" for s in group(top).values()), 30)
                obs["stop_ok"] = "stopped-and-continued" if st and ct else ("stop-timeout" if not st else "cont-timeout")
            if self.sig in ("INT", "TERM"):
                wait_for(lambda: os.path.exists(status), 30)
            open(os.path.join(out, "go"), "w").close()
            r = ctx.finish(h, timeout=90)
        finally:
            if h["p"].poll() is None:
                kill_group(h["p"].pid)
        left = wait_for(lambda: not tagged(tag), 20) is not None
        rest = tagged(tag)
        for pid in rest:
            try:
                os.kill(pid, signal.SIGKILL)
            except OSError:
                pass
        outputs = {}
        for f in sorted(os.listdir(out)):
            if f == "go" or f.startswith("ready") or f.endswith(".ready") or f.endswith(".tmp"):
                continue
            data = read(os.path.join(out, f), b"", binary=True)
            outputs[f] = data.decode("utf-8", "replace").strip() if len(data) < 200 else sha(data)
        obs.update({"status": r.status, "top_status": read(status, "missing").strip(), "outputs": outputs,
                    "leftovers": len(rest), "leftover_procs": sorted("%s:%s" % v for v in rest.values()),
                    "settled": left, "err_tail": tail(ctx.norm(r.err, rd), 300)})
        return obs

    def judge_base(self, ctx, obs):
        if obs.get("status") == "not-ready":
            return "workload never became ready untracked"
        if self.sig in ("INT", "TERM") and not obs.get("top_status", "").startswith("signal:"):
            return "untracked top process did not die from the signal (signal ignored in this environment?)"

    def brief(self, obs):
        return "top %s, outputs %s, leftovers %s" % (obs.get("top_status"), short(obs.get("outputs"), 60), obs.get("leftovers"))


PROBES = [Sig(w, s) for w in ("node", "go", "pipe") for s in ("INT", "TERM", "KILL1", "STOPCONT")]
