# runs-summary.py RUNS_JSON CASE_DIR: per-mode rc, wall, peak tree RSS, segfault/killed markers
import json, os, sys
r = json.load(open(sys.argv[1])); d = sys.argv[2]
for m, v in r.items():
    if not isinstance(v, dict):
        print(m, v); continue
    err = ""
    try:
        err = open(os.path.join(d, m + ".err"), errors="replace").read()
    except OSError:
        pass
    marks = [w for w in ("Segmentation fault", "Killed", "core dumped") if w in err]
    print(f"{m}: rc={v.get('rc')} wall={v.get('wall')}s peak_tree_rss={round((v.get('peak_tree_rss_kb') or 0)/1048576,2)}GiB maxrss={round((v.get('maxrss_kb') or 0)/1048576,2)}GiB accesses={v.get('accesses')} timed_out={v.get('timed_out')} leftovers={v.get('leftovers')} marks={marks}")
