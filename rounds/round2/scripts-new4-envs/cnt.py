"""usage: python3 -I cnt.py cases.jsonl -> new1 vs new2 unique-count equality, classes, NOISE"""
import json, sys
eq = 0; d = []; noise = 0; n = 0
for l in open(sys.argv[1]):
    r = json.loads(l); n += 1
    u = r.get("unique") or {}
    a, b = u.get("new1"), u.get("new2")
    if a == b: eq += 1
    else: d.append("%s %+d (%.3f%%)" % (r["repo"].split("/")[1], b - a, 100.0 * abs(b - a) / a))
    if "NOISE" in (r.get("classes") or []): noise += 1
print("cases", n, "equal", eq, "noise-class", noise); print("; ".join(d))
