"""Print results.jsonl compactly. usage: python3 -I show.py RESULTS.jsonl [PROBE_PREFIX] [--full]"""
import json
import sys
path = sys.argv[1]
pre = sys.argv[2] if len(sys.argv) > 2 and not sys.argv[2].startswith("--") else ""
full = "--full" in sys.argv
for l in open(path):
    r = json.loads(l)
    if r.get("type") != "run" or not r["probe"].startswith(pre):
        continue
    o = r.get("obs") or {}
    print("%s %s#%s %s %s" % (r["probe"], r["mode"], r["run"], r["verdict"], (r.get("note") or "")[:700]))
    if full or r["verdict"] not in ("PASS", "BASE", "REF"):
        print("    " + json.dumps({k: v for k, v in o.items() if k != "traceback"})[:1500])
        if "traceback" in o:
            print(o["traceback"][-1500:])
