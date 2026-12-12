"""Lane driver: claims repos from the queue, prepares them, runs the cases.

usage:
  python3 -I lane.py run  --lane L --cpus 0-1 [--shard i/N --budget-minutes M --queue-offset K]
  python3 -I lane.py prep --lane L SLUG          (prepare one repo again, keep it)
  python3 -I lane.py case --lane L --cpus 0-1 SLUG CASE_ID [--modes untracked,main,new1,new2]
Files: $EXP/queue.jsonl, $EXP/claims.jsonl (+queue.lock), $EXP/results/<slug>/...
Control files: $EXP/STOP (finish current repo, exit), $EXP/PAUSE (wait), $EXP/deadline (epoch; no new repos after)

Round 2: modes untracked, main, new1 (NEW1 binary fspy-cli-new1), new2 (NEW2 binary fspy-cli-new2), in that order.
$EXP defaults to the harness's parent dir. Queue entries may carry "variant" (results dir `<slug>~<variant>`) and
"node" (forces that Node major, e.g. 26 for the Node 26 pass).
"""
import argparse
import fcntl
import json
import os
import shutil
import signal
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analyze  # noqa: E402
import discover  # noqa: E402
from common import (  # noqa: E402
    BIN, EXP, HARNESS, MIN_FREE_GB, MODE_BIN, QUEUE, machine, RESULTS, RUN_TIMEOUT, TOOLS, base_env, disk_free_gb,
    mem_available_kb, now, parse_cli_summary, read_json, reap, rslug, slug, tail, write_json,
)
from sampler import Sampler  # noqa: E402

REPO_BUDGET = int(os.environ.get("EXP_REPO_BUDGET", str(75 * 60)))
MODES = ["untracked", "main", "new1", "new2"]
LOG_PREFIX = ""


def log(msg):
    print(f"{now()} [{LOG_PREFIX}] {msg}", flush=True)


def sh(cmd, cwd, env, logf, timeout, shell=False):
    """Run a setup command, appending output to logf. Returns rc (124 on timeout)."""
    env = dict(env, EXP_RUN_TAG=f"{LOG_PREFIX}-prep")
    with open(logf, "a") as f:
        f.write(f"\n$ {cmd if shell else ' '.join(cmd)}   (cwd={cwd}, {now()})\n")
        f.flush()
        try:
            p = subprocess.Popen(cmd, cwd=cwd, env=env, stdout=f, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                 shell=shell, executable="/bin/bash" if shell else None, start_new_session=True)
        except OSError as e:
            f.write(f"spawn error: {e}\n")
            return 127
        try:
            rc = p.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except OSError:
                pass
            p.wait()
            rc = 124
        f.write(f"[rc={rc}]\n")
    return rc


# ------------------------------------------------------------------- claiming
def load_queue():
    with open(QUEUE) as f:
        return [json.loads(line) for line in f if line.strip()]


def qkey(e):
    """Claim key: the repo name, or the results slug (`<slug>~<variant>`) for an extra pass of the same repo."""
    return rslug(e) if e.get("variant") else e["repo"]


