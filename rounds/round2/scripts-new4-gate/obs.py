import json, sys, collections
# usage: obs.py RESULTS.jsonl [PREFIX...]: per probe and mode, verdicts and the maps/status observations of each run
pre = tuple(sys.argv[2:]) or ("",)
rows = collections.OrderedDict()
for l in open(sys.argv[1]):
    r = json.loads(l)
    if r.get("type") != "run" or not r["probe"].startswith(pre): continue
    o = r.get("obs") or {}
    ks = [k for k in o if any(s in k for s in ("peak", "maps", "status", "on_reg", "rss", "handled", "done", "mismatch"))]
    rows.setdefault((r["probe"], r["mode"]), []).append(r["verdict"] + "{" + ",".join("%s=%s" % (k, o[k]) for k in ks) + "}")
for (p, m), v in rows.items(): print(p, m, " ".join(v)[:300])
