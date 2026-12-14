"""Section counts (worst verdict per probe per mode, repeats included) and non-pass listing.
usage: python3 -I counts.py RESULTS.jsonl [MODES]"""
import json, sys
from collections import OrderedDict, Counter
modes = (sys.argv[2] if len(sys.argv) > 2 else "main,new1,new2").split(",")
order = ["FAIL", "ERROR", "BASE-BAD", "D4", "KNOWN", "PASS", "BASE", "REF", "SKIP", "NO-BASE"]
recs = OrderedDict()
for l in open(sys.argv[1]):
    r = json.loads(l)
    if r.get("type") != "run":
        continue
    recs.setdefault((r["section"], r["probe"]), {}).setdefault(r["mode"], []).append(r)
secs = OrderedDict()
for (s, p), pm in recs.items():
    secs.setdefault(s, []).append((p, pm))
print("| section | " + " | ".join(modes) + " |\n|---|" + "---|" * len(modes))
nonpass = []
for s, lst in secs.items():
    nskip = sum(1 for p, pm in lst if "*" in pm)
    cells = []
    for m in modes:
        c = Counter()
        for p, pm in lst:
            if "*" in pm:
                continue
            vs = [r["verdict"] for r in pm.get(m, [])]
            if not vs:
                c["–"] += 1
                continue
            w = sorted(set(vs), key=lambda v: order.index(v) if v in order else 99)[0]
            c[w] += 1
            if w not in ("PASS",):
                nonpass.append((s, p, m, w, "%d/%d" % (vs.count(w), len(vs)), sorted(set((r.get("note") or "")[:300] for r in pm[m] if r["verdict"] == w))))
        cells.append(", ".join("%d %s" % (c[v], v) for v in order + ["–"] if c[v]))
    print("| §%s (%d run%s) | %s |" % (s, len(lst) - nskip, " + %d SKIP" % nskip if nskip else "", " | ".join(cells)))
print()
for s, lst in secs.items():
    for p, pm in lst:
        if "*" in pm:
            print("- §%s %s: %s %s" % (s, p, pm["*"][0]["verdict"], pm["*"][0].get("note", "")[:200]))
        bad = [r for r in pm.get("untracked", []) if r["verdict"] == "BASE-BAD"]
        if bad:
            print("- §%s %s untracked: BASE-BAD %d/%d %s" % (s, p, len(bad), len(pm["untracked"]), bad[0].get("note", "")[:200]))
for s, p, m, w, frac, notes in nonpass:
    print("- §%s %s %s: %s %s — %s" % (s, p, m, w, frac, " ;; ".join(notes)))
