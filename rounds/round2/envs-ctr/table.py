"""Markdown real-case table. usage: python3 -I table.py CASES.jsonl SOAK_RESULTS_DIR MODES  (MODES e.g. untracked,new1,new2)"""
import json
import os
import sys

cases, soak, modes = sys.argv[1], sys.argv[2], sys.argv[3].split(",")
recs = {}
for line in open(cases):
    r = json.loads(line)
    recs[(r["repo"], r["target"])] = r  # a later run of the same case replaces the earlier one


def soak_class(repo, case):
    for d in soak.split(":"):  # several soak result dirs, first hit wins
        p = os.path.join(d, repo.replace("/", "__"), case, "result.json")
        try:
            return "|".join(json.load(open(p)).get("classes") or []) or "?"
        except (OSError, ValueError):
            continue
    return "?"


def cell(r, m):
    if r.get("prep_fail"):
        return "-"
    rc = (r.get("rc") or {}).get(m)
    w = (r.get("wall") or {}).get(m)
    u = (r.get("unique") or {}).get(m)
    s = "rc %s" % rc
    if w is not None:
        s += ", %.0f s" % w
    if u:
        s += ", %d acc" % u
    return s


hdr = ["case", "soak class"] + modes + ["classes (NEW2 / NEW1)", "verdict"]
print("| " + " | ".join(hdr) + " |")
print("|" + "---|" * len(hdr))
for (repo, case), r in recs.items():
    if r.get("prep_fail"):
        pf = r["prep_fail"]
        verdict = "ENV (%s)" % (pf.get("stage") if isinstance(pf, dict) else pf)
        cls = "-"
    else:
        c2 = "|".join(r.get("classes") or []) or "?"
        c1 = "|".join(r.get("n1_classes") or []) or "?"
        cls = "%s / %s" % (c2, c1)
        if "ENV_FAIL" in c2:
            verdict = "ENV"
        elif "BREAK" in c2 or "CRASH" in c2:
            verdict = "FAIL"
        else:
            verdict = "PASS"
        if r.get("break_modes"):
            verdict += " (rerun: %s)" % ",".join(r["break_modes"])
    x = r.get("xcheck")
    if x:
        verdict += "; strace: %s/%s paths, %s missing" % (x.get("strace_paths"), x.get("new2_paths"), x.get("missing_from_new2"))
    print("| " + " | ".join(["%s %s" % (repo, case), soak_class(repo, case)] + [cell(r, m) for m in modes] + [cls, verdict]) + " |")
