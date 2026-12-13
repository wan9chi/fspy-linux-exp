"""Plan-style tables from results.jsonl: probe | why | untracked | main | NEW1 | NEW2 | result (NEW2 vs the rule).
usage: python3 -I summarize.py RESULTS.jsonl [MODES] [WIDTH]   (MODES default untracked,main,new1,new2;
WIDTH cuts each cell's observation to that many characters)"""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import driver  # noqa: E402

path = sys.argv[1]
modes = (sys.argv[2] if len(sys.argv) > 2 and sys.argv[2] else "untracked,main,new1,new2").split(",")
width = int(sys.argv[3]) if len(sys.argv) > 3 else 0
probes = {p.name: p for p in driver.ALL}
recs = {}
order = []
for l in open(path):
    r = json.loads(l)
    if r.get("type") != "run":
        continue
    if r["probe"] not in recs:
        order.append(r["probe"])
        recs[r["probe"]] = {}
    recs[r["probe"]].setdefault(r["mode"], []).append(r)


def cell(rs, p):
    if not rs:
        return "–"
    vs = [r["verdict"] for r in rs]
    top = []
    for v in ["FAIL", "ERROR", "BASE-BAD", "D4", "KNOWN", "PASS", "BASE", "REF", "SKIP"]:
        if v in vs:
            top.append("%s%s" % (v, " %d/%d" % (vs.count(v), len(vs)) if len(vs) > 1 else ""))
    o = rs[0].get("obs") or {}
    b = p.brief(o) if (o and p) else ""
    if width and len(b) > width:
        b = b[: width - 1] + "…"
    return (" ".join(top) + (": " + b if b else "")).replace("|", "\\|").replace("\n", " ")


def result(pr):
    n2 = pr.get(modes[-1]) or pr.get("*") or []
    vs = {r["verdict"] for r in n2}
    for v in ("FAIL", "ERROR", "SKIP", "KNOWN", "D4"):
        if v in vs:
            return v
    return "PASS" if vs <= {"PASS"} and vs else "/".join(sorted(vs))


sec = None
for name in order:
    p = probes.get(name)
    pr = recs[name]
    s = p.section if p else "?"
    if s != sec:
        sec = s
        print("\n## §%s\n\n| probe | why | %s | %s result |\n|---|---|%s---|" % (s, " | ".join(modes), modes[-1], "---|" * len(modes)))
    if "*" in pr:
        print("| %s | %s | %s | %s |" % (name, p.why if p else "", (pr["*"][0]["verdict"] + ": " + pr["*"][0].get("note", "")[:200]).replace("|", "\\|") + " |" * (len(modes) - 1), pr["*"][0]["verdict"]))
        continue
    print("| %s | %s | %s | %s |" % (name, (p.why if p else "").replace("|", "\\|"), " | ".join(cell(pr.get(m), p) for m in modes), result(pr)))
