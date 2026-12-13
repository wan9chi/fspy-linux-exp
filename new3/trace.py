"""trace.py SLUG CASE PLAN REGEX -- NEW3 re-check oracle: run one prepared case repeatedly (lane t1) under fspy-cli
binaries and, for runs marked ':s', under strace too; report per run how many access rows fspy recorded matching REGEX
and how many matching open/openat calls strace saw (with their results).

PLAN: comma list of MODE[:s], MODE in untracked|main|new1|new2 (exp2 builds=new3: new1 = NEW2, new2 = NEW3).
Prerequisite: `lane.py prep SLUG --lane t1` and the case's earlier cases (see triage2/rep.sh). Output: JSON lines on
stdout and $EXP/trace/<slug>/<case>/run-<i>-<mode>.{out,err,strace.gz,hits.txt}."""
import gzip, json, os, re, subprocess, sys
H = os.path.join(os.environ["EXP"], "harness")
sys.path.insert(0, H)
from common import BIN, EXP, MODE_BIN, RESULTS, base_env, read_json  # noqa: E402
import lane  # noqa: E402

sl, cid, plan, rx = sys.argv[1], sys.argv[2], sys.argv[3].split(","), re.compile(sys.argv[4])
info = read_json(os.path.join(RESULTS, sl, "repo.json"))
case = next(c for c in info["cases"] if c["id"] == cid)
work = os.path.join(EXP, "lanes", "t1", "work", sl)
env = dict(base_env("t1", info["node"], lane.load_override(sl).get("env")), **case.get("env", {}))
vp = lane.find_vp(work, case.get("cwd", "."))
cwd = os.path.normpath(os.path.join(work, case.get("cwd", ".")))
out = os.path.join(EXP, "trace", sl, cid)
os.makedirs(out, exist_ok=True)
for i, p in enumerate(plan, 1):
    mode, _, flag = p.partition(":")
    base = os.path.join(out, f"run-{i}-{mode}{'-s' if flag else ''}")
    csvp = base + ".csv"
    argv = ["taskset", "-c", "0-1"]
    if flag:
        argv += ["strace", "-f", "-qq", "-e", "trace=open,openat,openat2", "-o", base + ".strace"]
    if MODE_BIN.get(mode):
        argv += [os.path.join(BIN, MODE_BIN[mode]), "-o", csvp]
    argv += [vp] + case["args"]
    with open(base + ".out", "wb") as fo, open(base + ".err", "wb") as fe:
        rc = subprocess.run(argv, cwd=cwd, env=dict(env, EXP_RUN_TAG=f"t1-trace-{i}"), stdout=fo, stderr=fe,
                            stdin=subprocess.DEVNULL, timeout=1800).returncode
    r = {"i": i, "mode": mode, "strace": bool(flag), "rc": rc}
    hits = []
    if os.path.exists(csvp):
        with open(csvp, errors="replace") as f:
            rows = [ln.strip() for ln in f if rx.search(ln)]
        r["fspy_rows"] = len(rows)
        hits += ["fspy " + x for x in sorted(set(rows))]
        os.unlink(csvp)
    if flag:
        sh = []
        with open(base + ".strace", errors="replace") as f:
            for ln in f:
                if rx.search(ln):
                    sh.append(ln.strip())
        r["strace_calls"] = len(sh)
        r["strace_ok"] = sum(1 for x in sh if not re.search(r"= -1 E", x))
        hits += ["strace " + x for x in sh]
        with open(base + ".strace", "rb") as f, gzip.open(base + ".strace.gz", "wb") as g:
            g.write(f.read())
        os.unlink(base + ".strace")
    with open(base + ".hits.txt", "w") as f:
        f.write("\n".join(hits) + "\n")
    print(json.dumps(r), flush=True)
