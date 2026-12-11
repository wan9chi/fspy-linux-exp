"""P4: cache end to end.

  python3 -I p4.py select CASES_CSV OUT_PLAN [N=15]
  python3 -I p4.py run --lane p1 --plan PLAN --mode preview --version 0.0.0-commit.SHA
  python3 -I p4.py run --lane p1 --plan PLAN --mode vt          (fallback: vt-new and vt-main, root vite-task.json)
Per repo: fresh clone + install (+ preview install), then
  run1 `run -v ARGS` (expect miss), run2 `run -vv ARGS` (expect all hit; per-task inputs),
  edit one source file a task read (expect that task to miss), run3,
  new file in a directory no task read (expect all hit), run4.
"""
import argparse
import csv
import json
import os
import re
import shutil
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("EXP_RESULTS", os.path.join(os.environ.get("EXP") or os.path.expanduser("~/exp"), "p4", "results"))
import lane  # noqa: E402
from common import BIN, EXP, OFFICIAL_RESULTS, base_env, read_json, slug, write_json  # noqa: E402

try:
    import yaml  # type: ignore
except ImportError:
    yaml = None

PDIR = os.path.join(EXP, "p4")
BRIDGE = "https://registry-bridge.viteplus.dev"
SRC_EXT = {".ts": "//", ".tsx": "//", ".js": "//", ".jsx": "//", ".mjs": "//", ".cjs": "//", ".mts": "//", ".cts": "//",
           ".css": "/*", ".scss": "/*", ".less": "/*", ".vue": "<!--", ".svelte": "<!--", ".html": "<!--", ".md": "<!--",
           ".mdx": "{/*", ".astro": "<!--"}
TASK_RE = re.compile(r"^\s*\[\d+\]\s+(\S+?):\s+\$ ")
STATUS_RE = re.compile(r"^\s*→\s+(.*)$")


def select(cases_csv, out, n=15):
    rows = list(csv.DictReader(open(cases_csv)))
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
        rank = {"build": 0, "test": 1, "lint": 2, "typecheck": 3, "docs": 4}.get(r["kind"], 5)
        by_repo.setdefault(r["repo"], []).append((rank, uw, r))
    chosen = []
    for repo, cs in sorted(by_repo.items(), key=lambda kv: -int(kv[1][0][2]["stars"] or 0)):
        cs.sort(key=lambda x: (x[1] < 1.5, x[0], -x[1]))
        r = cs[0][2]
        chosen.append({"repo": repo, "case": r["case"], "pm": r["pm"], "kind": r["kind"], "u_wall": float(r["u_wall"])})
    # prefer variety of package managers
    pm_order = {}
    out_list = []
    for c in chosen:
        pm_order.setdefault(c["pm"], []).append(c)
    while any(pm_order.values()):
        for pm in list(pm_order):
            if pm_order[pm]:
                out_list.append(pm_order[pm].pop(0))
    write_json(out, {"cases": out_list, "eligible_repos": len(chosen), "target": n})
    print(f"selected {len(out_list)} of {len(chosen)} repos")


def on_bridge(name, version):
    # curl, not urllib: Python's strict X.509 checks reject some CA bundles
    r = subprocess.run(["curl", "-s", "-o", "/dev/null", "-w", "%{http_code}", "--max-time", "30", f"{BRIDGE}/{name}/{version}"],
                       capture_output=True, text=True)
    return r.stdout.strip() == "200"


def installed_version(work, cwd):
    d = os.path.normpath(os.path.join(work, cwd))
    while True:
        p = os.path.join(d, "node_modules", "vite-plus", "package.json")
        if os.path.exists(p):
            return json.load(open(p)).get("version")
        if d == work or len(d) <= len(work):
            return None
        d = os.path.dirname(d)


def parse_summary(text):
    """[(task, status_line, inputs[])] from a -v / -vv full summary."""
    tasks, cur = [], None
    in_inputs = False
    for line in text.splitlines():
        m = TASK_RE.match(line)
        if m:
            cur = {"task": m.group(1), "status": "", "inputs": [], "outputs": []}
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
    if s.startswith("Not cached"):
        return "notcached"
    return "other"


def edit_pin(path, ext):
    c = SRC_EXT[ext]
    end = {"//": "", "/*": " */", "<!--": " -->", "{/*": " */}"}[c]
    with open(path, "a") as f:
        f.write(f"\n{c} p4-probe{end}\n")


