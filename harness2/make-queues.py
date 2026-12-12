"""Build round-2 queue files from round 1's per-machine results (run on the supervisor's machine).

  python3 -I make-queues.py R1_RESULTS OUT_DIR [--scans SCANS_DIR] [--signals-cache FILE]

R1_RESULTS holds round 1's vm/, cs/ and gha/ result dirs (<slug>/repo.json, <slug>/<case>/{new2,new1,main}.raw.gz).
Writes OUT_DIR/{vm,x86,arm}.jsonl and OUT_DIR/queues.json (counts, priority reasons, the Node 26 picks):
  vm.jsonl  round 1's VM repos, then the Node 26 pass           (VM lanes)
  arm.jsonl round 1's VM repos, no Node 26 pass                  (Actions ubuntu-24.04-arm)
  x86.jsonl round 1's Actions + codespace repos, then Node 26    (Actions ubuntu-24.04)
Commits are the SHAs round 1 actually ran (repo.json commit_used, else the pinned commit).
Also OUT_DIR/a5-{vm,x86}.jsonl: Gate A item A5 (b6-scan.json a5_cases), variant "a5" with a "cases" list, cases
where each ran (vm on the VM, gha and cs on Actions x86-64); vm.jsonl starts with the VM's A5 entries (prio -1).
Order (ROUND-2 §5): prio 0 = Next.js builds and cases flagged by the B6 / process-lookup scans; prio 1 = tsgo
typechecks and builds that run esbuild's binary or a Rust build tool (rolldown, rspack, swc); prio 2 = every other
repo that produced cases in round 1; prio 3 = the Node 26 pass (variant "node26", node 26); prio 4 = repos whose
round-1 setup failed (no tracked case to compare). Round 1's queue order within a priority.
Scans: SCANS_DIR/b6-scan.json (flagged_cases/_repos, next16_strict, next16_broad_only, next15_with_swc_binding) and
proc-scan.json (repos with inside_tree/outside_tree/unclear hits or round-1 trace evidence, and
round1_trace_process_enumeration) put a repo at prio 0.
No paths from the result dirs are written out: only repo names, SHAs, case ids and reasons.
"""
import argparse
import gzip
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import read_json, slug  # noqa: E402

SIGS = {
    "next_build": re.compile(r"/next/dist/build/(?:index|webpack-build|turbopack-build)"),
    "tsgo": re.compile(r"@typescript/native-preview-linux"),
    "esbuild": re.compile(r"@esbuild/linux-[^/]+/bin/esbuild$|/esbuild/bin/esbuild$"),
    "rolldown": re.compile(r"@rolldown/binding-linux"),
    "rspack": re.compile(r"@rspack/binding-linux"),
    "swc": re.compile(r"@swc/core-linux"),
}
CLEAN = {"PASS", "EXTRA", "MISS_KIND"}
MACHINES = ("vm", "cs", "gha")


def case_signals(cdir):
    for mode in ("new2", "new1", "main"):
        p = os.path.join(cdir, f"{mode}.raw.gz")
        if os.path.exists(p):
            hit = set()
            with gzip.open(p, "rt", encoding="utf-8", errors="replace") as g:
                for line in g:
                    s = line.rstrip().rstrip('")')
                    for k, r in SIGS.items():
                        if k not in hit and r.search(s):
                            hit.add(k)
            return sorted(hit)
    return None


def load_machine(root, m, cache):
    out = {}
    base = os.path.join(root, m)
    if not os.path.isdir(base):
        return out
    for d in sorted(os.listdir(base)):
        if ".attempt" in d or ".partial" in d:
            continue
        rp = os.path.join(base, d)
        info = read_json(os.path.join(rp, "repo.json"))
        if not info or "repo" not in info:
            continue
        done = read_json(os.path.join(rp, "done"))
        fail = read_json(os.path.join(rp, "fail"))
        cases = {}
        for c in info.get("cases") or []:
            cd = os.path.join(rp, c["id"])
            res = read_json(os.path.join(cd, "result.json")) or {}
            key = f"{m}/{d}/{c['id']}"
            if key not in cache:
                cache[key] = case_signals(cd)
            cases[c["id"]] = {"kind": c.get("kind"), "classes": res.get("classes") or (done or {}).get("classes", {}).get(c["id"], []),
                              "signals": cache[key] or []}
        out[info["repo"]] = {
            "machine": m, "repo": info["repo"], "commit": info.get("commit_used") or info.get("commit"),
            "category": info.get("category"), "stars": info.get("stars"), "monorepo": info.get("monorepo"),
            "tier": info.get("tier"), "r1_idx": info.get("idx"), "node": info.get("node"),
            "pm": (info.get("pm") or {}).get("name"), "override": bool(info.get("override")),
            "status": "done" if done else ("fail" if fail else "incomplete"),
            "fail_stage": (fail or {}).get("stage"), "secs": (done or {}).get("secs"), "cases": cases,
        }
    return out


