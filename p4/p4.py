"""P4 round 2: cache end to end with the preview vite-plus build (ROUND-2.md section 8).

  python3 -I p4.py select --cases CASES_CSV --results-root DIR --r1-plan PLAN [--r1-results JSONL] OUT_PLAN
  python3 -I p4.py run --plan PLAN --version 0.0.0-commit.SHA --target linux-x64-gnu --out OUTDIR
                       [--shard i/N] [--budget-minutes M] [--lane L] [--only REPO,...]
  python3 -I p4.py reanalyze RESULTS_JSONL

Adapted from round 1's harness/p4.py. Per repo: fresh shallow clone at the pinned commit, preview install (no install
with the repo's own lockfile first), then with `vp run --cache`:
  run1 `-v` (cold, expect misses), run2 `-vv` (expect every task to hit; lists inputs),
  edit one source file a run-2 task read (append a comment), run3 `-v` (every reader must miss: no false hit),
  new file in a directory no task read or listed, run4 `-vv` (expect no misses).
A repo is valid when run 1 has at least one cacheable task that succeeded. Each repo has a time budget (P4_REPO_BUDGET
seconds, default 1500). Imports the vendored round-2 harness modules in ./vendor (copied from harness2/).
"""
import argparse
import csv
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "vendor"))
import discover  # noqa: E402
import lane  # noqa: E402
from common import EXP, MIN_FREE_GB, TOOLS, base_env, disk_free_gb, now, read_json, slug, write_json  # noqa: E402

try:
    import yaml  # type: ignore
except ImportError:
    yaml = None

BRIDGE = "https://registry-bridge.viteplus.dev"
REPO_BUDGET = int(os.environ.get("P4_REPO_BUDGET", "1500"))
SRC_EXT = {".ts": "//", ".tsx": "//", ".js": "//", ".jsx": "//", ".mjs": "//", ".cjs": "//", ".mts": "//", ".cts": "//",
           ".css": "/*", ".scss": "/*", ".less": "/*", ".vue": "<!--", ".svelte": "<!--", ".html": "<!--", ".md": "<!--",
           ".mdx": "{/*", ".astro": "<!--"}
# `  [2] pkg#task: ~/sub$ cmd ✓` (the cwd is shown when it isn't the package root)
TASK_RE = re.compile(r"^\s*\[(\d+)\]\s+(\S+?):\s+(?:\S*\$|\$)\s(.*?)(?:\s+([✓✗])(?:\s+\(.*\))?)?\s*$")
STATUS_RE = re.compile(r"^\s*→\s+(.*)$")
BUILD_DIRS = {"dist", "build", "out", ".output", "coverage", ".next", ".nuxt", ".svelte-kit", "storybook-static"}
INCOMPLETE_MARKERS = ("couldn't record everything", "task communication failed", "tracking incomplete",
                      "seccomp", "Text file busy")


class Budget(Exception):
    pass


# ------------------------------------------------------------------ selection
def select(a):
    rows = list(csv.DictReader(open(a.cases)))
    by_repo = {}
    for r in rows:
        if r["category"] != "caching":
            continue
        cl = r["classes"].split("|")
        if "PASS" not in cl or any(c in cl for c in ("BREAK", "FLAKY", "CRASH_SIG")):
            continue
        try:
            uw = float(r["u_wall"])
        except ValueError:
            continue
        if uw > 300:
            continue
        by_repo.setdefault(r["repo"], []).append((uw, r))
    r1 = read_json(a.r1_plan, {}).get("cases", [])
    r1_case = {c["repo"]: c["case"] for c in r1}
    rank = {"build": 0, "test": 1, "lint": 2, "typecheck": 3, "docs": 4}
    out = []
    missing = []
    for repo in sorted(set(by_repo) | set(r1_case)):
        cs = by_repo.get(repo, [])
        env = cs[0][1]["env"] if cs else None
        rj = None
        for e in ([env] if env else []) + ["vm", "gha", "cs"]:
            p = os.path.join(a.results_root, e, slug(repo), "repo.json")
            if os.path.exists(p):
                rj = read_json(p)
                break
        if not rj:
            missing.append(repo)
            continue
        cases = {c["id"]: c for c in rj.get("cases", [])}
        if repo in r1_case:
            cid = r1_case[repo]
            uw = next((u for u, r in cs if r["case"] == cid), None)
        else:
            ok = [(u, r) for u, r in cs if u >= 1.5]
            if ok:
                ok.sort(key=lambda x: (rank.get(x[1]["kind"], 5), x[0]))
                uw, row = ok[0]
            else:
                uw, row = max(cs, key=lambda x: x[0])
            cid = row["case"]
        if cid not in cases:
            missing.append(repo)
            continue
        cost = (rj.get("t_clone") or 10) + (rj.get("t_install") or 60) + 3 * (uw if uw is not None else 60)
        out.append({"repo": repo, "commit": rj.get("commit_used") or rj["commit"], "category": "caching",
                    "stars": rj.get("stars"), "case": cases[cid], "r1_p4": repo in r1_case, "cost": round(cost, 1),
                    "r1_env": env or rj.get("env"), "pm": (rj.get("pm") or {}).get("name"), "u_wall": uw})
    out.sort(key=lambda c: (not c["r1_p4"], c["cost"]))
    for i, c in enumerate(out):
        c["idx"] = i
    write_json(a.rest[0], {"cases": out, "missing": missing, "made": now()})
    print(f"{len(out)} candidates ({sum(c['r1_p4'] for c in out)} from round-1 P4), missing {len(missing)}: {missing[:10]}")