def preview_install(work, jwork, pm, version, env, logf):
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
            ws["minimumReleaseAgeExclude"] = sorted(set(ws.get("minimumReleaseAgeExclude") or []) | set(excl))
        # pnpm still honours package.json "pnpm.overrides" on older majors
        if isinstance(pkg.get("pnpm"), dict) and "overrides" in pkg["pnpm"]:
            pkg["pnpm"]["overrides"].update(ov)
        yaml.safe_dump(ws, open(wsp, "w"), sort_keys=False)
        cmd = ["pnpm", "install", "--no-frozen-lockfile", f"--registry={BRIDGE}/"]
    elif pm == "npm":
        pkg.setdefault("overrides", {}).update(ov)
        cmd = ["npm", "install", "--no-audit", "--no-fund", f"--registry={BRIDGE}/"]
    elif pm.startswith("yarn"):
        pkg.setdefault("resolutions", {}).update(ov)
        cmd = ["yarn", "install"]
    else:
        pkg.setdefault("overrides", {}).update(ov)
        cmd = ["bun", "install"]
    json.dump(pkg, open(pkgp, "w"), indent=2)
    ienv = dict(env, npm_config_registry=BRIDGE, YARN_NPM_REGISTRY_SERVER=BRIDGE, YARN_ENABLE_IMMUTABLE_INSTALLS="false",
                BUN_CONFIG_REGISTRY=BRIDGE)
    rc = lane.sh(cmd, jwork, ienv, logf, 1500)
    return rc, ov


def run_vp(vp, args, cwd, env, out):
    t0 = time.monotonic()
    p = subprocess.run([vp] + args, cwd=cwd, env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=2400)
    with open(out, "w") as f:
        f.write(p.stdout + "\n--- stderr ---\n" + p.stderr)
    return p.returncode, p.stdout + p.stderr, time.monotonic() - t0


def check_repo(pc, a):
    work = os.path.join(EXP, "lanes", a.lane, "work", slug(pc["repo"]))
    try:
        res = _check_repo(pc, a)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    n = res.get("new") or {}
    res["valid"] = not res.get("error") and any(t[1] != "notcached" for t in (n.get("run1") or {}).get("tasks", []))
    return res


def _check_repo(pc, a):
    repo = pc["repo"]
    sl = slug(repo)
    odir = os.path.join(PDIR, a.mode, sl)
    os.makedirs(odir, exist_ok=True)
    entry = next(e for e in lane.load_queue() if e["repo"] == repo)
    rdir = os.path.join(lane.RESULTS, sl)
    os.makedirs(rdir, exist_ok=True)
    work = os.path.join(EXP, "lanes", a.lane, "work", sl)
    info = lane.prepare(entry, a.lane, rdir, work)
    res = {"repo": repo, "case": pc["case"], "mode": a.mode}
    if info.get("fail"):
        res["error"] = f"prep:{info['fail']['stage']}"
        return res
    official = read_json(os.path.join(OFFICIAL_RESULTS, sl, "repo.json"))
    case = next(c for c in official["cases"] if c["id"] == pc["case"])
    jwork = os.path.normpath(os.path.join(work, info.get("js_root", ".")))
    env = base_env(a.lane, info["node"], lane.load_override(sl).get("env"))
    env.update(case.get("env", {}))
    cwd = os.path.normpath(os.path.join(work, case.get("cwd", ".")))
    for p in case.get("pre", []):
        pcwd = os.path.normpath(os.path.join(work, p.get("cwd", ".")))
        penv = dict(env, PATH=f"{pcwd}/node_modules/.bin:{work}/node_modules/.bin:{env['PATH']}")
        lane.sh(p["cmd"], pcwd, penv, os.path.join(odir, "pre.log"), 1200, shell=True)
    args = [x for x in case["args"] if x != "--no-cache"]
    task_args = args[1:]  # drop "run"
    vps = {}
    if a.mode == "preview":
        rc, ov = preview_install(work, jwork, info["pm"]["name"], a.version, env, os.path.join(odir, "install.log"))
        res["overrides"] = ov
        if rc != 0:
            res["error"] = "preview-install"
            return res
        vp = lane.find_vp(work, case.get("cwd", "."))
        vr = subprocess.run([vp, "--version"], cwd=cwd, env=env, capture_output=True, text=True)
        res["vp_version"] = (vr.stdout + vr.stderr).strip()[:300]
        res["installed"] = installed_version(work, case.get("cwd", "."))
        if res["installed"] != a.version:
            res["error"] = f"preview-not-installed ({res['installed']})"
            return res
        vps["new"] = vp
    else:
        with open(os.path.join(jwork, "vite-task.json"), "w") as f:
            f.write('{ "cache": true }\n')
        vps["new"] = os.path.join(BIN, "vt-new")
        vps["main"] = os.path.join(BIN, "vt-main")
    cache_root = os.path.join(jwork, "node_modules", ".vite", "task-cache")
    for n, (impl, vp) in enumerate(vps.items()):
        if n:
            # each implementation starts from the same tree and an empty cache
            subprocess.run(["git", "-C", work, "checkout", "-q", "--", "."], env=env)
            for root, _dirs, files in os.walk(jwork):
                if "p4-unrelated-new-file.txt" in files:
                    os.unlink(os.path.join(root, "p4-unrelated-new-file.txt"))
                _dirs[:] = [d for d in _dirs if d not in ("node_modules", ".git")]
        shutil.rmtree(cache_root, ignore_errors=True)
        r = {}
        rc1, t1, w1 = run_vp(vp, ["run", "-v"] + task_args, cwd, env, os.path.join(odir, f"{impl}-run1.txt"))
        s1 = parse_summary(t1)
        rc2, t2, w2 = run_vp(vp, ["run", "-vv"] + task_args, cwd, env, os.path.join(odir, f"{impl}-run2.txt"))
        s2 = parse_summary(t2)
        r["run1"] = {"rc": rc1, "wall": round(w1, 1), "tasks": [(t["task"], status_kind(t["status"]), t["status"][:160]) for t in s1]}
        r["run2"] = {"rc": rc2, "wall": round(w2, 1), "tasks": [(t["task"], status_kind(t["status"]), t["status"][:160]) for t in s2]}
        # pick the probe file: a source file some task read
        probe = None
        for t in s2:
            for inp in t["inputs"]:
                p = inp["path"]
                ext = os.path.splitext(p)[1]
                if inp["note"] or "node_modules" in p or ext not in SRC_EXT or p.startswith(".."):
                    continue
                full = os.path.join(jwork, p)
                if os.path.isfile(full):
                    probe = (t["task"], p, ext)
                    break
            if probe:
                break
        readers = []
        if probe:
            readers = [t["task"] for t in s2 if any(i["path"] == probe[1] for i in t["inputs"])]
            edit_pin(os.path.join(jwork, probe[1]), probe[2])
            rc3, t3, w3 = run_vp(vp, ["run", "-v"] + task_args, cwd, env, os.path.join(odir, f"{impl}-run3.txt"))
            s3 = parse_summary(t3)
            r["probe"] = {"file": probe[1], "readers": readers}
            r["run3"] = {"rc": rc3, "wall": round(w3, 1), "tasks": [(t["task"], status_kind(t["status"]), t["status"][:160]) for t in s3]}
            r["false_hits"] = [t["task"] for t in s3 if t["task"] in readers and status_kind(t["status"]) == "hit"]
            r["other_misses"] = [(t["task"], t["status"][:160]) for t in s3 if t["task"] not in readers and status_kind(t["status"]) == "miss"]
        else:
            r["probe"] = None
        # new file in a directory no task read as a folder and no task input lives in
        folders = {i["path"].rstrip("/") for t in s2 for i in t["inputs"] if i["note"] in ("folder", "listing")}
        input_dirs = {os.path.dirname(i["path"]) for t in s2 for i in t["inputs"]}
        target = None
        for cand in (".github", ".vscode", "docs", "scripts", ".changeset", "examples", ".husky"):
            d = os.path.join(jwork, cand)
            if os.path.isdir(d) and cand not in folders and cand not in input_dirs:
                target = cand
                break
        if target is None:
            for d in sorted(os.listdir(jwork)):
                if os.path.isdir(os.path.join(jwork, d)) and d not in folders and d not in input_dirs and d not in ("node_modules", ".git"):
                    target = d
                    break
        if target:
            with open(os.path.join(jwork, target, "p4-unrelated-new-file.txt"), "w") as f:
                f.write("p4\n")
            rc4, t4, w4 = run_vp(vp, ["run", "-vv"] + task_args, cwd, env, os.path.join(odir, f"{impl}-run4.txt"))
            s4 = parse_summary(t4)
            r["run4"] = {"dir": target, "rc": rc4, "wall": round(w4, 1),
                         "tasks": [(t["task"], status_kind(t["status"]), t["status"][:200]) for t in s4]}
            r["false_misses"] = [(t["task"], t["status"][:200]) for t in s4 if status_kind(t["status"]) == "miss"]
        r["unexpected_run1_hits"] = [t["task"] for t in s1 if status_kind(t["status"]) == "hit"]
        r["run2_not_hit"] = [(t["task"], t["status"][:200]) for t in s2 if status_kind(t["status"]) != "hit"]
        res[impl] = r
    return res