def claim(lane, shard=None, offset=0):
    """Next queue entry for this lane. Resumes this lane's unfinished claim first."""
    queue = load_queue()
    if shard:
        i, n = shard
        mine = [e for e in queue[offset:] if (e["idx"] - offset) % n == i - 1]
        for e in mine:
            d = os.path.join(RESULTS, rslug(e))
            if not (os.path.exists(os.path.join(d, "done")) or os.path.exists(os.path.join(d, "fail"))):
                return e
        return None
    lockf = os.path.join(EXP, "queue.lock")
    claims_p = os.path.join(EXP, "claims.jsonl")
    with open(lockf, "w") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        claims = []
        if os.path.exists(claims_p):
            with open(claims_p) as f:
                claims = [json.loads(line) for line in f if line.strip()]
        taken = {}
        for c in claims:
            taken[c.get("key", c["repo"])] = c
        # resume own unfinished claim
        for c in claims:
            if c["lane"] != lane:
                continue
            key = c.get("key", c["repo"])
            d = os.path.join(RESULTS, slug(key) if "~" not in key else key)
            if not (os.path.exists(os.path.join(d, "done")) or os.path.exists(os.path.join(d, "fail"))):
                if taken[key] is c:
                    e = next((q for q in queue if qkey(q) == key), None)
                    if e:
                        return dict(e, resumed=True)
        # requeued repos (fixer overrides) first
        rq = os.path.join(EXP, "requeue.txt")
        if os.path.exists(rq):
            # each line grants the repo one more attempt
            with open(rq) as f:
                lines = [ln.strip() for ln in f if ln.strip()]
            for r in dict.fromkeys(lines):
                attempts = sum(1 for c in claims if c["repo"] == r)
                if 1 <= attempts < 1 + lines.count(r):
                    e = next((q for q in queue if q["repo"] == r), None)
                    if e:
                        d = os.path.join(RESULTS, slug(r))
                        if os.path.isdir(d):
                            os.replace(d, f"{d}.attempt{attempts}")
                        with open(claims_p, "a") as f2:
                            f2.write(json.dumps({"repo": r, "lane": lane, "at": now(), "attempt": attempts + 1}) + "\n")
                        return dict(e, attempt=attempts + 1)
        for e in queue:
            if qkey(e) in taken:
                continue
            with open(claims_p, "a") as f:
                f.write(json.dumps({"repo": e["repo"], "key": qkey(e), "lane": lane, "at": now(), "attempt": 1}) + "\n")
            return e
    return None


# ---------------------------------------------------------------------- setup
def wait_for_memory(limit_kb=2_500_000, max_wait=900):
    t0 = time.time()
    while mem_available_kb() < limit_kb and time.time() - t0 < max_wait:
        time.sleep(10)


def find_vp(repo, cwd):
    d = os.path.normpath(os.path.join(repo, cwd))
    while True:
        p = os.path.join(d, "node_modules", ".bin", "vp")
        if os.path.exists(p):
            return p
        if d == repo or len(d) <= len(repo):
            break
        d = os.path.dirname(d)
    return None


def load_override(sl):
    # round 2: overrides ship inside the harness (harness2/overrides, covered by MANIFEST), on every machine
    p = os.path.join(HARNESS, "overrides", f"{sl}.json")
    return read_json(p, {})


