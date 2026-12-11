"""Cross-case group digest: python3 -I groups.py RESULTS_DIR [N]"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analyze  # noqa: E402

root = sys.argv[1]
n = int(sys.argv[2]) if len(sys.argv) > 2 else 15
out = os.path.join(os.path.dirname(root.rstrip("/")), "agg-" + os.path.basename(root.rstrip("/")))
rows, repos, groups = analyze.aggregate(out, [root])
tot = {}
for r in rows:
    for k in ("miss", "miss_kind_only", "miss_pattern_noise", "miss_symlink_target", "miss_cache_state", "miss_pseudo_fs", "extra"):
        try:
            tot[k] = tot.get(k, 0) + int(r[k] or 0)
        except ValueError:
            pass
print("cases", len(rows), "repos", len(repos), "totals", tot)
for kind in ("miss", "miss_kind", "extra"):
    print(f"== {kind} groups (by cases)")
    for g, e in list(groups[kind].items())[:n]:
        print(f"  {e['cases']:4d} cases {e['pairs']:7d} pairs  {g}   e.g. {e['examples'][0]}")
