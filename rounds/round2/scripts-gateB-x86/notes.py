"""python3 -I notes.py RESULTS.jsonl MODES PROBE...  -> verdict + note per mode (run 0)"""
import json, sys
path, modes, probes = sys.argv[1], sys.argv[2].split(","), sys.argv[3:]
R = {}
for l in open(path):
    r = json.loads(l)
    if r.get("type") == "run" and r["run"] == 0:
        R[(r["probe"], r["mode"])] = r
for p in probes:
    print("##", p)
    for m in modes:
        r = R.get((p, m))
        if r: print("  %-9s %-6s %s" % (m, r["verdict"], (r.get("note") or "")[:260].replace("\n", " ")))
