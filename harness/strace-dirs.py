"""Classify MISS_KIND ReadDir>Read paths of a case with an strace of the untracked run.

usage: python3 -I strace-dirs.py STRACE_OUT CASE_DIR REPO_DIR TMPDIR
STRACE_OUT from: strace -f -qq -y -e trace=openat,openat2,getdents64,getdents -o OUT <vp> run ...
Prints counts: how many of main's ReadDir-only dirs were listed (getdents) vs only opened.
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analyze  # noqa: E402
from common import TOOLS  # noqa: E402

out, case_dir, repo, tmp = sys.argv[1:5]
norm = analyze.Normalizer(tmp, repo, TOOLS, os.path.expanduser("~"))
listed, opened, failed = set(), set(), set()
GD = re.compile(r"getdents(?:64)?\(\d+<([^>]*)>")
OP = re.compile(r'openat2?\((?:AT_FDCWD|\d+)<([^>]*)>, "([^"]*)",[^)]*O_DIRECTORY[^)]*\) = (-?\d+)(?:<([^>]*)>)?')
with open(out, errors="replace") as f:
    for line in f:
        m = GD.search(line)
        if m:
            listed.add(norm(m.group(1)))
            continue
        m = OP.search(line)
        if m:
            if m.group(4):
                opened.add(norm(m.group(4)))
            else:
                failed.add(norm(os.path.normpath(os.path.join(m.group(1), m.group(2)))))
ctx = json.load(open(os.path.join(case_dir, "..", "ctx.json")))
onorm = analyze.Normalizer(ctx["tmp"], ctx["repo"], ctx["tools"], ctx["home"])
sets = analyze.access_sets(case_dir, onorm)
# recompute the full miss_kind list
n1, n2, m = sets["new1"], sets["new2"], sets["main"]
union = n1 | n2
union_paths = {p for p, _ in union}
full = sorted(p for p, k in m - union if k == "ReadDir" and p in union_paths)
stats = {"readdir_kind_miss": len(full), "listed_in_strace": 0, "opened_only": 0, "open_failed": 0, "not_seen": 0}
ex = {"listed_in_strace": [], "opened_only": [], "open_failed": [], "not_seen": []}
for p in full:
    k = "listed_in_strace" if p in listed else ("opened_only" if p in opened else ("open_failed" if p in failed else "not_seen"))
    stats[k] += 1
    if len(ex[k]) < 8:
        ex[k].append(p)
print(json.dumps({"stats": stats, "examples": ex}, indent=1))
