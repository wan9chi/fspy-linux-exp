"""Compare round-2 case classes with round 1's (ROUND-2.md §5).

  python3 -I compare-rounds.py --r1 R1_RESULTS --explained explained.json --out OUT_DIR MACHINE=DIR [MACHINE=DIR ...]

R1_RESULTS: round 1's results root with vm/, cs/, gha/ (<slug>/repo.json, done|fail, <case>/result.json).
MACHINE=DIR: a round-2 results root (<slug>/ dirs; Actions artifacts extracted into one dir per machine).
MACHINE is vm, arm or x86; round-1 reference machines: vm -> vm, arm -> vm, x86 -> the repo's r1_machines
(queue field, else gha then cs). `<slug>~node26` dirs compare with the same repo's round-1 (Node 24) result;
`<slug>~a5` dirs (retired A5-only entries) are ignored.

Per case (round-2 mode mapping: classes judge NEW2; result.json "new1" holds NEW1's own classes, same run):
  same                     same class set (EXTRA, MISS_KIND and SLOW ignored)
  FIX_REGRESSION:X         round 1 had no X, NEW2 has X (BREAK, CRASH_SIG, FLAKY, MAPS) and NEW1 in the same run
                           doesn't: blocker candidate
  DRIFT:X                  as above but NEW1 shows X too: drift (registry, network, time), goes on the drift list
  ENV_FAIL_NEW             round 1 ran the case tracked, round 2's untracked run failed (or setup failed): drift
  MISS_MATCHED:G..         MISS whose rows all have a round-1 shape in the same case (any machine); group from
                           explained.json (G1 = MISS_KIND, always matched)
  MISS_CANDIDATE:G..       MISS rows not in the same case's round-1 rows but matching a group signature: triage
  MISS_NEW                 MISS rows that match nothing: new group, triage
  FIXED:X                  round 1 had X, NEW2 doesn't (NEW1 still X -> fixed by the stack; else gone in both)
  NEW_COVERAGE             round 1 had no tracked result (ENV_FAIL, skipped, no case), round 2 does
  MAIN_FAIL_NEW / _GONE    main-only changes, informational
  NOT_RUN:<cls>            SKIPPED_BUDGET / SKIPPED_DISK / HARNESS_ERROR / incomplete repo
Writes OUT_DIR/compare.csv, compare.json and summary.md (aggregate table per machine and the lists to act on).
"""
import argparse
import csv
import json
import os
import re
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analyze import generic, group_key  # noqa: E402
from common import read_json  # noqa: E402

IGNORED = {"EXTRA", "MISS_KIND", "SLOW"}
BAD = ("BREAK", "CRASH_SIG", "FLAKY", "MAPS")
NOT_RUN = {"SKIPPED_BUDGET", "SKIPPED_DISK", "HARNESS_ERROR", "NO_RUN"}
REF = {"vm": ["vm"], "arm": ["vm"], "x86": ["gha", "cs"]}
SEVERITY = ["FIX_REGRESSION", "MISS_NEW", "MISS_CANDIDATE", "DRIFT", "ENV_FAIL_NEW", "NOT_RUN", "MISS_MATCHED",
            "FIXED", "NEW_COVERAGE", "NEW_CASE", "MAIN_FAIL_NEW", "MAIN_FAIL_GONE", "same"]
# signatures of round-1 groups that recur in other cases (candidates only; same-case matching is the real matcher)
SIGNATURES = [
    ("G12", re.compile(r"fspy_preload_")),
    ("G3", re.compile(r"/@types/node/[^/]+\.jsx?$")),
    ("G7", re.compile(r"/postcss\.config\.[a-z]+$")),
    ("G9", re.compile(r"/node_modules/(?:@[^/]+/)?[^/]+/package\.json$")),
    ("G13", re.compile(r"^(?:\$TMP|/tmp)/")),
]
DIGITS = re.compile(r"\d+")


def shape(row):
    kind, _, path = row.partition(" ")
    return kind + " " + DIGITS.sub("N", generic(path))