def scan_flags(scans_dir):
    """slug -> reasons for prio 0, from the scans agent's b6-scan.json and proc-scan.json; plus the A5 case list."""
    flags, files, a5 = {}, [], []
    b6 = read_json(os.path.join(scans_dir, "b6-scan.json")) if scans_dir else None
    if b6:
        files.append("b6-scan.json")
        a5 = list(b6.get("a5_cases") or [])
        for key, why in (("flagged_cases", "scan:B6"), ("flagged_repos", "scan:B6"), ("next16_strict", "scan:next16"),
                         ("next16_broad_only", "scan:next16-broad"), ("next15_with_swc_binding", "scan:next15-swc")):
            for x in b6.get(key) or []:
                if isinstance(x, dict) and x.get("repo"):
                    flags.setdefault(slug(x["repo"]), set()).add(why)
    proc = read_json(os.path.join(scans_dir, "proc-scan.json")) if scans_dir else None
    if proc:
        files.append("proc-scan.json")
        for r in proc.get("repos") or []:
            cls = {h.get("class") for h in r.get("hits") or []} & {"inside_tree", "outside_tree", "unclear"}
            if cls or r.get("round1_trace_evidence"):
                flags.setdefault(slug(r["repo"]), set()).add("scan:proc")
        for k in proc.get("round1_trace_process_enumeration") or {}:
            parts = k.split("/")
            if len(parts) >= 2:
                flags.setdefault(parts[1], set()).add("scan:proc-trace")
    return flags, files, a5


def a5_queue(a5, data):
    """A5 (Gate A): the listed cases where each ran; vm cases on the VM, gha and cs cases on Actions x86-64."""
    groups = {}
    for x in a5:
        m = x["machine"]
        tgt = "vm" if m == "vm" else "x86"
        r = data.get(m, {}).get(x["repo"])
        if not r:
            continue
        g = groups.setdefault((tgt, x["repo"]), {"r": r, "cases": [], "machines": set()})
        if x["case"] not in g["cases"]:
            g["cases"].append(x["case"])
        g["machines"].add(m)
    out = {"vm": [], "x86": []}
    for (tgt, repo), g in groups.items():
        e = entry(g["r"], -1, ["A5"], sorted(g["machines"]))
        e.update(variant="a5", cases=g["cases"])
        out[tgt].append(e)
    return out


def priority(r, flags):
    why = sorted(flags.get(slug(r["repo"]), ()))
    if r["status"] != "done":
        return 4, why or [f"r1-{r['status']}:{r.get('fail_stage')}"]
    for cid, c in r["cases"].items():
        if "next_build" in c["signals"]:
            why.append(f"next-build:{cid}")
    if why:
        return 0, why
    for cid, c in r["cases"].items():
        s = set(c["signals"])
        if "tsgo" in s:
            why.append(f"tsgo:{cid}")
        elif c["kind"] == "build" and s & {"esbuild", "rolldown", "rspack", "swc"}:
            why.append(f"build-{'+'.join(sorted(s & {'esbuild', 'rolldown', 'rspack', 'swc'}))}:{cid}")
    return (1, why) if why else (2, [])


def entry(r, prio, why, machines):
    return {"repo": r["repo"], "commit": r["commit"], "category": r["category"], "stars": r["stars"],
            "monorepo": r["monorepo"], "tier": r["tier"], "r1_idx": r["r1_idx"], "r1_machines": machines,
            "prio": prio, "why": why[:6]}


