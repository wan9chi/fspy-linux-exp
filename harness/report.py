"""Markdown tables for the final report.

  python3 -I report.py AGG_DIR [--timing ENV=report.json ...] [--p4 ENV=results.jsonl ...] > tables.md
AGG_DIR is the output of `analyze.py aggregate` over every machine's results root (env = root dir name).
"""
import argparse
import collections
import csv
import json
import math
import os
import statistics


def fnum(x, d=2):
    try:
        return f"{float(x):.{d}f}"
    except (TypeError, ValueError):
        return "–"


def ints(x):
    try:
        return int(float(x))
    except (TypeError, ValueError):
        return 0


def table(head, rows):
    out = ["| " + " | ".join(head) + " |", "|" + "|".join("---" for _ in head) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(c) for c in r) + " |")
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("agg")
    ap.add_argument("--timing", action="append", default=[])
    ap.add_argument("--p4", action="append", default=[])
    a = ap.parse_args()
    cases = list(csv.DictReader(open(os.path.join(a.agg, "cases.csv"))))
    repos = list(csv.DictReader(open(os.path.join(a.agg, "repos.csv"))))
    groups = json.load(open(os.path.join(a.agg, "groups.json")))
    envs = sorted({r["env"] for r in repos})
    out = []

    # ---- coverage
    out.append("## Coverage\n")
    rows = []
    for e in envs:
        rs = [r for r in repos if r["env"] == e]
        cs = [c for c in cases if c["env"] == e]
        pass_repos = {c["repo"] for c in cs if "PASS" in c["classes"].split("|")}
        tracked = [c for c in cs if c["classes"] and "ENV_FAIL" not in c["classes"].split("|") and "ENV_SKIP" not in c["classes"]]
        rows.append([e, len(rs), sum(r["status"] == "done" for r in rs), sum(r["status"] == "fail" for r in rs),
                     sum(r["status"] == "incomplete" for r in rs), len(cs), len(tracked), len(pass_repos)])
    out.append(table(["machine", "repos tried", "repos done", "repo setup failed", "incomplete", "cases", "cases tracked", "repos with a PASS case"], rows))
    fails = collections.Counter((r["env"], r["fail"]) for r in repos if r["fail"])
    if fails:
        out.append("\nRepo setup failures: " + ", ".join(f"{e} {f} ×{n}" for (e, f), n in fails.most_common()))
    cat = collections.Counter((c["env"], c["category"]) for c in cases if "PASS" in c["classes"])
    out.append("\nPASS cases by category: " + ", ".join(f"{e} {k} {n}" for (e, k), n in sorted(cat.items())))
    pms = collections.Counter((r["env"], r["pm"]) for r in repos if r["status"] == "done")
    out.append("\nDone repos by package manager: " + ", ".join(f"{e} {k} {n}" for (e, k), n in sorted(pms.items())))
    nodes = collections.Counter((r["env"], r["node"]) for r in repos if r["status"] == "done")
    out.append("\nDone repos by Node major: " + ", ".join(f"{e} v{k} {n}" for (e, k), n in sorted(nodes.items())))

    # ---- classes
    out.append("\n## Classes per machine (a case can have several)\n")
    allc = ["PASS", "BREAK", "FLAKY", "CRASH_SIG", "MAIN_FAIL", "MISS", "MISS_KIND", "EXTRA", "NOISE", "MAPS", "SLOW", "ENV_FAIL", "ENV_SKIP", "HARNESS_ERROR"]
    rows = []
    for e in envs:
        cnt = collections.Counter(x for c in cases if c["env"] == e for x in c["classes"].split("|") if x)
        rows.append([e] + [cnt.get(k, 0) for k in allc])
    out.append(table(["machine"] + allc, rows))
    bad = [c for c in cases if set(c["classes"].split("|")) & {"BREAK", "FLAKY", "CRASH_SIG", "MISS", "MAPS", "HARNESS_ERROR", "MAIN_FAIL"}]
    if bad:
        out.append("\nCases with BREAK, FLAKY, CRASH_SIG, MISS, MAPS, MAIN_FAIL or HARNESS_ERROR:\n")
        out.append(table(["machine", "repo", "case", "classes", "rc u/n1/m/n2", "miss", "maps u/n1/n2/m"],
                         [[c["env"], c["repo"], c["case"], c["classes"], f"{c['u_rc']}/{c['n1_rc']}/{c['m_rc']}/{c['n2_rc']}", c["miss"],
                           f"{c['u_maps']}/{c['n1_maps']}/{c['n2_maps']}/{c['m_maps']}"] for c in bad]))

    # ---- access buckets
    out.append("\n## Access comparison totals (rows over all tracked cases)\n")
    keys = ["n_new1", "n_main", "noise", "miss", "miss_kind_only", "miss_pattern_noise", "miss_spelling", "miss_symlink_alias", "miss_symlink_target", "miss_cache_state", "miss_pseudo_fs", "extra"]
    rows = []
    for e in envs:
        cs = [c for c in cases if c["env"] == e and c["n_new1"] != ""]
        rows.append([e, len(cs)] + [sum(ints(c[k]) for c in cs) for k in keys])
    out.append(table(["machine", "cases"] + keys, rows))
    for kind, title, n in (("miss", "MISS groups", 30), ("miss_kind", "Kind-only MISS groups (main kind > new kinds)", 15), ("extra", "EXTRA groups (top 25 by cases)", 25)):
        g = groups.get(kind) or {}
        out.append(f"\n### {title}: {len(g)} groups\n")
        if g:
            out.append(table(["group", "cases", "rows", "examples"],
                             [[k, v["cases"], v["pairs"], "<br>".join(v["examples"][:3])]
                              for k, v in sorted(g.items(), key=lambda kv: (-kv[1]["cases"], -kv[1]["pairs"], kv[0]))[:n]]))

    # ---- extra breakdown
    bd_p = os.path.join(a.agg, "extra_breakdown.json")
    if os.path.exists(bd_p):
        bd = json.load(open(bd_p))
        out.append("\n### EXTRA rows by kind and by root (path-level EXTRA, all tracked cases)\n")
        for bk, title in (("extra_by_kind", "kind"), ("extra_by_root", "root")):
            keys2 = sorted({k for e in bd for k in (bd[e].get(bk) or {})},
                           key=lambda k: -sum((bd[e].get(bk) or {}).get(k, 0) for e in bd))[:15]
            out.append(table([title] + sorted(bd), [[k] + [(bd[e].get(bk) or {}).get(k, 0) for e in sorted(bd)] for k in keys2]))
            out.append("")

    # ---- maps / memory
    out.append("\n## Peak mappings and memory (tracked cases with all four modes)\n")
    rows = []
    for e in envs:
        cs = [c for c in cases if c["env"] == e and all(c[k] not in ("", "0") for k in ("u_maps", "n1_maps", "n2_maps", "m_maps"))]
        if not cs:
            continue
        dn = [max(ints(c["n1_maps"]), ints(c["n2_maps"])) - ints(c["u_maps"]) for c in cs]
        dm = [ints(c["m_maps"]) - ints(c["u_maps"]) for c in cs]
        rr = [ints(c["n1_tree_rss"]) / ints(c["u_tree_rss"]) for c in cs if ints(c["u_tree_rss"]) and ints(c["n1_tree_rss"])]
        rm = [ints(c["m_tree_rss"]) / ints(c["u_tree_rss"]) for c in cs if ints(c["u_tree_rss"]) and ints(c["m_tree_rss"])]
        rows.append([e, len(cs), statistics.median(dn), max(dn), statistics.median(dm), max(dm),
                     fnum(statistics.median(rr)) if rr else "–", fnum(statistics.median(rm)) if rm else "–"])
    out.append(table(["machine", "cases", "new−untracked maps median", "max", "main−untracked maps median", "max",
                      "new/untracked tree RSS median", "main/untracked"], rows))

    # ---- overhead
    if a.timing:
        out.append("\n## Overhead (P3, medians per case, wall clock)\n")
        rows = []
        for spec in a.timing:
            e, p = spec.split("=", 1)
            if not os.path.exists(p):
                continue
            t = json.load(open(p))
            s = t["summary"]
            rows.append([e, t["n"]] + [f"{fnum(s[k]['geomean'], 3)} / {fnum(s[k]['p90'], 3)} / {fnum(s[k]['max'], 3)}" for k in ("n_u", "m_u", "n_m")]
                        + [sum(1 for r in t["rows"] if r["n_m"] > 1.25)])
        out.append(table(["machine", "cases", "new/untracked geomean / p90 / max", "main/untracked", "new/main", "cases new/main > 1.25"], rows))
        for spec in a.timing:
            e, p = spec.split("=", 1)
            if not os.path.exists(p):
                continue
            t = json.load(open(p))
            out.append(f"\nSlowest new/main on {e}:\n")
            out.append(table(["repo", "case", "untracked s", "new s", "main s", "new/main", "new/untracked"],
                             [[r["repo"], r["case"], fnum(r["u"], 1), fnum(r["n"], 1), fnum(r["m"], 1), fnum(r["n_m"], 3), fnum(r["n_u"], 3)]
                              for r in sorted(t["rows"], key=lambda r: -r["n_m"])[:8]]))

    # ---- P4
    if a.p4:
        out.append("\n## Cache end to end (P4)\n")
        rows = []
        for spec in a.p4:
            e, p = spec.split("=", 1)
            if not os.path.exists(p):
                continue
            for l in open(p):
                if not l.strip():
                    continue
                r = json.loads(l)
                for impl in ("new", "main"):
                    x = r.get(impl)
                    if not x:
                        continue
                    k = lambda run: "".join({"hit": "H", "miss": "M", "notcached": "N"}.get(t[1], "?") for t in (x.get(run) or {}).get("tasks", []))
                    rows.append([e, r["repo"], r["case"], impl, k("run1"), k("run2"), k("run3"), k("run4"),
                                 (x.get("probe") or {}).get("file", "–"), ", ".join(x.get("false_hits", [])) or "none",
                                 len(x.get("false_misses", [])), len(x.get("run2_not_hit", []))])
                if r.get("error"):
                    rows.append([e, r["repo"], r["case"], "–", "error: " + r["error"], "", "", "", "", "", "", ""])
        out.append("H hit, M miss, N not cached, one letter per task.\n")
        out.append(table(["machine", "repo", "case", "impl", "run1", "run2", "run3 (edit)", "run4 (new file)", "edited file", "false hits", "run4 misses", "run2 not hit"], rows))

    # ---- env fail
    out.append("\n## Why cases could not be compared (case ENV_FAIL, untracked run failed)\n")
    ef = collections.Counter((c["env"], c["env_fail"] or "?") for c in cases if "ENV_FAIL" in c["classes"].split("|"))
    out.append(table(["machine", "reason", "cases"], [[e, k, n] for (e, k), n in ef.most_common(30)]))

    # ---- repo list
    out.append("\n## Repos\n")
    pc = collections.Counter((c["env"], c["repo"]) for c in cases if "PASS" in c["classes"].split("|"))
    out.append(table(["machine", "repo", "commit", "status", "pm", "node", "vp", "cases", "PASS cases"],
                     [[r["env"], r["repo"], (r["commit"] or "")[:12], r["status"] + (f" ({r['fail']})" if r["fail"] else ""), r["pm"], r["node"],
                       (r["vp_version"] or "").replace("|", "/")[:24], r["n_cases"], pc.get((r["env"], r["repo"]), 0)] for r in repos]))
    print("\n".join(out))


if __name__ == "__main__":
    main()
