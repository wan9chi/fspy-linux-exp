"""Build the 'Repos and commits' appendix from an aggregate repos.csv: one row per repo, full commit, per-env status."""
import csv, sys, collections
rows = list(csv.DictReader(open(sys.argv[1])))
passes = collections.Counter()
ncases = collections.Counter()
for c in csv.DictReader(open(sys.argv[2])):
    ncases[(c["env"], c["repo"])] += 1
    if "PASS" in c["classes"].split("|"):
        passes[(c["env"], c["repo"])] += 1
by = collections.OrderedDict()
for r in sorted(rows, key=lambda r: r["repo"].lower()):
    by.setdefault(r["repo"], []).append(r)
envname = {"vm": "VM", "cs": "CS", "gha": "GHA"}
out = ["| repo | commit | VM | CS | GHA |", "|---|---|---|---|---|"]
for repo, rs in by.items():
    commits = sorted({r["commit"] for r in rs if r["commit"]})
    cells = {}
    for r in rs:
        st = r["status"]
        if st == "done":
            cell = f"{passes[(r['env'], repo)]}/{ncases[(r['env'], repo)]}"
        else:
            cell = (r["fail"] or st).replace("ENV_FAIL:", "")
        cells[r["env"]] = cell
    out.append(f"| {repo} | {' '.join(commits) or '–'} | {cells.get('vm','')} | {cells.get('cs','')} | {cells.get('gha','')} |")
print(f"{len(by)} repos; cells are PASS cases / cases, or the setup failure.\n")
print("\n".join(out))
