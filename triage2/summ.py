"""summ.py RUNS_JSON LABEL -- one line: label mode=rc/wall per mode"""
import json, sys
r = json.load(open(sys.argv[1]))
print(sys.argv[2], " ".join(f"{m}={v.get('rc')}/{v.get('wall')}s" for m, v in r.items() if isinstance(v, dict) and "rc" in v))
