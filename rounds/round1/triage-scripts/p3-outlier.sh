#!/bin/bash
# Rerun the single P3 outlier (cloudflare/sandbox-sdk c4) on a quiet VM; keep the pass-1 data aside.
cd ~/exp
python3 -I - <<'PY'
import json, os, shutil
p = json.load(open(os.path.expanduser("~/exp/timing/plan.json")))
p["cases"] = [c for c in p["cases"] if c["repo"] == "cloudflare/sandbox-sdk" and c["case"] == "c4-examples-check-bundles"]
json.dump(p, open(os.path.expanduser("~/exp/timing/plan-outlier.json"), "w"), indent=1)
d = os.path.expanduser("~/exp/timing/runs/cloudflare__sandbox-sdk")
aside = os.path.expanduser("~/exp/timing/runs-outlier-first/cloudflare__sandbox-sdk")
os.makedirs(aside, exist_ok=True)
shutil.move(os.path.join(d, "c4-examples-check-bundles"), os.path.join(aside, "c4-examples-check-bundles"))
os.remove(os.path.join(d, "done"))
print("cases", len(p["cases"]))
PY
python3 -I harness/timing.py run --lane T1 --cpus 0-1 --plan ~/exp/timing/plan-outlier.json --part 1/1 > ~/exp/timing/T1-outlier.log 2>&1
echo "OUTLIER RUN DONE $(date -u +%H:%MZ)"
