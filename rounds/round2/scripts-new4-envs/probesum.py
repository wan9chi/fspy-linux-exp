"""usage: python3 -I probesum.py results.jsonl  -> per-probe verdicts (new1 / new2 / main), counts, differences"""
import json, sys, collections
v = collections.defaultdict(lambda: collections.defaultdict(list))
for l in open(sys.argv[1]):
    r = json.loads(l)
    if r.get("type") != "run": continue
    v[r["probe"]][r["mode"]].append(r["verdict"])
def agg(xs):
    if not xs: return "-"
    c = collections.Counter(xs)
    if len(c) == 1: return xs[0]
    return "/".join("%s:%d" % kv for kv in c.most_common())
modes = [m for m in ("main", "new1", "new2") if any(m in d for d in v.values())]
tot = {m: collections.Counter() for m in modes}
diffs = []
for p, d in v.items():
    row = {m: agg(d.get(m, [])) for m in modes}
    for m in modes:
        # final verdict: FAIL if any run failed (repeat-failing reruns included), as summarize.py's column
        xs = d.get(m, [])
        fin = "FAIL" if "FAIL" in xs else (xs[0] if xs else "-")
        tot[m][fin] += 1
    f1 = "FAIL" if "FAIL" in d.get("new1", []) else agg(d.get("new1", []))
    f2 = "FAIL" if "FAIL" in d.get("new2", []) else agg(d.get("new2", []))
    if f1 != f2: diffs.append((p, row))
print("rows", len(v))
for m in modes: print(m, dict(tot[m]))
print("differences new1 vs new2:")
for p, row in diffs: print(" ", p, row)