def load_explained(path):
    out = defaultdict(list)  # (repo, case token) -> [(group, class, machine, note)]
    for k, v in (read_json(path, {}) or {}).items():
        m = re.match(r"^(\S+/\S+)\s+(\S+)(.*)$", k)
        if not m:
            continue
        repo, ctok, rest = m.groups()
        mach = "cs" if "(codespace)" in rest else "gha" if "(gha)" in rest else "vm"
        cls = next((c for c in ("BREAK", "FLAKY", "MISS", "MAPS", "CRASH_SIG", "MAIN_FAIL") if c in rest), "")
        if isinstance(v, dict):
            grp, cls, note = v.get("group", ""), v.get("class", cls), v.get("note", "")
        else:
            g = re.search(r"\b([GBFMSE]\d+)\b", v)
            grp, note = (g.group(1) if g else "explained"), v
        for tok in ctok.split("/"):
            out[(repo, tok)].append({"group": grp, "class": cls, "machine": mach, "note": note[:160]})
    return out


def explained_for(expl, repo, cid):
    hits = []
    for (r, tok), es in expl.items():
        if r == repo and (cid == tok or cid.startswith(tok + "-")):
            hits.extend(es)
    return hits


def load_r1(root):
    data = {}
    for m in ("vm", "cs", "gha"):
        base = os.path.join(root, m)
        data[m] = {}
        if not os.path.isdir(base):
            continue
        for d in os.listdir(base):
            if ".attempt" in d or ".partial" in d:
                continue
            rp = os.path.join(base, d)
            info = read_json(os.path.join(rp, "repo.json"))
            if not info:
                continue
            done = read_json(os.path.join(rp, "done"))
            fail = read_json(os.path.join(rp, "fail"))
            cases = {}
            for c in info.get("cases") or []:
                res = read_json(os.path.join(rp, c["id"], "result.json"))
                if res is None:
                    res = {"classes": (done or {}).get("classes", {}).get(c["id"], [])}
                cases[c["id"]] = res
            data[m][d] = {"status": "done" if done else "fail" if fail else "incomplete",
                          "fail": fail, "repo": info.get("repo"), "cases": cases}
    return data


def r1_ref(r1, machine, sl, r1_machines):
    order = [m for m in (r1_machines or []) if m in r1 and (machine != "x86" or m != "vm")] or REF[machine]
    for m in order + [m for m in ("vm", "gha", "cs") if m not in order]:
        if sl in r1[m]:
            return m, r1[m][sl]
    return None, None


def miss_rows(res):
    return list(((res or {}).get("cmp") or {}).get("miss_sample") or [])


def match_miss(r2res, sl, cid, repo, r1, expl):
    rows = miss_rows(r2res)
    r1_shapes, r1_keys, r1_had = set(), set(), []
    for m in ("vm", "gha", "cs"):
        rr = r1[m].get(sl)
        res = (rr or {}).get("cases", {}).get(cid)
        if res and "MISS" in (res.get("classes") or []):
            r1_had.append(m)
            r1_shapes |= {shape(x) for x in miss_rows(res)}
            r1_keys |= set(((res.get("cmp") or {}).get("miss_groups") or {}).keys())
    groups = sorted({e["group"] for e in explained_for(expl, repo, cid) if e["class"] in ("MISS", "")}) or \
        (["r1-same-case"] if r1_had else [])
    unmatched = [x for x in rows if shape(x) not in r1_shapes]
    total = ((r2res.get("cmp") or {}).get("miss") or len(rows))
    complete = total <= len(rows)
    if r1_had and not unmatched and complete:
        return "MISS_MATCHED", groups, []
    keys2 = set(((r2res.get("cmp") or {}).get("miss_groups") or {}).keys())
    if r1_had and keys2 and keys2 <= r1_keys:
        return "MISS_MATCHED", groups + ["coarse"], unmatched[:5]
    cands = set()
    for x in unmatched or rows:
        path = x.partition(" ")[2]
        for g, rx in SIGNATURES:
            if rx.search(path):
                cands.add(g)
                break
    if cands:
        return "MISS_CANDIDATE", sorted(cands), unmatched[:10]
    return "MISS_NEW", [], unmatched[:10]


def core(cls):
    return set(cls or []) - IGNORED


