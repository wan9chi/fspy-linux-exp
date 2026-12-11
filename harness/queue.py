#!/usr/bin/env python3
"""Build queue.jsonl from vite-task-usages data/sampled_repos.json.

usage: python3 -I queue.py sampled_repos.json > queue.jsonl
"""
import json
import sys


def category(signals):
    s = set(signals or [])
    if any(x.startswith("cache_") and x != "cache_opt_out" for x in s):
        return "caching"
    if "depends_on" in s or "advanced_cli" in s:
        return "orchestration"
    task = {"simple_cli", "run_config", "run_tasks", "cache_opt_out"}
    if s & task:
        return "simple"
    return None


def interleave(items, ratio=5):
    mono = [x for x in items if x["monorepo"]]
    single = [x for x in items if not x["monorepo"]]
    out = []
    while mono or single:
        for _ in range(ratio):
            if mono:
                out.append(mono.pop(0))
        if single:
            out.append(single.pop(0))
    return out


def main():
    data = json.load(open(sys.argv[1]))
    repos = data["repos"] if isinstance(data, dict) else data
    best = {}
    for r in repos:
        h = r.get("script_hash") or r["repo"]
        cur = best.get(h)
        if cur is None or (r.get("stars", 0), r["repo"]) > (cur.get("stars", 0), cur["repo"]):
            # keep most stars; ties broken by name (deterministic)
            if cur is None or r.get("stars", 0) > cur.get("stars", 0) or (
                r.get("stars", 0) == cur.get("stars", 0) and r["repo"] < cur["repo"]
            ):
                best[h] = r
    pool = []
    for r in best.values():
        if "t3_clone" in (r.get("signals") or []):
            continue
        c = category(r.get("signals"))
        if c is None:
            continue
        pool.append(
            {
                "repo": r["repo"],
                "commit": r["commit"],
                "category": c,
                "stars": r.get("stars", 0),
                "monorepo": bool(r.get("monorepo")),
            }
        )
    key = lambda x: (-x["stars"], x["repo"])
    def sel(cat, starred):
        xs = [x for x in pool if x["category"] == cat and ((x["stars"] >= 1) == starred)]
        return sorted(xs, key=key)
    queue = []
    for tier, xs in (
        (1, interleave(sel("caching", True))),
        (2, interleave(sel("orchestration", True))),
        (3, interleave(sel("caching", False))),
        (4, interleave(sel("simple", True))),
    ):
        for x in xs:
            x["tier"] = tier
            queue.append(x)
    for i, x in enumerate(queue):
        x["idx"] = i
        print(json.dumps(x))
    cats = {}
    for x in pool:
        k = x["category"]
        cats.setdefault(k, [0, 0, 0, 0])
        cats[k][0] += 1
        cats[k][1] += x["stars"] >= 1
        cats[k][2] += x["stars"] >= 5
        cats[k][3] += x["stars"] >= 100
    print(json.dumps(cats), file=sys.stderr)


main()
