"""P3 timing.

  python3 -I timing.py select CASES_CSV OUT_PLAN [N=60]
  python3 -I timing.py run --lane T --cpus 0-1 --plan PLAN --part i/n
  python3 -I timing.py report PLAN TIMING_DIR
Runs: one warm-up untracked, then R rounds (5, or 3 if untracked > 60 s) of untracked/new/main in rotating order.
fspy-cli writes to /dev/null so CSV output cost stays out of the comparison.
"""
import argparse
import csv
import json
import math
import os
import shutil
import statistics
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("EXP_RESULTS", os.path.join(os.environ.get("EXP") or os.path.expanduser("~/exp"), "timing", "results"))
import lane  # noqa: E402
from common import BIN, EXP, OFFICIAL_RESULTS, RUN_TIMEOUT, base_env, parse_cli_summary, read_json, slug, write_json  # noqa: E402

TDIR = os.path.join(EXP, "timing")
ORDERS = [["untracked", "new", "main"], ["new", "main", "untracked"], ["main", "untracked", "new"]]
# Run tags must be unique per lane process: reap() SIGKILLs every process carrying the tag, and two lanes with the
# same tag (e.g. both on r0-new) killed each other's runs in the first P3 pass.
TAG_PREFIX = f"tm{os.getpid()}"


def select(cases_csv, out, n=60):
    rows = list(csv.DictReader(open(cases_csv)))
    ok = []
    for r in rows:
        cl = r["classes"].split("|")
        if "PASS" not in cl or any(c in cl for c in ("BREAK", "FLAKY", "CRASH_SIG", "SLOW")):
            continue
        try:
            uw = float(r["u_wall"])
        except ValueError:
            continue
        if uw < 5 or r["m_rc"] != r["u_rc"]:
            continue
        ok.append(dict(r, u_wall=uw))
    buckets = {"5-15": [], "15-40": [], "40-120": [], "120+": []}
    for r in ok:
        w = r["u_wall"]
        b = "5-15" if w < 15 else "15-40" if w < 40 else "40-120" if w < 120 else "120+"
        buckets[b].append(r)
    quota = {"5-15": 20, "15-40": 20, "40-120": 14, "120+": 6}
    chosen, per_repo = [], {}
    # round-robin over package managers inside each bucket, at most 3 cases per repo
    for b, rs in buckets.items():
        by_pm = {}
        for r in sorted(rs, key=lambda r: -int(r["stars"] or 0)):
            by_pm.setdefault(r["pm"], []).append(r)
        taken = 0
        while taken < quota[b] and any(by_pm.values()):
            for pm in list(by_pm):
                if not by_pm[pm] or taken >= quota[b]:
                    continue
                r = by_pm[pm].pop(0)
                if per_repo.get(r["repo"], 0) >= 3:
                    continue
                per_repo[r["repo"]] = per_repo.get(r["repo"], 0) + 1
                chosen.append({"repo": r["repo"], "case": r["case"], "u_wall": r["u_wall"], "pm": r["pm"], "bucket": b})
                taken += 1
    # top up from any bucket if short
    rest = [r for r in sorted(ok, key=lambda r: r["u_wall"]) if not any(c["repo"] == r["repo"] and c["case"] == r["case"] for c in chosen)]
    for r in rest:
        if len(chosen) >= n:
            break
        if per_repo.get(r["repo"], 0) >= 3:
            continue
        per_repo[r["repo"]] = per_repo.get(r["repo"], 0) + 1
        chosen.append({"repo": r["repo"], "case": r["case"], "u_wall": r["u_wall"], "pm": r["pm"], "bucket": "topup"})
    chosen = chosen[:n]
    write_json(out, {"cases": chosen, "available": len(ok)})
    print(f"selected {len(chosen)} of {len(ok)} eligible; repos {len(per_repo)}")