# ------------------------------------------------------------------ parsing
def parse_summary(text):
    """[task dict] from a -v / -vv full summary."""
    tasks, cur = [], None
    in_inputs = False
    for line in text.splitlines():
        m = TASK_RE.match(line)
        if m:
            # one task can run several commands; each is its own cache entry
            cur = {"task": f"[{m.group(1)}] {m.group(2)}: {m.group(3)}", "status": "", "inputs": [], "outputs": [],
                   "failed": m.group(4) == "✗"}
            tasks.append(cur)
            in_inputs = False
            continue
        if cur is None:
            continue
        m = STATUS_RE.match(line)
        if m and not cur["status"]:
            cur["status"] = m.group(1).strip()
            continue
        s = line.strip()
        if s.startswith("Unchanged:") or s.startswith("Changed:"):
            in_inputs = "in"
            s = s.split(":", 1)[1].strip()
        elif s.startswith("Outputs:"):
            in_inputs = "out"
            s = s.split(":", 1)[1].strip()
        elif s.startswith("━") or s.startswith("[") or not s:
            in_inputs = False
        if in_inputs and s:
            mm = re.match(r"'(.*)'(?:\s+\((.*)\))?$", s)
            if mm:
                (cur["inputs"] if in_inputs == "in" else cur["outputs"]).append({"path": mm.group(1), "note": mm.group(2) or ""})
            elif s.startswith("workspace root"):
                cur["inputs"].append({"path": ".", "note": "listing"})
    return tasks


def status_kind(s):
    if s.startswith("Cache hit") or s.startswith("Remote cache hit"):
        return "hit"
    if s.startswith("Cache miss"):
        return "miss"
    if "couldn't record everything" in s:
        return "incomplete"
    if s.startswith("Not cached: task communication failed"):
        return "ipcfail"
    if s.startswith("Not cached") or s.startswith("Cache disabled"):
        return "notcached"
    return "other"


def kind(t):
    # vp never caches a failed run, so a failed task can't be expected to hit
    return "failed" if t.get("failed") else status_kind(t["status"])


def task_key(tid):
    # "[3] pkg#task: cmd" -> "pkg#task: cmd"; summaries list tasks in completion order, and one
    # invocation can run the same task more than once
    return re.sub(r"^\[\d+\]\s*", "", tid)


def run3_verdict(readers, run2_tasks, run3_tasks):
    """False hit: a task that read the edited file and has no miss in run 3. Suspect: a hit in run 3
    that replays the same saved time as run 2 (the old entry) although another occurrence missed."""
    keys = {task_key(r) for r in readers}
    old_saved = {(task_key(t[0]), t[2]) for t in run2_tasks if t[1] == "hit"}
    false_hits, suspects = [], []
    for k in sorted(keys):
        occ = [t for t in run3_tasks if task_key(t[0]) == k]
        if occ and not any(t[1] == "miss" for t in occ) and any(t[1] == "hit" for t in occ):
            false_hits.append(k)
        elif any(t[1] == "hit" and (k, t[2]) in old_saved for t in occ):
            suspects.append(k)
    return false_hits, suspects


def marker_lines(text):
    out = []
    for line in text.splitlines():
        low = line.lower()
        if any(m.lower() in low for m in INCOMPLETE_MARKERS):
            out.append(line.strip()[:400])
    return out[:20]


