"""Real cases through harness2 inside a container (envs-ctr). Runs INSIDE the container with python3 -I.

usage: python3 -I cases.py PLAN.json QUEUE_SRC.jsonl --modes untracked,new1,new2 --node 24 [--only repo,...] [--lane c1]
Per repo: lane.py prep (queue entry restricted to priors + target), priors once untracked (setup, not judged),
target in every mode, BREAK rerun (untracked_r, new2_r, new1_r) if new1/new2 exit differently, then cleanup.
EXP must be set (container-local experiment dir with bin/, machine.json). Appends one JSON line per repo to
$EXP/cases.jsonl.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time

H = "/h/harness"


def sh(argv, log):
    with open(log, "a") as f:
        f.write("\n$ %s  (%s)\n" % (" ".join(argv), time.strftime("%H:%M:%SZ", time.gmtime())))
        f.flush()
        p = subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
        out = p.stdout.decode("utf-8", "replace")
        f.write(out)
        f.write("[rc=%d]\n" % p.returncode)
    return p.returncode, out


def rm(p):
    if os.path.isdir(p) and not os.path.islink(p):
        shutil.rmtree(p, ignore_errors=True)


def strace_xcheck(exp, lane, sl, cid, rdir, log):
    """Untracked strace run of the case in the prepared checkout, then xcheck.py against new2.raw.gz."""
    sys.path.insert(0, H)
    import common  # noqa: E402
    import lane as lanemod  # noqa: E402
    info = json.load(open(os.path.join(rdir, "repo.json")))
    case = next(c for c in info["cases"] if c["id"] == cid)
    work = os.path.join(exp, "lanes", lane, "work", sl)
    env = common.base_env(lane, info["node"], lanemod.load_override(sl).get("env"))
    env.update(case.get("env", {}))
    vp = lanemod.find_vp(work, case.get("cwd", "."))
    cwd = os.path.normpath(os.path.join(work, case.get("cwd", ".")))
    out = os.path.join(rdir, cid, "strace.txt")
    argv = ["strace", "-f", "-qq", "-y", "-s", "4096", "-e", "trace=%file,%process,chdir,fchdir", "-o", out, vp] + case["args"]
    with open(log, "a") as f:
        f.write("\n$ %s\n" % " ".join(argv))
    t0 = time.time()
    p = subprocess.run(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3600)
    x = subprocess.run([sys.executable, "-I", "/scripts/xcheck.py", out, cwd, os.path.join(rdir, cid), work, os.path.join(exp, "tmp", lane)],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    try:
        res = json.loads(x.stdout.decode())
    except ValueError:
        res = {"error": x.stdout.decode()[-800:]}
    res["strace_rc"] = p.returncode
    res["strace_secs"] = round(time.time() - t0)
    with open(os.path.join(rdir, cid, "xcheck.json"), "w") as f:
        json.dump(res, f, indent=1)
    subprocess.run(["gzip", "-f", out])
    return {k: res.get(k) for k in ("strace_rc", "strace_paths", "new2_paths", "missing_from_new2", "missing_from_new2_but_in_new1", "covered_pct", "error")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("plan")
    ap.add_argument("queue_src")
    ap.add_argument("--modes", required=True)
    ap.add_argument("--node", type=int, required=True)
    ap.add_argument("--only", default="")
    ap.add_argument("--lane", default="c1")
    a = ap.parse_args()
    exp = os.environ["EXP"]
    plan = json.load(open(a.plan))
    src = {}
    for line in open(a.queue_src):
        e = json.loads(line)
        if not e.get("variant"):
            src[e["repo"]] = e
    only = set(x for x in a.only.split(",") if x)
    todo = [p for p in plan if p["node"] == a.node and (not only or p["repo"] in only)]
    queue = []
    for p in todo:
        e = dict(src[p["repo"]])
        e["cases"] = p["priors"] + [p["target"]]
        queue.append(e)
    with open(os.path.join(exp, "queue.jsonl"), "w") as f:
        for e in queue:
            f.write(json.dumps(e) + "\n")
    modes = a.modes.split(",")
    lane = a.lane
    os.makedirs(os.path.join(exp, "logs"), exist_ok=True)
    for p in todo:
        sl = p["repo"].replace("/", "__")
        log = os.path.join(exp, "logs", sl + ".log")
        for _ in range(120):  # shared disk: start a repo only with >= MIN_FREE_GB free (wait up to 20 min)
            st = os.statvfs(exp)
            if st.f_bavail * st.f_frsize / 1e9 >= float(os.environ.get("MIN_FREE_GB", "9")):
                break
            time.sleep(10)
        rec = {"repo": p["repo"], "target": p["target"], "node": a.node, "started": time.strftime("%FT%TZ", time.gmtime())}
        t0 = time.time()
        rdir = os.path.join(exp, "results", sl)
        rm(rdir)
        rc, out = sh([sys.executable, "-I", H + "/lane.py", "--lane", lane, "prep", sl], log)
        try:
            info = json.loads(out[out.index("{"):])
        except ValueError:
            try:
                info = json.load(open(os.path.join(rdir, "repo.json")))
            except (OSError, ValueError):
                info = {"fail": {"class": "HARNESS", "stage": "prep-output"}}
        if info.get("fail"):
            rec["prep_fail"] = info["fail"] if isinstance(info["fail"], dict) else str(info["fail"])
            rec["prep_fail"].pop("tail", None) if isinstance(rec["prep_fail"], dict) else None
        else:
            rec["vp_version"] = info.get("vp_version")
            ids = [c["id"] for c in info.get("cases") or []]
            rec["priors"] = {}
            for c in p["priors"]:
                if c not in ids:
                    rec["priors"][c] = "missing"
                    continue
                sh([sys.executable, "-I", H + "/lane.py", "--lane", lane, "--modes", "pre,untracked", "case", sl, c], log)
                runs = json.load(open(os.path.join(rdir, c, "runs.json")))
                rec["priors"][c] = runs.get("untracked", {}).get("rc")
            if p["target"] in ids:
                c = p["target"]
                sh([sys.executable, "-I", H + "/lane.py", "--lane", lane, "--modes", "pre," + ",".join(modes), "case", sl, c], log)
                runs = json.load(open(os.path.join(rdir, c, "runs.json")))
                u = runs.get("untracked", {})
                diff = [m for m in modes if m in ("new1", "new2", "main") and m in runs and
                        (runs[m].get("rc") != u.get("rc") or (runs[m].get("timed_out") and not u.get("timed_out")))]
                if u.get("rc") == 0 and diff:
                    rr = ["untracked_r", "new2_r", "new1_r"] + (["main_r"] if "main" in diff else [])
                    rc2, out2 = sh([sys.executable, "-I", H + "/lane.py", "--lane", lane, "--modes", ",".join(rr), "case", sl, c], log)
                    runs = json.load(open(os.path.join(rdir, c, "runs.json")))
                    rec["break_modes"] = diff
                if p["repo"] in [x for x in os.environ.get("STRACE_REPOS", "").split(",") if x]:
                    rec["xcheck"] = strace_xcheck(exp, lane, sl, c, rdir, log)
                res = json.load(open(os.path.join(rdir, c, "result.json"))) if os.path.exists(os.path.join(rdir, c, "result.json")) else {}
                rec["classes"] = res.get("classes")
                rec["n1_classes"] = (res.get("new1") or {}).get("classes")
                rec["rc"] = {m: runs[m].get("rc") for m in runs if isinstance(runs[m], dict) and "rc" in runs[m]}
                rec["wall"] = {m: runs[m].get("wall") for m in runs if isinstance(runs[m], dict) and "wall" in runs[m]}
                rec["unique"] = {m: runs[m].get("unique") for m in runs if isinstance(runs[m], dict) and "unique" in runs[m]}
                rec["timed_out"] = [m for m in runs if isinstance(runs[m], dict) and runs[m].get("timed_out")]
            else:
                rec["target_missing"] = True
        rec["secs"] = round(time.time() - t0)
        with open(os.path.join(exp, "cases.jsonl"), "a") as f:
            f.write(json.dumps(rec) + "\n")
        print(json.dumps(rec)[:600], flush=True)
        # cleanup: clone, per-lane caches, stores (keep results)
        for d in (os.path.join(exp, "lanes", lane, "work", sl), os.path.join(exp, "lanes", lane, "pmcache"),
                  os.path.join(exp, "tmp", lane)):
            rm(d)
        tools = json.load(open(os.path.join(exp, "machine.json"))).get("tools")
        for d in ("pnpm-store", "npm-cache", "bun-cache"):
            rm(os.path.join(tools, d))
        # repo scripts leave toolchains and stores in $HOME (BlockNote's wasm build installed rustup; pnpm's own store)
        for d in (".rustup", ".cargo", ".local", ".cache", ".npm", ".yarn"):
            rm(os.path.join(os.environ.get("HOME", "/root"), d))
        st = os.statvfs(exp)
        print("free %.1f GB after %s" % (st.f_bavail * st.f_frsize / 1e9, sl), flush=True)
    print("CASES-DONE", flush=True)


if __name__ == "__main__":
    main()