def run_one(mode, case, work, env, cpus, case_dir, tag):
    wrapper = []
    if mode == "new":
        wrapper = [os.path.join(BIN, "fspy-cli-new"), "-o", "/dev/null"]
    elif mode == "main":
        wrapper = [os.path.join(BIN, "fspy-cli-main"), "-o", "/dev/null"]
    vp = lane.find_vp(work, case.get("cwd", "."))
    cwd = os.path.normpath(os.path.join(work, case.get("cwd", ".")))
    argv = ["taskset", "-c", cpus, "timeout", "-k", "10", str(RUN_TIMEOUT)] + wrapper + [vp] + case["args"]
    t0 = time.monotonic()
    with open(os.path.join(case_dir, f"{tag}.out"), "wb") as fo, open(os.path.join(case_dir, f"{tag}.err"), "wb") as fe:
        rc = subprocess.run(argv, cwd=cwd, env=dict(env, **case.get("env", {}), EXP_RUN_TAG=f"{TAG_PREFIX}-{tag}"),
                            stdout=fo, stderr=fe, stdin=subprocess.DEVNULL, start_new_session=True).returncode
    wall = time.monotonic() - t0
    from common import reap
    reap(f"{TAG_PREFIX}-{tag}")
    return {"mode": mode, "rc": rc, "wall": round(wall, 3), "child_rc": child_rc(mode, rc, os.path.join(case_dir, f"{tag}.err"))}