# ------------------------------------------------------------------ setup
def on_bridge(name, version):
    # curl, not urllib: Python's strict X.509 checks reject some CA bundles
    for _ in range(3):
        r = subprocess.run(["curl", "-s", "-o", "/dev/null", "-w", "%{http_code}", "--max-time", "30", f"{BRIDGE}/{name}/{version}"],
                           capture_output=True, text=True)
        code = r.stdout.strip()
        if code in ("200", "404"):
            return code == "200"
        time.sleep(5)
    return False


def installed_version(work, cwd):
    d = os.path.normpath(os.path.join(work, cwd))
    while True:
        p = os.path.join(d, "node_modules", "vite-plus", "package.json")
        if os.path.exists(p):
            return json.load(open(p)).get("version")
        if d == work or len(d) <= len(work):
            return None
        d = os.path.dirname(d)


def edit_pin(path, ext):
    c = SRC_EXT[ext]
    end = {"//": "", "/*": " */", "<!--": " -->", "{/*": " */}"}[c]
    with open(path, "a") as f:
        f.write(f"\n{c} p4-probe{end}\n")


class Ctx:
    def __init__(self, deadline):
        self.deadline = deadline

    def left(self, cap):
        rem = int(self.deadline - time.time())
        if rem < 30:
            raise Budget()
        return min(cap, rem)


