# usage: python3 -I summarize.py results.jsonl  -> per-probe worst verdict per mode; §4.2 obs diff new1 (NEW3) vs new2 (NEW4)
import json, sys, re
from collections import defaultdict, OrderedDict
rank = {"PASS": 0, "BASE": 0, "REF": 0, "SKIP": 0, "KNOWN": 1, "D4": 2, "FAIL": 3}
worst = OrderedDict(); fails = defaultdict(lambda: defaultdict(lambda: [0, 0])); obs = defaultdict(dict); notes = {}
for line in open(sys.argv[1]):
    r = json.loads(line)
    if r.get("type") != "run": continue
    p, m, v = r["probe"], r["mode"], r["verdict"]
    worst.setdefault(p, {"section": r["section"]})
    cur = worst[p].get(m)
    if cur is None or rank.get(v, 3) > rank.get(cur, 3): worst[p][m] = v
    fails[p][m][1] += 1; fails[p][m][0] += v == "FAIL"
    if r.get("run") == 0 and m not in obs[p]: obs[p][m] = r.get("obs") or {}
    if v in ("FAIL", "D4"): notes[(p, m)] = (r.get("note") or "")[:300]
norm = lambda s: re.sub(r"\b\d{3,}\b", "N", json.dumps(s, sort_keys=True))
print("| probe | sec | untracked | main | NEW3 (new1) | NEW4 (new2) | NEW4 obs vs NEW3 (run 0) |"); print("|---|---|---|---|---|---|---|")
for p, w in worst.items():
    a, b = obs[p].get("new1", {}), obs[p].get("new2", {})
    diff = [k for k in sorted(set(a) | set(b)) if k != "err_tail" and norm(a.get(k)) != norm(b.get(k))]
    cell = lambda m: w.get(m, "-") + (" %d/%d" % tuple(fails[p][m]) if fails[p][m][0] else "")
    print("| %s | %s | %s | %s | %s | %s | %s |" % (p, w["section"], cell("untracked"), cell("main"), cell("new1"), cell("new2"), "same" if not diff else "differs: " + ", ".join(diff)))
print()
for (p, m), n in sorted(notes.items()):
    if m in ("new1", "new2"): print("- %s %s: %s" % (p, {"new1": "NEW3", "new2": "NEW4"}[m], n.replace("\n", " ")))