def clean(r):
    return (r and r["status"] == "done" and r["node"] == 24 and not r["override"] and r["cases"]
            and all(c["classes"] and set(c["classes"]) <= CLEAN for c in r["cases"].values()))


def node26_picks(vm, x86, n=20):
    cands = [r for repo, r in vm.items() if clean(r) and clean(x86.get(repo))]
    # spread over package managers, cheapest first within each (the pass is an add-on)
    by_pm = {}
    for r in sorted(cands, key=lambda r: ((r["secs"] or 0) + (x86[r["repo"]]["secs"] or 0), r["repo"])):
        if (r["secs"] or 0) <= 1200:
            by_pm.setdefault(r["pm"], []).append(r)
    picks = []
    while len(picks) < n and any(by_pm.values()):
        for pm in sorted(by_pm, key=lambda p: (p != "pnpm", p)):
            if by_pm[pm] and len(picks) < n:
                picks.append(by_pm[pm].pop(0))
    return picks, len(cands)


def write_queue(path, entries):
    entries.sort(key=lambda e: (e["prio"], e["r1_idx"] if e["r1_idx"] is not None else 10**6, e["repo"]))
    with open(path, "w") as f:
        for i, e in enumerate(entries):
            e["idx"] = i
            f.write(json.dumps(e, sort_keys=True) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("r1")
    ap.add_argument("out")
    ap.add_argument("--scans", default="")
    ap.add_argument("--signals-cache", default="")
    a = ap.parse_args()
    cache = read_json(a.signals_cache, {}) if a.signals_cache else {}
    data = {m: load_machine(a.r1, m, cache) for m in MACHINES}
    if a.signals_cache:
        with open(a.signals_cache, "w") as f:
            json.dump(cache, f, sort_keys=True)
    flags, scan_files, a5 = scan_flags(a.scans)
    a5q = a5_queue(a5, data)
    os.makedirs(a.out, exist_ok=True)
    vm = data["vm"]
    x86 = dict(data["cs"])
    x86.update(data["gha"])  # a repo run on both: Actions metadata (same commit unless a fallback differed)
    picks, n_clean = node26_picks(vm, x86)
    for name in ("vm", "x86"):
        write_queue(os.path.join(a.out, f"a5-{name}.jsonl"), [dict(e) for e in a5q[name]])
    summary = {"scan_files": scan_files, "scan_flagged": {k: sorted(v) for k, v in sorted(flags.items())},
               "a5": {k: {e["repo"]: e["cases"] for e in v} for k, v in a5q.items()},
               "node26_candidates": n_clean, "node26": [p["repo"] for p in picks], "queues": {}}
    for name, src, with26 in (("vm", vm, True), ("arm", vm, False), ("x86", x86, True)):
        es = []
        for repo, r in src.items():
            ms = [m for m in MACHINES if repo in data[m]] if name == "x86" else ["vm"]
            if name == "x86":
                ms = [m for m in ms if m != "vm"]
            p, why = priority(r, flags)
            es.append(entry(r, p, why, ms))
        if name == "vm":
            es.extend(dict(e) for e in a5q["vm"])  # VM lanes take A5 first, then the sweep
        if with26:
            for r in picks:
                e = entry(x86[r["repo"]] if name == "x86" else r, 3, ["node26-pass"], ["vm", x86[r["repo"]]["machine"]])
                e.update(variant="node26", node=26)
                es.append(e)
        write_queue(os.path.join(a.out, f"{name}.jsonl"), es)
        summary["queues"][name] = {f"prio{p}": sum(1 for e in es if e["prio"] == p) for p in range(-1, 5)}
        summary["queues"][name]["total"] = len(es)
    queued = {slug(json.loads(ln)["repo"]) for n in ("vm", "x86") for ln in open(os.path.join(a.out, f"{n}.jsonl"))}
    summary["scan_flagged_not_queued"] = sorted(set(flags) - queued)
    with open(os.path.join(a.out, "queues.json"), "w") as f:
        json.dump(summary, f, indent=1, sort_keys=True)
    print(json.dumps(summary["queues"], indent=1), f"node26 picks {len(picks)} of {n_clean} clean", "scans:", scan_files or "none yet")


if __name__ == "__main__":
    main()
