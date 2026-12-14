#!/bin/bash
# P3 pass 2 (VM): rerun the cases whose pass-1 runs were SIGKILLed by the other lane's reap (shared run tags).
cd ~/exp
python3 -I - <<'PY'
import json, os, shutil
want = set(l.strip() for l in open(os.path.expanduser("~/exp/triage/p3-rerun-cases.txt")) if l.strip())
p = json.load(open(os.path.expanduser("~/exp/timing/plan.json")))
p["cases"] = [c for c in p["cases"] if f"{c['repo']} {c['case']}" in want]
json.dump(p, open(os.path.expanduser("~/exp/timing/plan-rerun.json"), "w"), indent=1)
runs = os.path.expanduser("~/exp/timing/runs"); aside = os.path.expanduser("~/exp/timing/runs-pass1-killed")
for c in p["cases"]:
    sl = c["repo"].replace("/", "__")
    src = os.path.join(runs, sl, c["case"])
    if os.path.isdir(src):
        os.makedirs(os.path.join(aside, sl), exist_ok=True)
        shutil.move(src, os.path.join(aside, sl, c["case"]))
    try:
        os.remove(os.path.join(runs, sl, "done"))
    except FileNotFoundError:
        pass
print("rerun cases", len(p["cases"]), "repos", len({c["repo"] for c in p["cases"]}))
PY
echo "P3 PASS2 START $(date -u +%H:%MZ)"
python3 -I harness/timing.py run --lane T1 --cpus 0-1 --plan ~/exp/timing/plan-rerun.json --part 1/2 > ~/exp/timing/T1-pass2.log 2>&1 &
python3 -I harness/timing.py run --lane T2 --cpus 2-3 --plan ~/exp/timing/plan-rerun.json --part 2/2 > ~/exp/timing/T2-pass2.log 2>&1 &
sleep 10
bash ~/exp/triage/p3-shm-clean.sh > ~/exp/timing/shm-clean-pass2.log 2>&1 &
wait
echo "P3 PASS2 RUNS DONE $(date -u +%H:%MZ)"
python3 -I harness/timing.py report ~/exp/timing/plan.json ~/exp/timing > ~/exp/timing/report.txt 2>&1
echo "P3 PASS2 REPORT DONE $(date -u +%H:%MZ)"