def compare_case(machine, sl, repo, cid, r2res, r1m, r1case, r1, expl):
    c2 = list(r2res.get("classes") or [])
    n1 = ((r2res.get("new1") or {}).get("classes")) or []
    tags, miss_info = [], {}
    if set(c2) & NOT_RUN:
        return [f"NOT_RUN:{'+'.join(sorted(set(c2) & NOT_RUN))}"], miss_info
    if r1case is None:
        tags.append("NEW_CASE")
        c1 = []
    else:
        c1 = list(r1case.get("classes") or [])
    k1, k2 = core(c1), core(c2)
    r1_tracked = bool(k1) and "ENV_FAIL" not in k1 and not (k1 & NOT_RUN)
    if "ENV_FAIL" in k2:
        if r1_tracked:
            tags.append("ENV_FAIL_NEW")
        elif not tags:
            tags.append("same")
        return tags, miss_info
    if not r1_tracked and "NEW_CASE" not in tags:
        tags.append("NEW_COVERAGE")
    for x in BAD:
        if x in k2 and x not in k1:
            tags.append(f"{'DRIFT' if x in n1 else 'FIX_REGRESSION'}:{x}")
        elif x in k1 and x not in k2 and r1_tracked:
            tags.append(f"FIXED:{x}{'(new1 still)' if x in n1 else '(gone in both)'}")
    if "MISS" in k2:
        verdict, groups, unmatched = match_miss(r2res, sl, cid, repo, r1, expl)
        tags.append(f"{verdict}:{'+'.join(groups) or '-'}")
        miss_info = {"miss": (r2res.get("cmp") or {}).get("miss"), "groups": groups, "unmatched": unmatched}
    if "MAIN_FAIL" in k2 and "MAIN_FAIL" not in k1 and r1_tracked:
        tags.append("MAIN_FAIL_NEW")
    if "MAIN_FAIL" in k1 and "MAIN_FAIL" not in k2:
        tags.append("MAIN_FAIL_GONE")
    if not tags:
        tags.append("same")
    return tags, miss_info


