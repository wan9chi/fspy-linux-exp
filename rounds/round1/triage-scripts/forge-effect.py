"""kenn-io/forge c1-check FLAKY triage: run only the @effect/language-service diagnostics step N rounds of
untracked / new / main in lane t1's prepared copy, same env as the lane. usage: python3 -I forge-effect.py N OUTDIR"""
import json, os, subprocess, sys, time
sys.path.insert(0, os.path.expanduser("~/exp/harness"))
from common import EXP, BIN, OFFICIAL_RESULTS, base_env, read_json  # noqa: E402
from lane import load_override  # noqa: E402
n, outd = int(sys.argv[1]), sys.argv[2]
sl = "kenn-io__forge"
info = read_json(os.path.join(OFFICIAL_RESULTS, sl, "repo.json"))
case = next(c for c in info["cases"] if c["id"] == "c1-check")
LANE = os.environ.get("LANE", "t1")
work = os.path.join(EXP, "lanes", LANE, "work", sl)
env = dict(base_env(LANE, info["node"], load_override(sl).get("env")), **case.get("env", {}), NODE_PATH="../node_modules")
cmd = ["node", "node_modules/@effect/language-service/cli.js", "diagnostics", "--project", "tsconfig.json",
       "--format", "text", "--severity", "error"]
for i in range(1, n + 1):
    for mode in ("untracked", "new", "main"):
        wrap = [] if mode == "untracked" else [os.path.join(BIN, f"fspy-cli-{mode}"), "-o", f"{outd}/{mode}.{i}.csv"]
        t0 = time.monotonic()
        with open(f"{outd}/{mode}.{i}.out", "wb") as fo, open(f"{outd}/{mode}.{i}.err", "wb") as fe:
            rc = subprocess.run(["nice", "-n", "19"] + wrap + cmd, cwd=os.path.join(work, "frontend"), env=env,
                                stdin=subprocess.DEVNULL, stdout=fo, stderr=fe, timeout=1800).returncode
        last = open(f"{outd}/{mode}.{i}.out", errors="replace").read().strip().splitlines()[-1:] or [""]
        err = open(f"{outd}/{mode}.{i}.err", errors="replace").read().strip().splitlines()[-1:] or [""]
        print(f"{mode} run {i} rc={rc} wall={time.monotonic()-t0:.1f} out={last[0][:60]!r} err={err[0][:90]!r}", flush=True)
        try:
            os.remove(f"{outd}/{mode}.{i}.csv")
        except OSError:
            pass
print("DONE", flush=True)
