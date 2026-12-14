"""Row-by-row observation diff between two modes (first run of each): python3 -I diff-modes.py RESULTS.jsonl A B"""
import json, sys
path, A, B = sys.argv[1], sys.argv[2], sys.argv[3]
SKIP = {"elapsed", "set_file", "err_tail", "traceback", "set_hash", "paths_hash", "launcher", "accesses"}
recs = {}
for l in open(path):
    r = json.loads(l)
    if r.get("type") == "run" and r["mode"] in (A, B) and r["run"] == 0:
        recs.setdefault(r["probe"], {})[r["mode"]] = r
for p, m in recs.items():
    if A not in m or B not in m:
        continue
    a, b = m[A], m[B]
    oa, ob = a.get("obs") or {}, b.get("obs") or {}
    d = [(k, oa.get(k), ob.get(k)) for k in sorted(set(oa) | set(ob)) if k not in SKIP and oa.get(k) != ob.get(k)]
    if a["verdict"] != b["verdict"] or d:
        print("%s: verdict %s -> %s" % (p, a["verdict"], b["verdict"]))
        for k, x, y in d:
            print("   %s: %s | %s" % (k, str(x)[:230].replace("\n", "⏎"), str(y)[:230].replace("\n", "⏎")))
