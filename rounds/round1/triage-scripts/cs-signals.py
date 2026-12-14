"""Run an official case in lane t1's prepared copy (untracked / new / main), optionally under strace that records only
execve and fatal signals, so a crashing process can be named.
usage: python3 -I cs-signals.py SLUG CASE MODE OUTPREFIX [strace]"""
import json, os, subprocess, sys, time
sys.path.insert(0, os.path.expanduser("~/exp/harness"))
from common import EXP, BIN, OFFICIAL_RESULTS, base_env, read_json  # noqa: E402
from lane import find_vp, load_override  # noqa: E402
sl, cid, mode, out = sys.argv[1:5]
use_strace = len(sys.argv) > 5 and sys.argv[5] == "strace"
info = read_json(os.path.join(OFFICIAL_RESULTS, sl, "repo.json"))
case = next(c for c in info["cases"] if c["id"] == cid)
LANE = os.environ.get("LANE", "t1")
work = os.path.join(EXP, "lanes", LANE, "work", sl)
env = dict(base_env(LANE, info["node"], load_override(sl).get("env")), **case.get("env", {}))
vp = find_vp(work, case.get("cwd", "."))
cwd = os.path.normpath(os.path.join(work, case.get("cwd", ".")))
wrap = [] if mode == "untracked" else [os.path.join(BIN, f"fspy-cli-{mode}"), "-o", out + ".csv"]
# STRACE_FILTER (JSON list) replaces the default execve + fatal-signal filter
filt = json.loads(os.environ["STRACE_FILTER"]) if os.environ.get("STRACE_FILTER") else [
    "-e", "trace=execve", "-e", "signal=SIGSEGV,SIGBUS,SIGABRT,SIGILL,SIGKILL"]
st = ([os.path.expanduser("~/exp/tools/strace-pkg/usr/bin/strace"), "-f", "-qq", "-s", "200"] + filt
      + ["-o", out + ".strace"] if use_strace else [])
t0 = time.monotonic()
with open(out + ".out", "wb") as fo, open(out + ".err", "wb") as fe:
    rc = subprocess.run(st + wrap + [vp] + case["args"], cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=fo, stderr=fe,
                        timeout=3600).returncode
try:
    os.remove(out + ".csv")
except OSError:
    pass
print(json.dumps({"mode": mode, "strace": use_strace, "rc": rc, "wall": round(time.monotonic() - t0, 1)}), flush=True)
