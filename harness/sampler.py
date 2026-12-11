"""Samples a run's process tree once a second.

Process set = descendants of the root PID plus our processes whose environment
carries EXP_RUN_TAG=<tag> (catches daemons that were reparented).
Records peak process count, the largest /proc/PID/maps line count of any single
process (with its comm), and peak summed RSS.
"""
import os
import threading
import time

PAGE = os.sysconf("SC_PAGE_SIZE")


def _read(path, mode="r"):
    try:
        with open(path, mode) as f:
            return f.read()
    except OSError:
        return None


class Sampler(threading.Thread):
    def __init__(self, root, tag, interval=1.0):
        super().__init__(daemon=True)
        self.root = root
        self.needle = f"EXP_RUN_TAG={tag}".encode()
        self.interval = interval
        self.stop_ev = threading.Event()
        self.uid = os.getuid()
        self.self_pid = os.getpid()
        self.env_cache = {}  # (pid, starttime) -> bool
        self.peak_procs = 0
        self.peak_maps = 0
        self.peak_maps_comm = ""
        self.peak_rss_kb = 0
        self.samples = 0

    def stop(self):
        self.stop_ev.set()
        self.join(timeout=5)

    def run(self):
        t0 = time.monotonic()
        while not self.stop_ev.is_set():
            try:
                self.sample()
            except Exception:  # never let sampling kill the run
                pass
            # 5 Hz for the first 5 s so short runs still get a few samples, then 1 Hz
            self.stop_ev.wait(0.2 if time.monotonic() - t0 < 5 else self.interval)

    def sample(self):
        ppid = {}
        start = {}
        for d in os.listdir("/proc"):
            if not d.isdigit():
                continue
            pid = int(d)
            st = _read(f"/proc/{pid}/stat")
            if not st:
                continue
            rest = st[st.rfind(")") + 2:].split()
            # rest[0]=state rest[1]=ppid ... starttime is field 22 => rest[19]
            try:
                ppid[pid] = int(rest[1])
                start[pid] = rest[19]
            except (IndexError, ValueError):
                continue
        children = {}
        for pid, pp in ppid.items():
            children.setdefault(pp, []).append(pid)
        procs = set()
        stack = [self.root]
        while stack:
            p = stack.pop()
            if p in procs:
                continue
            procs.add(p)
            stack.extend(children.get(p, ()))
        for pid in ppid:
            if pid in procs or pid == self.self_pid:
                continue
            key = (pid, start.get(pid))
            hit = self.env_cache.get(key)
            if hit is None:
                try:
                    if os.stat(f"/proc/{pid}").st_uid != self.uid:
                        hit = False
                    else:
                        env = _read(f"/proc/{pid}/environ", "rb") or b""
                        hit = self.needle + b"\0" in env or env.endswith(self.needle)
                except OSError:
                    hit = False
                self.env_cache[key] = hit
            if hit:
                procs.add(pid)
        procs = {p for p in procs if p in ppid}
        rss = 0
        for p in procs:
            sm = _read(f"/proc/{p}/statm")
            if sm:
                try:
                    rss += int(sm.split()[1]) * PAGE // 1024
                except (IndexError, ValueError):
                    pass
            mp = _read(f"/proc/{p}/maps", "rb")
            if mp is not None:
                n = mp.count(b"\n")
                if n > self.peak_maps:
                    self.peak_maps = n
                    self.peak_maps_comm = (_read(f"/proc/{p}/comm") or "").strip()
        self.samples += 1
        self.peak_procs = max(self.peak_procs, len(procs))
        self.peak_rss_kb = max(self.peak_rss_kb, rss)

    def result(self):
        return {
            "peak_procs": self.peak_procs,
            "peak_maps": self.peak_maps,
            "peak_maps_comm": self.peak_maps_comm,
            "peak_tree_rss_kb": self.peak_rss_kb,
            "samples": self.samples,
        }