def primary(tags):
    for s in SEVERITY:
        if any(t == s or t.startswith(s + ":") for t in tags):
            return s
    return tags[0].split(":")[0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--r1", required=True)
    ap.add_argument("--explained", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("roots", nargs="+", help="MACHINE=DIR")
    a = ap.parse_args()
    r1 = load_r1(a.r1)
    expl = load_explained(a.explained)
    rows = []
    for spec in a.roots:
        machine, _, root = spec.partition("=")
        assert machine in REF, f"machine must be one of {sorted(REF)}: {spec}"
        for d in sorted(os.listdir(root)):
            rp = os.path.join(root, d)
            info = read_json(os.path.join(rp, "repo.json"))
            if not os.path.isdir(rp) or not info or ".attempt" in d or ".partial" in d or ".dup-" in d:
                continue
            sl, _, variant = d.partition("~")
            if variant == "a5":
                continue  # A5-only entries were retired (cases lacked earlier cases' outputs); see a5-from-sweep.py
            repo = info.get("repo")
            r1m, r1repo = r1_ref(r1, machine, sl, info.get("r1_machines"))
            done = read_json(os.path.join(rp, "done"))
            fail = read_json(os.path.join(rp, "fail"))
            base = {"machine": machine, "slug": sl, "variant": variant, "repo": repo, "r1_machine": r1m or "",
                    "r1_status": (r1repo or {}).get("status", "absent")}
            if not done:
                st = "fail" if fail else "incomplete"
                if st == "incomplete":
                    tags = ["NOT_RUN:incomplete"]
                elif (r1repo or {}).get("status") == "done" and any(
                        "ENV_FAIL" not in (c.get("classes") or []) for c in r1repo["cases"].values()):
                    tags = [f"ENV_FAIL_NEW:setup-{(fail or {}).get('stage')}"]
                else:
                    tags = ["same"]
                rows.append(dict(base, case="(repo)", r1_classes=(r1repo or {}).get("status", ""),
                                 r2_classes=f"{st}:{(fail or {}).get('class', '')}:{(fail or {}).get('stage', '')}",
                                 new1_classes="", tags="|".join(tags), verdict=primary(tags), r1_groups="",
                                 miss="", miss_groups="", unmatched="", noise="", env_fail=(fail or {}).get("stage", "")))
                continue
            for c in info.get("cases") or []:
                cid = c["id"]
                r2res = read_json(os.path.join(rp, cid, "result.json")) or {"classes": done.get("classes", {}).get(cid, ["NO_RUN"])}
                r1case = (r1repo or {}).get("cases", {}).get(cid)
                tags, mi = compare_case(machine, sl, repo, cid, r2res, r1m, r1case, r1, expl)
                eg = explained_for(expl, repo, cid)
                rows.append(dict(base, case=cid, r1_classes="|".join((r1case or {}).get("classes") or []),
                                 r2_classes="|".join(r2res.get("classes") or []),
                                 new1_classes="|".join((r2res.get("new1") or {}).get("classes") or []),
                                 tags="|".join(tags), verdict=primary(tags),
                                 r1_groups="+".join(sorted({e["group"] for e in eg})),
                                 miss=mi.get("miss", ""), miss_groups="+".join(mi.get("groups", [])),
                                 unmatched=" ;; ".join(mi.get("unmatched", []))[:2000],
                                 noise=((r2res.get("cmp") or {}).get("noise", "")), env_fail=r2res.get("env_fail", "")))
    os.makedirs(a.out, exist_ok=True)
    fields = ["machine", "slug", "variant", "repo", "case", "r1_machine", "r1_status", "r1_classes", "r2_classes",
              "new1_classes", "verdict", "tags", "r1_groups", "miss", "miss_groups", "unmatched", "noise", "env_fail"]
    with open(os.path.join(a.out, "compare.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    with open(os.path.join(a.out, "compare.json"), "w") as f:
        json.dump(rows, f, indent=1)
    write_summary(a.out, rows)


def write_summary(out, rows):
    machines = sorted({r["machine"] for r in rows})
    L = ["# Round 2 vs round 1, per case", "",
         "Verdicts: see compare-rounds.py docstring. Classes judge NEW2; new1_classes is NEW1 in the same run.", ""]
    L.append("| machine | repos | cases | " + " | ".join(SEVERITY) + " |")
    L.append("|---|---|---|" + "---|" * len(SEVERITY))
    for m in machines:
        rs = [r for r in rows if r["machine"] == m]
        cnt = Counter(r["verdict"] for r in rs)
        L.append(f"| {m} | {len({(r['slug'], r['variant']) for r in rs})} | {sum(1 for r in rs if r['case'] != '(repo)')} | "
                 + " | ".join(str(cnt.get(s, 0)) for s in SEVERITY) + " |")
    L += ["", "Class counts (cases; a case counts once per class):", "",
          "| machine | round | " + " | ".join(("PASS", "ENV_FAIL") + BAD + ("MISS", "MISS_KIND", "MAIN_FAIL", "SLOW")) + " |",
          "|---|---|" + "---|" * 10]
    for m in machines:
        rs = [r for r in rows if r["machine"] == m and r["case"] != "(repo)"]
        for rnd, key in (("r1", "r1_classes"), ("r2 (NEW2)", "r2_classes"), ("r2 NEW1", "new1_classes")):
            cnt = Counter(c for r in rs for c in set(r[key].split("|")) if c)
            L.append(f"| {m} | {rnd} | " + " | ".join(str(cnt.get(c, 0)) for c in ("PASS", "ENV_FAIL") + BAD + ("MISS", "MISS_KIND", "MAIN_FAIL", "SLOW")) + " |")
    for title, pref in (("FIX_REGRESSION (blocker candidates)", "FIX_REGRESSION"), ("DRIFT (NEW1 fails too)", "DRIFT"),
                        ("ENV_FAIL_NEW (drift list)", "ENV_FAIL_NEW"), ("MISS_NEW (new groups: triage)", "MISS_NEW"),
                        ("MISS_CANDIDATE (signature only: triage)", "MISS_CANDIDATE"), ("MISS_MATCHED", "MISS_MATCHED"),
                        ("FIXED", "FIXED"), ("NOT_RUN", "NOT_RUN")):
        sel = [r for r in rows if any(t.startswith(pref) for t in r["tags"].split("|"))]
        L += ["", f"## {title}: {len(sel)}", ""]
        for r in sel[:300]:
            v = f"~{r['variant']}" if r["variant"] else ""
            L.append(f"- {r['machine']} {r['repo']}{v} {r['case']}: r1 `{r['r1_classes']}` ({r['r1_machine']}) -> r2 `{r['r2_classes']}`"
                     f" new1 `{r['new1_classes']}` [{r['tags']}]" + (f" r1 groups {r['r1_groups']}" if r["r1_groups"] else "")
                     + (f" env_fail {r['env_fail']}" if r["env_fail"] else "")
                     + (f"\n  unmatched: {r['unmatched'][:400]}" if r["unmatched"] else ""))
    with open(os.path.join(out, "summary.md"), "w") as f:
        f.write("\n".join(L) + "\n")
    print("\n".join(L[:6 + len(machines)]))


if __name__ == "__main__":
    main()