def prepare(entry, lane, rdir, work):
    """Clone, install, discover. Returns info dict; info['fail'] set on failure."""
    sl = slug(entry["repo"])
    info = dict(entry)
    info.update(lane=lane, started=now(), env=machine().get("env", ""), arch=machine().get("arch", ""))
    plog = os.path.join(rdir, "prep.log")
    ovr = load_override(sl)
    info["override"] = bool(ovr)
    if os.path.exists(work):
        shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work)
    genv = base_env(lane, 24, {"GIT_ASKPASS": "/bin/true"})

    def fail(stage, cls="ENV_FAIL"):
        info["fail"] = {"class": cls, "stage": stage, "tail": tail(plog, 30)}
        return info

    t0 = time.time()
    url = f"https://github.com/{entry['repo']}.git"
    if sh(["git", "init", "-q", work], EXP, genv, plog, 60) != 0:
        return fail("clone")
    sh(["git", "-C", work, "remote", "add", "origin", url], EXP, genv, plog, 60)
    commit = ovr.get("commit") or entry["commit"]
    rc = sh(["git", "-C", work, "fetch", "-q", "--depth", "1", "origin", commit], EXP, genv, plog, 900)
    info["commit_fallback"] = False
    if rc != 0:
        rc = sh(["git", "-C", work, "fetch", "-q", "--depth", "1", "origin", "HEAD"], EXP, genv, plog, 900)
        if rc != 0:
            return fail("clone")
        info["commit_fallback"] = True
    if sh(["git", "-C", work, "checkout", "-q", "FETCH_HEAD"], EXP, genv, plog, 300) != 0:
        return fail("checkout")
    info["commit_used"] = subprocess.run(["git", "-C", work, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    if os.path.exists(os.path.join(work, ".gitmodules")):
        if sh(["git", "-C", work, "submodule", "update", "--init", "--depth", "1"], work, genv, plog, 900) != 0:
            info["submodule_fail"] = True
    info["t_clone"] = round(time.time() - t0, 1)

    d = discover.discover(work)
    node = entry.get("node") or ovr.get("node") or d["node"]
    js_root = ovr.get("js_root") or d["js_root"]
    jwork = os.path.normpath(os.path.join(work, js_root))
    info.update(node=node, node_src=("queue" if entry.get("node") else "override" if ovr.get("node") else d["node_src"]),
                pm=d["pm"], js_root=js_root,
                n_candidates=d["n_candidates"], discover_notes=d["notes"])
    if ovr.get("cases"):
        d["cases"] = ovr["cases"]
        for c in d["cases"]:
            c.setdefault("kind", discover.kind_of(c.get("task", ""), c["args"]))
            c.setdefault("pre", [])
            c.setdefault("env", {})
            c.setdefault("cwd", ".")
            c.setdefault("source", "override")
    if entry.get("cases"):
        # a queue entry may name its cases (A5): run only those, in the listed order
        want = list(entry["cases"])
        byid = {c["id"]: c for c in d["cases"]}
        info["missing_cases"] = [c for c in want if c not in byid]
        d["cases"] = [byid[c] for c in want if c in byid]
    info["cases"] = d["cases"]
    env = base_env(lane, node, ovr.get("env"))
    write_json(os.path.join(rdir, "repo.json"), info)
    if not d["cases"]:
        return fail("no-cases", "ENV_SKIP")

    t0 = time.time()
    for cmd in ovr.get("pre_install", []):
        if sh(cmd, jwork, env, plog, 1200, shell=True) != 0:
            return fail("override-pre-install")
    inst = ovr.get("install") or d["pm"]["install"]
    t_lock = time.time()
    while os.path.exists(os.path.join(EXP, "STORE_PRUNE.lock")) and time.time() - t_lock < 2400:
        time.sleep(10)  # prune-store.py is freeing disk; installing now could lose store files
    rc = sh(inst, jwork, env, plog, 1500, shell=isinstance(inst, str))
    if rc != 0:
        t = tail(plog, 60)
        if any(x in t for x in ("ECONNRESET", "ETIMEDOUT", "EAI_AGAIN", "socket hang up", "503", "502", "ERR_SOCKET")):
            rc = sh(inst, jwork, env, plog, 1500, shell=isinstance(inst, str))
    if rc != 0:
        return fail("install" if rc != 124 else "install-timeout")
    for cmd in ovr.get("post_install", []):
        if sh(cmd, jwork, env, plog, 1800, shell=True) != 0:
            return fail("override-post-install")
    info["t_install"] = round(time.time() - t0, 1)

    vp = find_vp(work, js_root)
    if not vp:
        return fail("no-vp")
    vr = subprocess.run([vp, "--version"], cwd=jwork, env=env, capture_output=True, text=True, timeout=120, stdin=subprocess.DEVNULL)
    info["vp_version"] = (vr.stdout + vr.stderr).strip().splitlines()[0][:200] if (vr.stdout + vr.stderr).strip() else ""
    hr = subprocess.run([vp, "run", "--help"], cwd=jwork, env=env, capture_output=True, text=True, timeout=120, stdin=subprocess.DEVNULL)
    if "--no-cache" not in hr.stdout + hr.stderr:
        with open(plog, "a") as f:
            f.write("\n$ vp run --help\n" + hr.stdout + hr.stderr)
        return fail("no-cache-flag", "ENV_SKIP")

    pw = os.path.join(jwork, "node_modules", ".bin", "playwright")
    pre_cmds = " ".join(p["cmd"] for c in d["cases"] for p in c.get("pre", []))
    if os.path.exists(pw) and "playwright install" not in pre_cmds:
        sh([pw, "install", "chromium"], jwork, env, plog, 900)
    write_json(os.path.join(rdir, "repo.json"), info)
    return info


# ------------------------------------------------------------------- the runs
def run_mode(mode, case, case_dir, vp, work, env, cpus, tag):
    out = os.path.join(case_dir, f"{mode}.out")
    err = os.path.join(case_dir, f"{mode}.err")
    timef = os.path.join(case_dir, f"{mode}.time")
    csvp = os.path.join(case_dir, f"{mode}.csv")
    wrapper = []
    exe = MODE_BIN.get(mode.split("_")[0])  # new1_r reruns new1's binary, untracked_r none
    if exe:
        wrapper = [os.path.join(BIN, exe), "-o", csvp]
    argv = (["taskset", "-c", cpus] if cpus else []) + [
        "timeout", "-k", "10", str(RUN_TIMEOUT), "/usr/bin/time", "-o", timef, "-f", "%e %M",
    ] + wrapper + [vp] + case["args"]
    cwd = os.path.normpath(os.path.join(work, case.get("cwd", ".")))
    renv = dict(env, **case.get("env", {}), EXP_RUN_TAG=tag)
    t0 = time.monotonic()
    with open(out, "wb") as fo, open(err, "wb") as fe:
        p = subprocess.Popen(argv, cwd=cwd, env=renv, stdout=fo, stderr=fe, stdin=subprocess.DEVNULL, start_new_session=True)
        s = Sampler(p.pid, tag)
        s.start()
        disk_abort = False
        while True:
            try:
                rc = p.wait(timeout=5)
                break
            except subprocess.TimeoutExpired:
                if not disk_abort and disk_free_gb() < 2.5:
                    # a runaway build would fill the disk for every lane: stop this run
                    disk_abort = True
                    try:
                        os.killpg(p.pid, signal.SIGKILL)
                    except OSError:
                        pass
                    reap(tag)
    wall = time.monotonic() - t0
    s.stop()
    leftovers = reap(tag)
    r = {"argv_rc": rc, "wall": round(wall, 2), "leftovers": leftovers}
    if disk_abort:
        r["disk_abort"] = True
    r.update(s.result())
    try:
        with open(timef) as f:
            lines = [ln for ln in f.read().splitlines() if ln.strip()]
        e, m = lines[-1].split()
        r["maxrss_kb"] = int(m)
    except (OSError, ValueError, IndexError):
        r["maxrss_kb"] = None
    r["timed_out"] = rc in (124, 137) and wall >= RUN_TIMEOUT - 5
    if wrapper:
        etext = analyze.read_text(err, 200_000)
        acc, child = parse_cli_summary(etext)
        r["accesses"] = acc
        r["cli_summary"] = acc is not None
        r["rc"] = child if child is not None else rc
        if os.path.exists(csvp):
            try:
                rows, uniq = analyze.dedupe_csv(csvp, os.path.join(case_dir, f"{mode}.raw.gz"))
                r["rows"], r["unique"] = rows, uniq
            except Exception as ex:  # noqa: BLE001
                r["dedupe_error"] = str(ex)[:300]
            os.unlink(csvp)
    else:
        r["rc"] = rc
    return r


class DiskLow(Exception):
    pass


def run_case(case, info, rdir, work, lane, cpus, modes=None, ctx=None):
    case_dir = os.path.join(rdir, case["id"])
    os.makedirs(case_dir, exist_ok=True)
    write_json(os.path.join(case_dir, "case.json"), case)
    env = base_env(lane, info["node"], load_override(slug(info["repo"])).get("env"))
    vp = find_vp(work, case.get("cwd", "."))
    run_pre = not modes or "pre" in modes
    if modes:
        modes = [m for m in modes if m != "pre"]
    runs = read_json(os.path.join(case_dir, "runs.json"), {}) if modes else {}
    if not vp:
        runs["untracked"] = {"rc": 127, "wall": 0, "error": "no-vp"}
        write_json(os.path.join(case_dir, "runs.json"), runs)
        return analyze.classify(case_dir, ctx)
    if run_pre:
        plog = os.path.join(case_dir, "pre.log")
        for p in case.get("pre", []):
            pcwd = os.path.normpath(os.path.join(work, p.get("cwd", ".")))
            penv = dict(env, **case.get("env", {}))
            penv["PATH"] = f"{pcwd}/node_modules/.bin:{work}/node_modules/.bin:{penv['PATH']}"
            prc = sh(p["cmd"], pcwd, penv, plog, 1200, shell=True)
            if prc != 0:
                runs["pre_fail"] = {"cmd": p["cmd"], "rc": prc}
                break
    base_tag = f"{lane}-{os.getpid()}-{int(time.time())}"
    for mode in modes or MODES:
        wait_for_memory()
        if disk_free_gb() < 5:
            raise DiskLow(f"{disk_free_gb():.1f} GB free before {mode}")
        runs[mode] = run_mode(mode, case, case_dir, vp, work, env, cpus, f"{base_tag}-{mode}")
        write_json(os.path.join(case_dir, "runs.json"), runs)
        if runs[mode].get("disk_abort"):
            raise DiskLow(f"disk below 2.5 GB during {mode}")
        if mode == "untracked" and runs[mode]["rc"] != 0 and not modes:
            break
    if not modes and runs["untracked"]["rc"] == 0:
        u = runs["untracked"]

        def differs(r, ref):
            return r["rc"] != ref["rc"] or (r["timed_out"] and not ref["timed_out"])

        diff = [m for m in ("new1", "new2") if m in runs and differs(runs[m], u)]
        if diff:
            # round 2: rerun untracked, NEW2 and NEW1 once each, so a NEW2 break is attributed (NEW1 vs NEW2) at once
            for m, t in (("untracked_r", "ur"), ("new2_r", "n2r"), ("new1_r", "n1r")):
                runs[m] = run_mode(m, case, case_dir, vp, work, env, cpus, f"{base_tag}-{t}")
                write_json(os.path.join(case_dir, "runs.json"), runs)
            ur = runs["untracked_r"]
            verdict = {}
            for m in diff:
                repeats = ur["rc"] == u["rc"] and differs(runs[f"{m}_r"], ur)
                verdict[m] = "BREAK" if repeats else "FLAKY"
            # the build under test is NEW2: its verdict is the case's; NEW1's is kept for attribution
            if "new2" in verdict:
                runs["break_verdict"] = verdict["new2"]
            if "new1" in verdict:
                runs["new1_verdict"] = verdict["new1"]
            runs["break_modes"] = diff
            write_json(os.path.join(case_dir, "runs.json"), runs)
    return analyze.classify(case_dir, ctx)


def repo_ctx(work, lane):
    ctx = {"tmp": os.path.join(EXP, "tmp", lane), "repo": work, "tools": TOOLS, "home": os.path.expanduser("~")}
    real = {}
    for name, key in (("$TMP", "tmp"), ("$REPO", "repo"), ("$TOOLS", "tools"), ("$HOME", "home")):
        r = os.path.realpath(ctx[key])
        if r != ctx[key]:
            real[name] = r
    for c in os.listdir(TOOLS):
        if os.path.islink(os.path.join(TOOLS, c)):
            real[f"$TOOLS/{c}"] = os.path.realpath(os.path.join(TOOLS, c))
    ctx["real"] = real
    return ctx


def clean_dir(path):
    if os.path.isdir(path):
        shutil.rmtree(path, ignore_errors=True)


def process(entry, lane, cpus, keep=False):
    sl = rslug(entry)
    rdir = os.path.join(RESULTS, sl)
    if entry.get("resumed") and os.path.isdir(rdir):
        os.replace(rdir, rdir + f".partial-{int(time.time())}")
    os.makedirs(rdir, exist_ok=True)
    work = os.path.join(EXP, "lanes", lane, "work", sl)
    tmp = os.path.join(EXP, "tmp", lane)
    clean_dir(tmp)
    os.makedirs(tmp, exist_ok=True)
    write_json(os.path.join(rdir, "repo.json"), dict(entry, lane=lane, started=now(), free_gb_at_start=round(disk_free_gb(), 1)))
    log(f"START idx={entry['idx']} {sl} prio={entry.get('prio')} tier={entry.get('tier')} free={disk_free_gb():.1f}G")
    t0 = time.time()
    try:
        info = prepare(entry, lane, rdir, work)
    except Exception as ex:  # noqa: BLE001
        info = dict(entry, lane=lane, fail={"class": "ENV_FAIL", "stage": "harness", "tail": repr(ex)[:2000]})
    if info.get("fail"):
        write_json(os.path.join(rdir, "repo.json"), info)
        write_json(os.path.join(rdir, "fail"), dict(info["fail"], at=now()))
        log(f"FAIL {entry['repo']} {info['fail']['class']}:{info['fail']['stage']} ({time.time() - t0:.0f}s)")
        if not keep:
            clean_dir(work)
        free_disk(lane)
        return
    ctx = repo_ctx(work, lane)
    write_json(os.path.join(rdir, "ctx.json"), ctx)
    classes = {}
    disk_low = None
    for case in info["cases"]:
        if disk_low:
            classes[case["id"]] = ["SKIPPED_DISK"]
            continue
        if time.time() - t0 > REPO_BUDGET:
            log(f"BUDGET {entry['repo']} skip {case['id']}")
            classes[case["id"]] = ["SKIPPED_BUDGET"]
            continue
        try:
            res = run_case(case, info, rdir, work, lane, cpus, ctx=ctx)
            classes[case["id"]] = res["classes"]
        except DiskLow as ex:
            disk_low = str(ex)
            classes[case["id"]] = ["SKIPPED_DISK"]
            log(f"DISK {entry['repo']} {case['id']} {ex}")
            clean_dir(work)
        except Exception as ex:  # noqa: BLE001
            classes[case["id"]] = ["HARNESS_ERROR"]
            log(f"HARNESS_ERROR {entry['repo']} {case['id']} {ex!r}")
        log(f"CASE {entry['repo']} {case['id']} {' '.join(case['args'])} => {','.join(classes[case['id']])}")
    info["finished"] = now()
    write_json(os.path.join(rdir, "repo.json"), info)
    write_json(os.path.join(rdir, "done"), {"classes": classes, "at": now(), "secs": round(time.time() - t0)})
    log(f"DONE {entry['repo']} ({time.time() - t0:.0f}s) {json.dumps(classes)}")
    if not keep:
        clean_dir(work)
    clean_dir(tmp)
    free_disk(lane)


def free_disk(lane, force=False):
    clean_dir(os.path.join(EXP, "lanes", lane, "pmcache"))
    if force or disk_free_gb() < 20:
        log(f"disk {disk_free_gb():.1f} GB free: pruning the store")
        subprocess.run([sys.executable, "-I", os.path.join(HARNESS, "prune-store.py")], timeout=3600)
        log(f"disk {disk_free_gb():.1f} GB free after prune")


def main():
    global LOG_PREFIX
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run", "prep", "case", "trace"])
    ap.add_argument("--strace", default="trace=openat,openat2,getdents64,execve")
    ap.add_argument("--lane", required=True)
    ap.add_argument("--cpus", default="")
    ap.add_argument("--driver-cpus", default="")
    ap.add_argument("--shard", default="")
    ap.add_argument("--budget-minutes", type=float, default=0)
    ap.add_argument("--queue-offset", type=int, default=0)
    ap.add_argument("--modes", default="")
    ap.add_argument("--keep", action="store_true")
    ap.add_argument("rest", nargs="*")
    a = ap.parse_args()
    LOG_PREFIX = a.lane
    if a.driver_cpus:
        cpus = set()
        for part in a.driver_cpus.split(","):
            lo, _, hi = part.partition("-")
            cpus.update(range(int(lo), int(hi or lo) + 1))
        os.sched_setaffinity(0, cpus)
    os.makedirs(RESULTS, exist_ok=True)
    if a.cmd == "prep":
        sl = a.rest[0]
        entry = next(e for e in load_queue() if rslug(e) == sl)
        rdir = os.path.join(RESULTS, sl)
        os.makedirs(rdir, exist_ok=True)
        info = prepare(entry, a.lane, rdir, os.path.join(EXP, "lanes", a.lane, "work", sl))
        print(json.dumps({k: info.get(k) for k in ("fail", "node", "pm", "vp_version", "cases")}, indent=1)[:6000])
        return
    if a.cmd == "case":
        sl, cid = a.rest[0], a.rest[1]
        rdir = os.path.join(RESULTS, sl)
        info = read_json(os.path.join(rdir, "repo.json"))
        case = next(c for c in info["cases"] if c["id"] == cid)
        work = os.path.join(EXP, "lanes", a.lane, "work", sl)
        modes = a.modes.split(",") if a.modes else None
        res = run_case(case, info, rdir, work, a.lane, a.cpus, modes=modes, ctx=repo_ctx(work, a.lane))
        print(json.dumps(res, indent=1)[:6000])
        return
    if a.cmd == "trace":
        # strace the untracked run of an official case in this lane's prepared copy
        from common import OFFICIAL_RESULTS
        sl, cid, out = a.rest[0], a.rest[1], a.rest[2]
        info = read_json(os.path.join(OFFICIAL_RESULTS, sl, "repo.json"))
        case = next(c for c in info["cases"] if c["id"] == cid)
        work = os.path.join(EXP, "lanes", a.lane, "work", sl)
        env = base_env(a.lane, info["node"], load_override(sl).get("env"))
        vp = find_vp(work, case.get("cwd", "."))
        cwd = os.path.normpath(os.path.join(work, case.get("cwd", ".")))
        argv = ["strace", "-f", "-qq", "-y", "-e", a.strace, "-o", out, vp] + case["args"]
        if a.cpus:
            argv = ["taskset", "-c", a.cpus] + argv
        rc = subprocess.run(argv, cwd=cwd, env=dict(env, **case.get("env", {})), stdin=subprocess.DEVNULL,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=RUN_TIMEOUT * 2).returncode
        print(json.dumps({"rc": rc, "out": out, "repo": work, "tmp": os.path.join(EXP, "tmp", a.lane)}))
        return
    shard = None
    if a.shard:
        i, n = a.shard.split("/")
        shard = (int(i), int(n))
    t_start = float(os.environ.get("EXP_LANE_T0") or time.time())
    os.environ["EXP_LANE_T0"] = str(t_start)
    code_mtime = max(os.path.getmtime(os.path.join(HARNESS, f)) for f in os.listdir(HARNESS) if f.endswith(".py"))
    log(f"lane start cpus={a.cpus} shard={a.shard} budget={a.budget_minutes}")
    while True:
        newest = max(os.path.getmtime(os.path.join(HARNESS, f)) for f in os.listdir(HARNESS) if f.endswith(".py"))
        if newest > code_mtime:
            log("harness changed; re-exec")
            os.execv(sys.executable, [sys.executable, "-I", os.path.abspath(__file__)] + sys.argv[1:])
        if os.path.exists(os.path.join(EXP, "STOP")):
            log("STOP file present; exiting")
            break
        dl = os.path.join(EXP, "deadline")
        if os.path.exists(dl):
            try:
                if time.time() > float(open(dl).read().strip()):
                    log("deadline passed; exiting")
                    break
            except ValueError:
                pass
        if a.budget_minutes and time.time() - t_start > a.budget_minutes * 60:
            log("budget used; exiting")
            break
        while os.path.exists(os.path.join(EXP, "PAUSE")):
            time.sleep(30)
        if disk_free_gb() < MIN_FREE_GB:
            # round 2: free-space check before every repo; prune first, then wait (and say so) until there is room
            log(f"disk {disk_free_gb():.1f} GB < {MIN_FREE_GB} GB before the next repo: pruning")
            free_disk(lane, force=True)
            if disk_free_gb() < MIN_FREE_GB:
                log(f"disk still {disk_free_gb():.1f} GB after prune; waiting 120 s")
                time.sleep(120)
                continue
        wait_for_memory()
        entry = claim(a.lane, shard, a.queue_offset)
        if not entry:
            log("queue empty; exiting")
            break
        process(entry, a.lane, a.cpus, keep=a.keep)
    log("lane exit")


if __name__ == "__main__":
    main()
