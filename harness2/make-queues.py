"""Build round-2 queue files from round 1's per-machine results (run on the supervisor's machine).

  python3 -I make-queues.py R1_RESULTS OUT_DIR [--scans SCANS_DIR] [--signals-cache FILE]

R1_RESULTS holds round 1's vm/, cs/ and gha/ result dirs (<slug>/repo.json, <slug>/<case>/{new2,new1,main}.raw.gz).
Writes OUT_DIR/{vm,x86,arm}.jsonl and OUT_DIR/queues.json (counts, priority reasons, the Node 26 picks):
  vm.jsonl  round 1's VM repos, then the Node 26 pass           (VM lanes)
  arm.jsonl round 1's VM repos, no Node 26 pass                  (Actions ubuntu-24.04-arm)
  x86.jsonl round 1's Actions + codespace repos, then Node 26    (Actions ubuntu-24.04)
Commits are the SHAs round 1 actually ran (repo.json commit_used, else the pinned commit).
Order (ROUND-2 §5): prio 0 = Next.js builds and cases flagged by the B6 / process-lookup scans; prio 1 = tsgo
typechecks and builds that run esbuild's binary or a Rust build tool (rolldown, rspack, swc); prio 2 = every other
repo that produced cases in round 1; prio 3 = the Node 26 pass (variant "node26", node 26); prio 4 = repos whose
round-1 setup failed (no tracked case to compare). Round 1's queue order within a priority.
Scans hook: SCANS_DIR/b6-scan.json and proc-scan.json, any JSON shape: strings "<machine>/<slug>/<case>",
"<slug>/<case>", dicts with repo(+case) keys, or keys of those forms; each flagged repo goes to prio 0.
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
    flags = {}  # slug -> set(reasons)
    if not scans_dir:
        return flags, []
    seen_files = []
    for name, why in (("b6-scan.json", "scan:B6"), ("proc-scan.json", "scan:proc")):
        p = os.path.join(scans_dir, name)
        data = read_json(p)
        if data is None:
            continue
        seen_files.append(name)

        def add(s, reason=why):
            s = s.strip()
            m = re.match(r"^(?:(?:vm|cs|gha)/)?([A-Za-z0-9_.-]+__[A-Za-z0-9_.-]+)(?:/|$)", s)
            if m:
                flags.setdefault(m.group(1), set()).add(reason)
                return
            m = re.match(r"^([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)(?:\s|$)", s)
            if m and "__" not in s:
                flags.setdefault(slug(f"{m.group(1)}/{m.group(2)}"), set()).add(reason)

        def walk(x, depth=0):
            if depth > 6:
                return
            if isinstance(x, dict):
                if isinstance(x.get("repo"), str):
                    if x.get("flagged", True) not in (False, 0, "no") and x.get("hits", 1) not in (0, [], {}):
                        add(x["repo"] if "/" in x["repo"] else x["repo"])
                for k, v in x.items():
                    if isinstance(k, str) and ("__" in k or k.count("/") >= 1) and v not in (False, 0, None, [], {}):
                        add(k)
                    walk(v, depth + 1)
            elif isinstance(x, list):
                for v in x:
                    if isinstance(v, str):
                        add(v)
                    else:
                        walk(v, depth + 1)
        walk(data)
    return flags, seen_files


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
    flags, scan_files = scan_flags(a.scans)
    os.makedirs(a.out, exist_ok=True)
    vm = data["vm"]
    x86 = dict(data["cs"])
    x86.update(data["gha"])  # a repo run on both: Actions metadata (same commit unless a fallback differed)
    picks, n_clean = node26_picks(vm, x86)
    summary = {"scan_files": scan_files, "scan_flagged": {k: sorted(v) for k, v in sorted(flags.items())},
               "node26_candidates": n_clean, "node26": [p["repo"] for p in picks], "queues": {}}
    for name, src, with26 in (("vm", vm, True), ("arm", vm, False), ("x86", x86, True)):
        es = []
        for repo, r in src.items():
            ms = [m for m in MACHINES if repo in data[m]] if name == "x86" else ["vm"]
            if name == "x86":
                ms = [m for m in ms if m != "vm"]
            p, why = priority(r, flags)
            es.append(entry(r, p, why, ms))
        # scan-flagged repos that this machine's round-1 list lacks are added at prio 0 (VM and x86 only)
        if name in ("vm", "x86"):
            have = {slug(e["repo"]) for e in es}
            pool = {slug(k): v for m in MACHINES for k, v in data[m].items()}
            for s, why in flags.items():
                if s not in have and s in pool:
                    es.append(dict(entry(pool[s], 0, sorted(why) + ["added-from-scan"], [pool[s]["machine"]])))
        if with26:
            for r in picks:
                e = entry(x86[r["repo"]] if name == "x86" else r, 3, ["node26-pass"], ["vm", x86[r["repo"]]["machine"]])
                e.update(variant="node26", node=26)
                es.append(e)
        write_queue(os.path.join(a.out, f"{name}.jsonl"), es)
        summary["queues"][name] = {f"prio{p}": sum(1 for e in es if e["prio"] == p) for p in range(5)}
        summary["queues"][name]["total"] = len(es)
    with open(os.path.join(a.out, "queues.json"), "w") as f:
        json.dump(summary, f, indent=1, sort_keys=True)
    print(json.dumps(summary["queues"], indent=1), f"node26 picks {len(picks)} of {n_clean} clean", "scans:", scan_files or "none yet")


if __name__ == "__main__":
    main()
