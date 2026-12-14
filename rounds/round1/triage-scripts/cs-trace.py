"""strace an official case in lane t1's prepared copy, untracked or under fspy-cli-new / -main, with an absolute strace path.
usage: python3 -I cs-trace.py STRACE SLUG CASE OUT MODE   (MODE: untracked | new | main)"""
import json, os, subprocess, sys
sys.path.insert(0, os.path.expanduser("~/exp/harness"))
from common import EXP, BIN, OFFICIAL_RESULTS, base_env, read_json  # noqa: E402
from lane import find_vp, load_override  # noqa: E402
strace, sl, cid, out, mode = sys.argv[1:6]
info = read_json(os.path.join(OFFICIAL_RESULTS, sl, "repo.json"))
case = next(c for c in info["cases"] if c["id"] == cid)
LANE = os.environ.get("LANE", "t1")
work = os.path.join(EXP, "lanes", LANE, "work", sl)
env = base_env(LANE, info["node"], load_override(sl).get("env"))
vp = find_vp(work, case.get("cwd", "."))
cwd = os.path.normpath(os.path.join(work, case.get("cwd", ".")))
wrap = [] if mode == "untracked" else [os.path.join(BIN, f"fspy-cli-{mode}"), "-o", out + ".csv"]
argv = [strace, "-f", "-qq", "-y", "-s", "300", "-e", os.environ.get("TRACE", "trace=%file,%desc"), "-o", out] + wrap + [vp] + case["args"]
rc = subprocess.run(argv, cwd=cwd, env=dict(env, **case.get("env", {})), stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=1800).returncode
print(json.dumps({"rc": rc, "out": out, "tmp": os.path.join(EXP, "tmp", LANE)}))