def preview_install(ctx, jwork, pm, version, env, logf):
    names = {"vite-plus"}
    texts = ""
    for f in ("pnpm-lock.yaml", "package-lock.json", "yarn.lock", "bun.lock"):
        p = os.path.join(jwork, f)
        if os.path.exists(p):
            texts += open(p, errors="replace").read()
    for m in re.finditer(r"@voidzero-dev/(vite-plus-[a-z]+)(?![a-z-])", texts):
        if m.group(1) in ("vite-plus-core", "vite-plus-test"):
            names.add(f"@voidzero-dev/{m.group(1)}")
    names = {n for n in names if on_bridge(n, version)}
    ov = {n: version for n in names}
    alias = {}
    pkg_texts = texts
    for root, dirs, files in os.walk(jwork):
        dirs[:] = [d for d in dirs if d not in ("node_modules", ".git")]
        if root.count(os.sep) - jwork.count(os.sep) > 3:
            dirs[:] = []
        for f in files:
            if f in ("package.json", "pnpm-workspace.yaml"):
                pkg_texts += open(os.path.join(root, f), errors="replace").read()
    for dep, core in (("vite", "vite-plus-core"), ("vitest", "vite-plus-test")):
        if f"@voidzero-dev/{core}" in names and re.search(rf"['\"]?{dep}['\"]?\s*:\s*['\"]?npm:@voidzero-dev/{core}@", pkg_texts):
            alias[dep] = f"npm:@voidzero-dev/{core}@{version}"
    ov.update(alias)
    # direct dependency specs: npm rejects overrides that conflict with them, and they pin the version for every pm
    for root, dirs, files in os.walk(jwork):
        dirs[:] = [d for d in dirs if d not in ("node_modules", ".git")]
        if root.count(os.sep) - jwork.count(os.sep) >= 3:
            dirs[:] = []
        if "package.json" not in files:
            continue
        pj = os.path.join(root, "package.json")
        try:
            dj = json.load(open(pj))
        except ValueError:
            continue
        changed = False
        for sec in ("dependencies", "devDependencies", "optionalDependencies"):
            deps = dj.get(sec) or {}
            for k in list(deps):
                if k not in ov:
                    continue
                spec = str(deps[k])
                if spec.startswith(("catalog:", "workspace:")):
                    continue
                if k in ("vite", "vitest") and not spec.startswith("npm:@voidzero-dev/"):
                    continue
                deps[k] = ov[k]
                changed = True
        if changed:
            json.dump(dj, open(pj, "w"), indent=2)
    with open(os.path.join(jwork, ".npmrc"), "a") as f:
        f.write(f"\nregistry={BRIDGE}/\n@voidzero-dev:registry={BRIDGE}/\n")
    pkgp = os.path.join(jwork, "package.json")
    pkg = json.load(open(pkgp))
    if pm == "pnpm":
        wsp = os.path.join(jwork, "pnpm-workspace.yaml")
        ws = (yaml.safe_load(open(wsp)) if os.path.exists(wsp) else None) or {}
        if not os.path.exists(wsp):
            ws["packages"] = ["."]
        ws.setdefault("overrides", {}).update(ov)
        cats = [ws.get("catalog") or {}] + list((ws.get("catalogs") or {}).values())
        for cat in cats:
            for k in list(cat):
                if k in ov:
                    cat[k] = ov[k]
        excl = ["vite-plus", "@voidzero-dev/*"]
        if ws.get("trustPolicy"):
            ws["trustPolicyExclude"] = sorted(set(ws.get("trustPolicyExclude") or []) | set(excl))
        if ws.get("minimumReleaseAge"):
            # the preview pulls in release candidates days old (tsrs): switch the gate off, as for npm and Yarn
            ws["minimumReleaseAge"] = 0
        # pnpm still honours package.json "pnpm.overrides" on older majors
        if isinstance(pkg.get("pnpm"), dict) and "overrides" in pkg["pnpm"]:
            pkg["pnpm"]["overrides"].update(ov)
        yaml.safe_dump(ws, open(wsp, "w"), sort_keys=False)
        cmd = ["pnpm", "install", "--no-frozen-lockfile", f"--registry={BRIDGE}/", "--config.strict-peer-dependencies=false"]
    elif pm == "npm":
        direct = {**(pkg.get("dependencies") or {}), **(pkg.get("devDependencies") or {}), **(pkg.get("optionalDependencies") or {})}
        pkg.setdefault("overrides", {}).update({k: v for k, v in ov.items() if k not in direct or direct[k] == v})
        cmd = ["npm", "install", "--no-audit", "--no-fund", f"--registry={BRIDGE}/", "--min-release-age=0"]
    elif pm.startswith("yarn"):
        pkg.setdefault("resolutions", {}).update(ov)
        cmd = ["yarn", "install"]
    else:
        pkg.setdefault("overrides", {}).update(ov)
        cmd = ["bun", "install"]
    json.dump(pkg, open(pkgp, "w"), indent=2)
    # bridge builds are minutes old: switch off minimum-release-age gates
    ienv = dict(env, npm_config_registry=BRIDGE, YARN_NPM_REGISTRY_SERVER=BRIDGE, YARN_ENABLE_IMMUTABLE_INSTALLS="false",
                YARN_NPM_MINIMAL_AGE_GATE="0", BUN_CONFIG_REGISTRY=BRIDGE)
    t_lock = time.time()
    while os.path.exists(os.path.join(EXP, "STORE_PRUNE.lock")) and time.time() - t_lock < 1200:
        time.sleep(10)  # the sweep's prune-store.py is freeing disk (shared VM store)
    rc = lane.sh(cmd, jwork, ienv, logf, ctx.left(1500))
    if rc != 0:
        t = open(logf, errors="replace").read()[-20000:]
        if any(x in t for x in ("ECONNRESET", "ETIMEDOUT", "EAI_AGAIN", "socket hang up", " 503", " 502", " 504",
                                "Gateway Timeout", "ERR_SOCKET")):
            time.sleep(30)
            rc = lane.sh(cmd, jwork, ienv, logf, ctx.left(1500))
    if rc != 0 and "Found a stale Vitest alias" in open(logf, errors="replace").read()[-20000:]:
        # the preview's `vp config` (a prepare script) asks for `vp migrate` before installing
        vp = lane.find_vp(jwork, ".")
        if vp:
            lane.sh([vp, "migrate", "--no-interactive", "--no-agent", "--no-editor", "--no-hooks"], jwork, ienv, logf, ctx.left(900))
            rc = lane.sh(cmd, jwork, ienv, logf, ctx.left(1500))
            ov["_migrated_before_install"] = rc
    return rc, ov


def run_vp(ctx, vp, args, cwd, env, out):
    t0 = time.monotonic()
    tmo = ctx.left(2400)
    p = subprocess.Popen([vp] + args, cwd=cwd, env=dict(env, EXP_RUN_TAG=f"{lane.LOG_PREFIX}-vp"), stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, text=True, errors="replace", start_new_session=True)
    timed_out = False
    try:
        so, se = p.communicate(timeout=tmo)
    except subprocess.TimeoutExpired:
        timed_out = True
        try:
            os.killpg(p.pid, 9)
        except OSError:
            pass
        so, se = p.communicate()
    lane.reap(f"{lane.LOG_PREFIX}-vp")
    with open(out, "w") as f:
        f.write(so + "\n--- stderr ---\n" + se)
    if timed_out:
        raise Budget()
    return p.returncode, so + se, time.monotonic() - t0


def tasks_of(s, n=160):
    return [(t["task"], kind(t), t["status"][:n]) for t in s]


