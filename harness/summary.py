"""Progress and anomaly digest for one machine's results.

usage: python3 -I summary.py [--since-file PATH] [--json]
Prints repos done/failed per lane, cases per class, anomalies not seen in the
previous digest (tracked via --since-file), disk and memory.
"""
import collections
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import EXP, RESULTS, disk_free_gb, mem_available_kb, read_json  # noqa: E402

ANOM = ("BREAK", "CRASH_SIG", "MISS", "MAPS", "FLAKY", "SLOW", "HARNESS_ERROR")


def main():
    since_file = None
    if "--since-file" in sys.argv:
        since_file = sys.argv[sys.argv.index("--since-file") + 1]
    seen = set(read_json(since_file, []) or []) if since_file else set()
    lanes = collections.defaultdict(lambda: collections.Counter())
    classes = collections.Counter()
    fails = collections.Counter()
    anomalies = []
    last10 = collections.defaultdict(list)
    n_cases_pass = collections.Counter()
    for rd in sorted(os.listdir(RESULTS)) if os.path.isdir(RESULTS) else []:
        p = os.path.join(RESULTS, rd)
        if "." in rd and (".attempt" in rd or ".partial" in rd):
            continue
        info = read_json(os.path.join(p, "repo.json"), {})
        lane = info.get("lane", "?")
        done = read_json(os.path.join(p, "done"))
        fail = read_json(os.path.join(p, "fail"))
        if done:
            lanes[lane]["done"] += 1
            okrepo = False
            for cid, cl in done["classes"].items():
                for c in cl:
                    classes[c] += 1
                if "PASS" in cl:
                    okrepo = True
                for c in cl:
                    if c in ANOM:
                        key = f"{rd}/{cid}:{c}" + (f"#{info['attempt']}" if info.get("attempt", 1) > 1 else "")
                        if key not in seen:
                            anomalies.append(key)
            if okrepo:
                lanes[lane]["pass_repos"] += 1
            last10[lane].append((done.get("at", ""), all("ENV_FAIL" in cl or "SKIPPED_BUDGET" in cl for cl in done["classes"].values())))
        elif fail:
            lanes[lane]["fail"] += 1
            fails[f"{fail.get('class')}:{fail.get('stage')}"] += 1
            last10[lane].append((fail.get("at", ""), True))
        else:
            lanes[lane]["running"] += 1
    out = {
        "time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "lanes": {k: dict(v) for k, v in sorted(lanes.items())},
        "classes": dict(classes.most_common()),
        "fails": dict(fails.most_common(8)),
        "new_anomalies": anomalies[:40],
        "n_new_anomalies": len(anomalies),
        "disk_free_gb": round(disk_free_gb(), 1),
        "mem_avail_gb": round(mem_available_kb() / 1e6, 1),
        "envfail_last10": {k: sum(1 for _, f in sorted(v)[-10:] if f) for k, v in last10.items()},
    }
    if since_file:
        with open(since_file, "w") as f:
            json.dump(sorted(seen | set(anomalies)), f)
    if "--json" in sys.argv:
        print(json.dumps(out))
    else:
        print(f"{out['time']} disk={out['disk_free_gb']}G mem={out['mem_avail_gb']}G")
        for k, v in out["lanes"].items():
            print(f"  lane {k}: {v}  envfail-last10={out['envfail_last10'].get(k, 0)}")
        print(f"  classes: {out['classes']}")
        print(f"  fails: {out['fails']}")
        if anomalies:
            print(f"  NEW ANOMALIES ({len(anomalies)}): " + " ".join(anomalies[:40]))


main()