def run(a):
    plan = read_json(a.plan)
    lane.LOG_PREFIX = a.lane
    out = os.path.join(PDIR, f"results-{a.mode}.jsonl")
    done, valid = set(), 0
    if os.path.exists(out):
        for l in open(out):
            if l.strip():
                r = json.loads(l)
                done.add(r["repo"])
                valid += bool(r.get("valid"))
    for pc in plan["cases"]:
        if valid >= plan.get("target", 15):
            break
        if pc["repo"] in done:
            continue
        lane.wait_for_memory()
        lane.log(f"P4 {a.mode} {pc['repo']} {pc['case']}")
        try:
            res = check_repo(pc, a)
        except Exception as ex:  # noqa: BLE001
            res = {"repo": pc["repo"], "case": pc["case"], "error": repr(ex)[:500]}
        valid += bool(res.get("valid"))
        with open(out, "a") as f:
            f.write(json.dumps(res) + "\n")
        lane.log(f"P4 result {json.dumps(res)[:400]}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd")
    ap.add_argument("rest", nargs="*")
    ap.add_argument("--lane", default="p1")
    ap.add_argument("--plan", default=os.path.join(PDIR, "plan.json"))
    ap.add_argument("--mode", default="preview")
    ap.add_argument("--version", default="")
    a = ap.parse_args()
    if a.cmd == "select":
        select(a.rest[0], a.rest[1], int(a.rest[2]) if len(a.rest) > 2 else 15)
    elif a.cmd == "run":
        run(a)


if __name__ == "__main__":
    main()
