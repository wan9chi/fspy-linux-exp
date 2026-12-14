"""Run an arbitrary command in lane t1's prepared copy of SLUG with the lane env, untracked or under fspy-cli-MODE,
optionally under strace with extra args.
usage: python3 -I cs-cmd.py SLUG MODE OUTPREFIX CWDREL STRACE_ARGS_JSON -- CMD...   (STRACE_ARGS_JSON "" = no strace)"""
import json, os, subprocess, sys, time
sys.path.insert(0, os.path.expanduser("~/exp/harness"))
from common import EXP, BIN, OFFICIAL_RESULTS, base_env, read_json  # noqa: E402
from lane import load_override  # noqa: E402
sep = sys.argv.index("--")
sl, mode, out, cwdrel, st_json = sys.argv[1:sep]
cmd = sys.argv[sep + 1:]
info = read_json(os.path.join(OFFICIAL_RESULTS, sl, "repo.json"))
LANE = os.environ.get("LANE", "t1")
work = os.path.join(EXP, "lanes", LANE, "work", sl)
env = base_env(LANE, info["node"], load_override(sl).get("env"))
cwd = os.path.normpath(os.path.join(work, cwdrel))
wrap = [] if mode == "untracked" else [os.path.join(BIN, f"fspy-cli-{mode}"), "-o", out + ".csv"]
st = ([os.path.expanduser("~/exp/tools/strace-pkg/usr/bin/strace"), "-o", out + ".strace"] + json.loads(st_json)
      if st_json else [])
t0 = time.monotonic()
with open(out + ".out", "wb") as fo, open(out + ".err", "wb") as fe:
    rc = subprocess.run(st + wrap + cmd, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=fo, stderr=fe,
                        timeout=3600).returncode
print(json.dumps({"mode": mode, "rc": rc, "wall": round(time.monotonic() - t0, 1)}), flush=True)
