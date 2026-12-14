"""Run an arbitrary command in lane $LANE's prepared copy of SLUG with the lane env, untracked or under fspy-cli-new/-main.
usage: python3 -I lane-cmd.py SLUG MODE OUTPREFIX CWD_REL [strace:FILTER] -- CMD...
Prints one JSON line (mode, rc, wall). stdout/stderr go to OUTPREFIX.out/.err; the CSV to OUTPREFIX.csv."""
import json, os, subprocess, sys, time
sys.path.insert(0, os.path.expanduser("~/exp/harness"))
from common import EXP, BIN, OFFICIAL_RESULTS, base_env, read_json  # noqa: E402
from lane import load_override  # noqa: E402
i = sys.argv.index("--")
sl, mode, out, rel = sys.argv[1:5]
opts, cmd = sys.argv[5:i], sys.argv[i + 1:]
info = read_json(os.path.join(OFFICIAL_RESULTS, sl, "repo.json"))
LANE = os.environ.get("LANE", "t1")
work = os.path.join(EXP, "lanes", LANE, "work", sl)
env = base_env(LANE, info["node"], load_override(sl).get("env"))
env["PATH"] = os.path.join(work, "node_modules", ".bin") + ":" + env["PATH"]
wrap = [] if mode == "untracked" else [os.path.join(BIN, f"fspy-cli-{mode}"), "-o", out + ".csv"]
st = []
for o in opts:
    if o.startswith("strace:"):
        sbin = next(p for p in ("/usr/bin/strace", os.path.expanduser("~/exp/tools/strace-pkg/usr/bin/strace")) if os.path.exists(p))
        st = [sbin, "-f", "-qq", "-y", "-s", "200", "-e", o[7:], "-o", out + ".strace"]
t0 = time.monotonic()
with open(out + ".out", "wb") as fo, open(out + ".err", "wb") as fe:
    rc = subprocess.run(st + wrap + cmd, cwd=os.path.join(work, rel), env=env, stdin=subprocess.DEVNULL, stdout=fo, stderr=fe,
                        timeout=3600).returncode
print(json.dumps({"mode": mode, "rc": rc, "wall": round(time.monotonic() - t0, 1)}), flush=True)