# ------------------------------------------------------------------ one repo
def prepare(pc, ctx, work, odir, lane_name):
    """Clone at the pinned commit, discover pm/node/js root, apply override hooks. No install."""
    entry = {"repo": pc["repo"], "commit": pc["commit"], "category": "caching"}
    sl = slug(pc["repo"])
    plog = os.path.join(odir, "prep.log")
    ovr = lane.load_override(sl)
    if os.path.exists(work):
        shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work)
    genv = base_env(lane_name, 24, {"GIT_ASKPASS": "/bin/true"})
    info = {"override": bool(ovr)}
    url = f"https://github.com/{entry['repo']}.git"
    if lane.sh(["git", "init", "-q", work], EXP, genv, plog, 60) != 0:
        return dict(info, fail="clone")
    lane.sh(["git", "-C", work, "remote", "add", "origin", url], EXP, genv, plog, 60)
    commit = ovr.get("commit") or entry["commit"]
    rc = 1
    for _ in range(2):
        rc = lane.sh(["git", "-C", work, "fetch", "-q", "--depth", "1", "origin", commit], EXP, genv, plog, ctx.left(900))
        if rc == 0:
            break
        time.sleep(10)
    if rc != 0:
        return dict(info, fail="clone")
    if lane.sh(["git", "-C", work, "checkout", "-q", "FETCH_HEAD"], EXP, genv, plog, 300) != 0:
        return dict(info, fail="checkout")
    info["commit_used"] = subprocess.run(["git", "-C", work, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    if os.path.exists(os.path.join(work, ".gitmodules")):
        if lane.sh(["git", "-C", work, "submodule", "update", "--init", "--depth", "1"], work, genv, plog, ctx.left(900)) != 0:
            info["submodule_fail"] = True
    d = discover.discover(work)
    node = os.environ.get("P4_FORCE_NODE") or ovr.get("node") or d["node"]
    node = int(node)
    js_root = ovr.get("js_root") or d["js_root"]
    info.update(node=node, pm=d["pm"], js_root=js_root)
    env = base_env(lane_name, node, ovr.get("env"))
    jwork = os.path.normpath(os.path.join(work, js_root))
    for cmd in ovr.get("pre_install", []):
        if lane.sh(cmd, jwork, env, plog, ctx.left(1200), shell=True) != 0:
            return dict(info, fail="override-pre-install")
    info["post_install"] = ovr.get("post_install", [])
    return info


def check_repo(pc, a):
    work = os.path.join(EXP, "lanes", a.lane, "work", slug(pc["repo"]))
    t0 = time.time()
    try:
        res = _check_repo(pc, a, work)
    except Budget:
        res = {"repo": pc["repo"], "case": pc["case"]["id"], "error": "budget"}
    finally:
        if os.environ.get("P4_KEEP") != "1":  # P4_KEEP=1 keeps the work tree for a manual look
            shutil.rmtree(work, ignore_errors=True)
        for sub in ("pmcache",):
            shutil.rmtree(os.path.join(EXP, "lanes", a.lane, sub), ignore_errors=True)
        tmp = os.path.join(EXP, "tmp", a.lane)
        if os.path.isdir(tmp):
            for x in os.listdir(tmp):
                p = os.path.join(tmp, x)
                if os.path.isdir(p) and not os.path.islink(p):
                    shutil.rmtree(p, ignore_errors=True)
                else:
                    try:
                        os.unlink(p)
                    except OSError:
                        pass
    n = res.get("new") or {}
    res["valid"] = not res.get("error") and any(t[1] in ("hit", "miss") for t in (n.get("run1") or {}).get("tasks", []))
    res["secs"] = round(time.time() - t0, 1)
    res["target"] = a.target
    res["finished"] = now()
    return res


def _check_repo(pc, a, work):
    repo = pc["repo"]
    sl = slug(repo)
    odir = os.path.join(a.out, sl)
    os.makedirs(odir, exist_ok=True)
    ctx = Ctx(time.time() + REPO_BUDGET)
    case = pc["case"]
    res = {"repo": repo, "case": case["id"], "mode": "preview", "commit": pc["commit"], "r1_p4": pc.get("r1_p4", False)}
    info = prepare(pc, ctx, work, odir, a.lane)
    res.update({k: info.get(k) for k in ("commit_used", "node", "js_root", "override", "submodule_fail")})
    res["pm"] = (info.get("pm") or {}).get("name")
    if info.get("fail"):
        res["error"] = f"prep:{info['fail']}"
        return res
    jwork = os.path.normpath(os.path.join(work, info.get("js_root", ".")))
    env = base_env(a.lane, info["node"], lane.load_override(sl).get("env"))
    env.update(case.get("env", {}))
    cwd = os.path.normpath(os.path.join(work, case.get("cwd", ".")))
    ilog = os.path.join(odir, "install.log")
    rc, ov = preview_install(ctx, jwork, res["pm"], a.version, env, ilog)
    res["overrides"] = ov
    wsp = os.path.join(jwork, "pnpm-workspace.yaml")
    if os.path.isfile(wsp):
        shutil.copyfile(wsp, os.path.join(odir, "pnpm-workspace.after-install.yaml"))
    if rc != 0:
        res["error"] = "preview-install"
        res["install_tail"] = lane.tail(ilog, 25, 3000)
        return res
    for cmd in info.get("post_install") or []:
        if lane.sh(cmd, jwork, env, ilog, ctx.left(1800), shell=True) != 0:
            res["error"] = "override-post-install"
            return res
    vp = lane.find_vp(work, case.get("cwd", "."))
    if not vp:
        res["error"] = "no-vp"
        return res
    vr = subprocess.run([vp, "--version"], cwd=cwd, env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=120)
    res["vp_version"] = (vr.stdout + vr.stderr).strip()[:300]
    res["installed"] = installed_version(work, case.get("cwd", "."))
    if res["installed"] != a.version:
        res["error"] = f"preview-not-installed ({res['installed']})"
        return res
    bdir = os.path.join(jwork, "node_modules", "@voidzero-dev")
    res["bindings"] = sorted(x for x in os.listdir(bdir) if x.startswith("vite-plus-linux")) if os.path.isdir(bdir) else []
    if not res["bindings"]:
        pdir = os.path.join(jwork, "node_modules", ".pnpm")
        res["bindings"] = sorted({x.split("@")[1] for x in os.listdir(pdir) if x.startswith("@voidzero-dev+vite-plus-linux")}) \
            if os.path.isdir(pdir) else []
    pw = os.path.join(jwork, "node_modules", ".bin", "playwright")
    if os.path.exists(pw) and not a.target.endswith("musl"):
        lane.sh([pw, "install", "chromium"], jwork, env, os.path.join(odir, "pre.log"), ctx.left(900))
    for p in case.get("pre", []):
        pcwd = os.path.normpath(os.path.join(work, p.get("cwd", ".")))
        penv = dict(env, PATH=f"{pcwd}/node_modules/.bin:{work}/node_modules/.bin:{env['PATH']}")
        lane.sh(p["cmd"], pcwd, penv, os.path.join(odir, "pre.log"), ctx.left(1200), shell=True)
    args = [x for x in case["args"] if x not in ("--no-cache", "--cache")]
    task_args = args[1:]  # drop "run"
    res["args"] = ["run", "--cache"] + task_args
    cache_root = os.path.join(jwork, "node_modules", ".vite", "task-cache")
    shutil.rmtree(cache_root, ignore_errors=True)
    r = {}
    markers = {}
    rc1, t1, w1 = run_vp(ctx, vp, ["run", "--cache", "-v"] + task_args, cwd, env, os.path.join(odir, "run1.txt"))
    if "Run `vp migrate`" in t1 or "vp migrate" in t1 and "Failed to load task graph" in t1:
        mrc = lane.sh([vp, "migrate", "--no-interactive", "--no-agent", "--no-editor", "--no-hooks"], jwork, env,
                      os.path.join(odir, "migrate.log"), ctx.left(900))
        res["migrated"] = mrc
        shutil.rmtree(cache_root, ignore_errors=True)
        os.replace(os.path.join(odir, "run1.txt"), os.path.join(odir, "run1-premigrate.txt"))
        rc1, t1, w1 = run_vp(ctx, vp, ["run", "--cache", "-v"] + task_args, cwd, env, os.path.join(odir, "run1.txt"))
    markers["run1"] = marker_lines(t1)
    s1 = parse_summary(t1)
    r["run1"] = {"rc": rc1, "wall": round(w1, 1), "tasks": tasks_of(s1)}
    if not any(kind(t) == "miss" for t in s1):
        # nothing cacheable succeeded (the task fails with the preview, or nothing is cacheable): not a usable repo
        r["run1"]["tail"] = t1[-1500:]
        res["new"] = r
        res["markers"] = markers
        return res
    rc2, t2, w2 = run_vp(ctx, vp, ["run", "--cache", "-vv"] + task_args, cwd, env, os.path.join(odir, "run2.txt"))
    markers["run2"] = marker_lines(t2)
    s2 = parse_summary(t2)
    r["run2"] = {"rc": rc2, "wall": round(w2, 1), "tasks": tasks_of(s2)}
    # pick the probe file: a source file some task read; prefer one that no task writes (not an output, not under a
    # build-output dir), else fall back to round 1's rule (any source file read)
    outputs = {o["path"] for t in s2 for o in t["outputs"]}
    probe = None
    for strict in (True, False):
        for t in s2:
            if kind(t) != "hit":
                continue
            for inp in t["inputs"]:
                p = inp["path"]
                ext = os.path.splitext(p)[1]
                if inp["note"] or "node_modules" in p or ext not in SRC_EXT or p.startswith(".."):
                    continue
                if strict and (p in outputs or set(p.split("/")[:-1]) & BUILD_DIRS):
                    continue
                full = os.path.join(jwork, p)
                if os.path.isfile(full) and not os.path.islink(full):
                    probe = (t["task"], p, ext)
                    break
            if probe:
                break
        if probe:
            break
    if probe:
        readers = [t["task"] for t in s2 if any(i["path"] == probe[1] for i in t["inputs"])]
        edit_pin(os.path.join(jwork, probe[1]), probe[2])
        # -vv: a hit lists the inputs of the entry it matched, so a run-3 hit shows which version of the file it saw
        rc3, t3, w3 = run_vp(ctx, vp, ["run", "--cache", "-vv"] + task_args, cwd, env, os.path.join(odir, "run3.txt"))
        markers["run3"] = marker_lines(t3)
        s3 = parse_summary(t3)
        r["probe"] = {"file": probe[1], "readers": readers}
        r["run3"] = {"rc": rc3, "wall": round(w3, 1), "tasks": tasks_of(s3)}
        r["false_hits"], r["suspect_hits"] = run3_verdict(readers, r["run2"]["tasks"], r["run3"]["tasks"])
        rk = {task_key(x) for x in readers}
        r["other_misses"] = [(t["task"], t["status"][:160]) for t in s3 if task_key(t["task"]) not in rk and kind(t) == "miss"]
    else:
        r["probe"] = None
    # new file in a directory no task read as a folder and no task input lives in
    folders = {i["path"].rstrip("/") for t in s2 for i in t["inputs"] if i["note"] in ("folder", "listing")}
    input_dirs = {os.path.dirname(i["path"]) for t in s2 for i in t["inputs"]}
    # not a directory a task writes into either (a build would clean it)
    input_dirs |= {o.split("/")[0] for o in outputs} | BUILD_DIRS
    target = None
    for cand in (".github", ".vscode", "docs", "scripts", ".changeset", "examples", ".husky"):
        d = os.path.join(jwork, cand)
        if os.path.isdir(d) and not os.path.islink(d) and cand not in folders and cand not in input_dirs:
            target = cand
            break
    if target is None:
        for d in sorted(os.listdir(jwork)):
            full = os.path.join(jwork, d)
            if os.path.isdir(full) and not os.path.islink(full) and d not in folders and d not in input_dirs and d not in ("node_modules", ".git"):
                target = d
                break
    if target:
        with open(os.path.join(jwork, target, "p4-unrelated-new-file.txt"), "w") as f:
            f.write("p4\n")
        rc4, t4, w4 = run_vp(ctx, vp, ["run", "--cache", "-vv"] + task_args, cwd, env, os.path.join(odir, "run4.txt"))
        markers["run4"] = marker_lines(t4)
        s4 = parse_summary(t4)
        r["run4"] = {"dir": target, "rc": rc4, "wall": round(w4, 1), "tasks": tasks_of(s4, 200)}
        r["false_misses"] = [(t["task"], t["status"][:300]) for t in s4 if kind(t) == "miss"]
    r["unexpected_run1_hits"] = [t["task"] for t in s1 if kind(t) == "hit"]
    r["run2_not_hit"] = [(t["task"], t["status"][:300]) for t in s2 if kind(t) == "miss"]
    r["incomplete"] = [(run, t[0], t[2]) for run in ("run1", "run2", "run3", "run4") for t in (r.get(run) or {}).get("tasks", [])
                       if t[1] in ("incomplete", "ipcfail")]
    res["new"] = r
    res["markers"] = markers
    return res


# ------------------------------------------------------------------ driver
def maybe_prune():
    # only on dedicated machines (Actions): the VM's package store is shared with the sweep lanes
    if os.environ.get("P4_PRUNE") == "1" and disk_free_gb() < 6:
        for d in ("pnpm-store", "npm-cache", "bun-cache"):
            shutil.rmtree(os.path.join(TOOLS, d), ignore_errors=True)
            os.makedirs(os.path.join(TOOLS, d), exist_ok=True)
        lane.log(f"pruned package stores, free {disk_free_gb():.1f} GB")


def run(a):
    plan = read_json(a.plan)
    lane.LOG_PREFIX = a.lane
    os.makedirs(a.out, exist_ok=True)
    out = os.path.join(a.out, "results.jsonl")
    done = set()
    if os.path.exists(out):
        for l in open(out):
            if l.strip():
                done.add(json.loads(l)["repo"])
    mine = plan["cases"]
    # repos a target already has a usable result for (from earlier runs): p4/done.json {"<target>": [repo, ...]}
    skip = set((read_json(os.path.join(HERE, "done.json"), {}) or {}).get(a.target, [])) if plan.get("use_done", True) else set()
    mine = [c for c in mine if c["repo"] not in skip]
    if a.shard:
        i, n = (int(x) for x in a.shard.split("/"))
        mine = [c for c in mine if c["idx"] % n == i - 1]
    if a.only:
        want = set(a.only.split(","))
        mine = [c for c in mine if c["repo"] in want]
    t_end = time.time() + a.budget_minutes * 60
    write_json(os.path.join(a.out, f"_machine-{a.lane}.json"), {
        "target": a.target, "shard": a.shard, "uname": platform.uname()._asdict(), "started": now(),
        "libc": platform.libc_ver(), "version": a.version, "n_assigned": len(mine), "exp": EXP,
    })
    for pc in mine:
        if time.time() > t_end:
            lane.log("budget reached, stopping")
            break
        if pc["repo"] in done:
            continue
        maybe_prune()
        t_disk = time.time()
        while disk_free_gb() < MIN_FREE_GB and time.time() - t_disk < 1800:
            time.sleep(30)  # shared machine: wait for the prune guard rather than fill the disk
        if disk_free_gb() < MIN_FREE_GB:
            lane.log(f"disk below {MIN_FREE_GB} GB for 30 min, stopping")
            break
        if a.mem_gate:
            lane.wait_for_memory(limit_kb=a.mem_gate * 1000)
        lane.log(f"P4 {a.target} {pc['repo']} {pc['case']['id']}")
        try:
            res = check_repo(pc, a)
        except Exception as ex:  # noqa: BLE001
            import traceback
            res = {"repo": pc["repo"], "case": pc["case"]["id"], "error": repr(ex)[:500], "trace": traceback.format_exc()[-1500:],
                   "target": a.target, "valid": False}
        with open(out, "a") as f:
            f.write(json.dumps(res) + "\n")
        n = res.get("new") or {}
        lane.log(f"P4 result {pc['repo']} valid={res.get('valid')} err={res.get('error')} secs={res.get('secs')} "
                 f"false_hits={n.get('false_hits')} run4_misses={len(n.get('false_misses') or [])} "
                 f"run2_not_hit={len(n.get('run2_not_hit') or [])} incomplete={len(n.get('incomplete') or [])}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd")
    ap.add_argument("rest", nargs="*")
    ap.add_argument("--lane", default="p4")
    ap.add_argument("--plan")
    ap.add_argument("--version", default="")
    ap.add_argument("--target", default="")
    ap.add_argument("--out")
    ap.add_argument("--shard")
    ap.add_argument("--only")
    ap.add_argument("--budget-minutes", type=float, default=600)
    ap.add_argument("--mem-gate", type=int, default=0, help="MB of MemAvailable to wait for before each repo")
    ap.add_argument("--cases")
    ap.add_argument("--results-root")
    ap.add_argument("--r1-plan")
    a = ap.parse_intermixed_args()
    if a.cmd == "select":
        select(a)
    elif a.cmd == "run":
        run(a)
    elif a.cmd == "reanalyze":
        out = []
        for l in open(a.rest[0]):
            if not l.strip():
                continue
            r = json.loads(l)
            n = r.get("new") or {}
            if n.get("probe") and n.get("run3"):
                n["false_hits"], n["suspect_hits"] = run3_verdict(n["probe"]["readers"], n["run2"]["tasks"], n["run3"]["tasks"])
            out.append(json.dumps(r))
        open(a.rest[0], "w").write("\n".join(out) + "\n")


if __name__ == "__main__":
    main()