def child_rc(mode, rc, err_path):
    """The task's own exit status: fspy-cli exits 0 and reports the child's status on its last stderr line."""
    if mode == "untracked" or rc != 0:
        return rc
    try:
        with open(err_path, "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 4096))
            tail = f.read().decode("utf-8", "replace")
    except OSError:
        return None
    return parse_cli_summary(tail)[1]


def run(a):
    plan = read_json(a.plan)
    i, n = (int(x) for x in a.part.split("/"))
    by_repo = {}
    for c in plan["cases"]:
        by_repo.setdefault(c["repo"], []).append(c)
    repos = sorted(by_repo)
    mine = [r for k, r in enumerate(repos) if k % n == i - 1]
    lane.LOG_PREFIX = a.lane
    for repo in mine:
        sl = slug(repo)
        out_dir = os.path.join(TDIR, "runs", sl)
        if os.path.exists(os.path.join(out_dir, "done")):
            continue
        os.makedirs(out_dir, exist_ok=True)
        entry = next(e for e in lane.load_queue() if e["repo"] == repo)
        rdir = os.path.join(lane.RESULTS, sl)
        os.makedirs(rdir, exist_ok=True)
        work = os.path.join(EXP, "lanes", a.lane, "work", sl)
        lane.log(f"TIMING prep {repo}")
        info = lane.prepare(entry, a.lane, rdir, work)
        if info.get("fail"):
            write_json(os.path.join(out_dir, "done"), {"fail": info["fail"]["stage"]})
            lane.log(f"TIMING prep failed {repo} {info['fail']['stage']}")
            continue
        official = read_json(os.path.join(OFFICIAL_RESULTS, sl, "repo.json"))
        env = base_env(a.lane, info["node"], lane.load_override(sl).get("env"))
        for pc in by_repo[repo]:
            case = next((c for c in official["cases"] if c["id"] == pc["case"]), None)
            if not case:
                continue
            cdir = os.path.join(out_dir, case["id"])
            if os.path.exists(os.path.join(cdir, "timing.json")):
                continue
            os.makedirs(cdir, exist_ok=True)
            penv = dict(env, **case.get("env", {}))
            for p in case.get("pre", []):
                pcwd = os.path.normpath(os.path.join(work, p.get("cwd", ".")))
                penv["PATH"] = f"{pcwd}/node_modules/.bin:{work}/node_modules/.bin:{env['PATH']}"
                lane.sh(p["cmd"], pcwd, penv, os.path.join(cdir, "pre.log"), 1200, shell=True)
            runs = [run_one("untracked", case, work, env, a.cpus, cdir, "warmup")]
            rounds = 3 if runs[0]["wall"] > 60 else 5
            for r in range(rounds):
                for mode in ORDERS[r % 3]:
                    x = run_one(mode, case, work, env, a.cpus, cdir, f"r{r}-{mode}")
                    x["round"] = r
                    runs.append(x)
            write_json(os.path.join(cdir, "timing.json"), {"repo": repo, "case": case["id"], "runs": runs, "pm": pc["pm"]})
            lane.log(f"TIMING {repo} {case['id']} " + " ".join(f"{x['mode'][0]}{x['wall']:.1f}" for x in runs))
        write_json(os.path.join(out_dir, "done"), {"at": time.time()})
        shutil.rmtree(work, ignore_errors=True)
    lane.log("TIMING lane done")


def geomean(xs):
    return math.exp(sum(math.log(x) for x in xs) / len(xs)) if xs else float("nan")


def report(plan_path, tdir):
    rows = []
    skipped = []
    for sl in sorted(os.listdir(os.path.join(tdir, "runs"))):
        d = os.path.join(tdir, "runs", sl)
        if not os.path.isdir(d):
            continue
        for cid in sorted(os.listdir(d)):
            if not os.path.isdir(os.path.join(d, cid)):  # per-repo `done` marker
                continue
            t = read_json(os.path.join(d, cid, "timing.json"))
            if not t:
                continue
            # A round is usable when no run was killed and the task's exit status is the same in all three modes.
            rounds = {}
            for x in t["runs"]:
                if "round" in x:
                    crc = x["child_rc"] if "child_rc" in x else child_rc(x["mode"], x["rc"], os.path.join(d, cid, f"r{x['round']}-{x['mode']}.err"))
                    rounds.setdefault(x["round"], {})[x["mode"]] = (x["wall"], x["rc"], crc)
            good = [r for r in rounds.values() if len(r) == 3 and all(v[1] != -9 for v in r.values()) and len({v[2] for v in r.values()}) == 1]
            if len(good) < 3:
                skipped.append({"repo": t["repo"], "case": cid, "rounds": len(rounds), "usable": len(good)})
                continue
            mu, mn, mm = (statistics.median(r[m][0] for r in good) for m in ("untracked", "new", "main"))
            rows.append({"repo": t["repo"], "case": cid, "pm": t.get("pm"), "rounds": len(good), "u": mu, "n": mn, "m": mm,
                         "n_u": mn / mu, "m_u": mm / mu, "n_m": mn / mm, "task_rc": good[0]["untracked"][2]})
    def p90(xs):
        xs = sorted(xs)
        return xs[min(len(xs) - 1, int(math.ceil(0.9 * len(xs))) - 1)] if xs else float("nan")
    summ = {k: {"geomean": geomean([r[k] for r in rows]), "p90": p90([r[k] for r in rows]), "max": max((r[k] for r in rows), default=None)}
            for k in ("n_u", "m_u", "n_m")}
    ok = [r for r in rows if r["task_rc"] == 0]
    summ_ok = {k: {"geomean": geomean([r[k] for r in ok]), "max": max((r[k] for r in ok), default=None)} for k in ("n_u", "m_u", "n_m")}
    write_json(os.path.join(tdir, "report.json"), {"rows": rows, "summary": summ, "n": len(rows), "summary_task_ok": summ_ok,
                                                   "n_task_ok": len(ok), "skipped": skipped})
    print(json.dumps({"n": len(rows), "summary": summ, "n_task_ok": len(ok), "summary_task_ok": summ_ok}, indent=1))
    for r in sorted(rows, key=lambda r: -r["n_m"])[:10]:
        print(f"{r['n_m']:.3f} n/m  {r['n_u']:.3f} n/u  {r['m_u']:.3f} m/u  u={r['u']:.1f}s  {r['repo']} {r['case']} rounds={r['rounds']} task_rc={r['task_rc']}")
    for x in skipped:
        print(f"skipped (fewer than 3 usable rounds): {x['repo']} {x['case']} usable={x['usable']}/{x['rounds']}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd")
    ap.add_argument("rest", nargs="*")
    ap.add_argument("--lane", default="t")
    ap.add_argument("--cpus", default="0-1")
    ap.add_argument("--plan", default=os.path.join(TDIR, "plan.json"))
    ap.add_argument("--part", default="1/1")
    a = ap.parse_args()
    if a.cmd == "select":
        select(a.rest[0], a.rest[1], int(a.rest[2]) if len(a.rest) > 2 else 60)
    elif a.cmd == "run":
        run(a)
    elif a.cmd == "report":
        report(a.rest[0], a.rest[1])


if __name__ == "__main__":
    main()
