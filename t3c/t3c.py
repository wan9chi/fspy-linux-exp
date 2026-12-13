"""Round 2 P4 extension: t3code cached test tasks (local cache only) with the preview vite-plus build.

usage: python3 -I t3c.py --work DIR --out DIR --version V --lane NAME [--shard i/n] [--uncached F]... [--concurrency 4]
       [--shared-file REL] DIR...
Run 1 is `node scripts/test-cached.ts` (what `pnpm test:cached` runs). Runs 2-4 run the same `vp run test-cache`
with the same T3_CACHED_TESTS file list at -vv. Between runs: run 3 appends a comment to one test file, run 4 appends
a comment to a shared source file. Each run's last-summary.json and stdout are saved to --out.
Repo code is untrusted: nothing here reads secrets, and the job has none."""
import argparse, glob, json, os, re, secrets, shlex, shutil, subprocess, sys, time

BRIDGE = "https://registry-bridge.viteplus.dev"


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def sh(cmd, cwd, env, out, timeout=None):
    t0 = time.monotonic()
    with open(out, "a") as f:
        f.write(f"\n$ {shlex.join(cmd)}   (cwd={cwd}, {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())})\n")
        f.flush()
        p = subprocess.run(cmd, cwd=cwd, env=env, stdout=f, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                           timeout=timeout)
        f.write(f"[rc={p.returncode} wall={time.monotonic() - t0:.1f}s]\n")
    return p.returncode, time.monotonic() - t0


def summary_path(work):
    c = sorted(glob.glob(os.path.join(work, "node_modules/.vite/task-cache/*/last-summary.json")),
               key=os.path.getmtime)
    return c[-1] if c else None


def save_summary(work, out, name):
    p = summary_path(work)
    if p:
        shutil.copy(p, os.path.join(out, f"{name}.summary.json"))
        return json.load(open(p))
    return None


def files_from_summary(work, summ):
    """Reconstruct the selected test files from the cached tasks' commands (one file per group)."""
    files = []
    for t in summ["tasks"]:
        if not t["task_name"].startswith("test-cache:") or t["task_name"] in ("test-cache:run",):
            continue
        cmd = t["command"]
        m = re.findall(r"'((?:[^']|'\"'\"')*)'", cmd)
        for rel in m:
            rel = rel.replace("'\"'\"'", "'")
            files.append(os.path.normpath(os.path.join(t["cwd"], rel)))
    return sorted(set(files))


def preview_install(work, version, env, logf):
    import yaml
    wsp = os.path.join(work, "pnpm-workspace.yaml")
    ws = yaml.safe_load(open(wsp))
    core = f"npm:@voidzero-dev/vite-plus-core@{version}"
    ov = {"vite-plus": version, "@voidzero-dev/vite-plus-core": version, "vite": core}
    cat = ws.get("catalog") or {}
    for k in ("vite-plus", "vite"):
        if k in cat:
            cat[k] = ov[k]
    ws.setdefault("overrides", {}).update(ov)
    ws["trustPolicyExclude"] = sorted(set(ws.get("trustPolicyExclude") or []) | {"vite-plus", "@voidzero-dev/*"})
    ws["minimumReleaseAge"] = 0
    yaml.safe_dump(ws, open(wsp, "w"), sort_keys=False)
    with open(os.path.join(work, ".npmrc"), "a") as f:
        f.write(f"\nregistry={BRIDGE}/\n@voidzero-dev:registry={BRIDGE}/\n")
    cmd = ["pnpm", "install", "--no-frozen-lockfile", f"--registry={BRIDGE}/", "--config.strict-peer-dependencies=false"]
    ienv = dict(env, npm_config_registry=BRIDGE)
    rc, _ = sh(cmd, work, ienv, logf, 2400)
    if rc != 0:
        time.sleep(30)
        rc, _ = sh(cmd, work, ienv, logf, 2400)
    return rc


def append_comment(path):
    with open(path, "a") as f:
        f.write("\n// p4-probe\n")


def classify(summ):
    """task -> (kind, detail) for the cached test groups."""
    res = {}
    for t in summ["tasks"]:
        n = t["task_name"]
        if not n.startswith("test-cache:") or n == "test-cache:run":
            continue
        r = t["result"]
        if "CacheHit" in r:
            res[n] = ("hit", "")
        elif "Spawned" in r:
            cs, oc = r["Spawned"]["cache_status"], r["Spawned"]["outcome"]
            if cs == "Disabled":
                k, d = "disabled", ""
            else:
                miss = cs["Miss"]
                if miss == "NotFound" or (isinstance(miss, dict) and "NotFound" in miss):
                    k, d = "miss", "not-found"
                elif isinstance(miss, dict) and "Changed" in miss:
                    ch = miss["Changed"]["changes"]
                    k, d = "miss", json.dumps(ch)[:600]
                else:
                    k, d = "miss", json.dumps(miss)[:300]
            if isinstance(oc, dict) and "Failed" in oc:
                d += f" [FAILED exit {oc['Failed'].get('exit_code')}]"
                k += "-failed"
            elif isinstance(oc, dict) and "Success" in oc and isinstance(oc["Success"], dict) and "NotUpdated" in oc["Success"]:
                d += f" [NotUpdated {json.dumps(oc['Success']['NotUpdated'])[:300]}]"
            elif isinstance(oc, dict) and "SpawnError" in oc:
                k += "-spawnerror"
            res[n] = (k, d)
        else:
            res[n] = ("other", json.dumps(r)[:300])
    return res


def readers(summ, rel):
    out = set()
    for t in summ["tasks"]:
        r = t["result"]
        b = None
        if "CacheHit" in r:
            b = r["CacheHit"].get("baseline")
        elif "Spawned" in r and isinstance(r["Spawned"]["cache_status"], dict):
            m = r["Spawned"]["cache_status"]["Miss"]
            if isinstance(m, dict) and "Changed" in m:
                b = m["Changed"].get("baseline")
        if b and rel in (b.get("inputs") or {}):
            out.add(t["task_name"])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--version", required=True)
    ap.add_argument("--lane", required=True)
    ap.add_argument("--commit", default="7d13649477b8700a1842f553dd275f12e57017c2")
    ap.add_argument("--shard")
    ap.add_argument("--uncached", action="append", default=[])
    ap.add_argument("--concurrency", default="4")
    ap.add_argument("--shared-file", required=True)
    ap.add_argument("--skip-install", action="store_true")
    ap.add_argument("--prep-only", action="store_true")
    ap.add_argument("dirs", nargs="+")
    a = ap.parse_args()
    work, out = os.path.abspath(a.work), os.path.abspath(a.out)
    os.makedirs(out, exist_ok=True)
    logf = os.path.join(out, "prep.log")
    env = {k: v for k, v in os.environ.items() if k in ("PATH", "HOME", "USER", "LANG", "TERM", "TMPDIR", "SHELL", "CI")}
    # a failing test group must not cancel the other groups (vp bails by default)
    env.update(CI="1", NO_COLOR="1", FORCE_COLOR="0", VP_RUN_BAIL="false")
    for k in list(env):
        if k.startswith("VP_REMOTE"):
            del env[k]
    rec = {"lane": a.lane, "dirs": a.dirs, "shard": a.shard, "uncached": a.uncached, "shared_file": a.shared_file,
           "runs": {}}
    if not a.skip_install:
        if not os.path.isdir(work):
            os.makedirs(work)
            for c in (["git", "init", "-q", work], ["git", "-C", work, "remote", "add", "origin",
                                                       "https://github.com/pingdotgg/t3code.git"],
                      ["git", "-C", work, "fetch", "-q", "--depth", "1", "origin", a.commit],
                      ["git", "-C", work, "checkout", "-q", "FETCH_HEAD"]):
                if sh(c, out, env, logf)[0] != 0:
                    rec["error"] = "clone"
                    json.dump(rec, open(os.path.join(out, "record.json"), "w"), indent=1)
                    return 1
        rc = preview_install(work, a.version, env, os.path.join(out, "install.log"))
        rec["install_rc"] = rc
        if rc != 0:
            rec["error"] = "install"
            json.dump(rec, open(os.path.join(out, "record.json"), "w"), indent=1)
            return 1
        # keep the install's edits out of `git ls-files --others` and out of the probes
        sh(["git", "-C", work, "add", "-A"], out, env, logf)
        sh(["git", "-C", work, "-c", "core.hooksPath=/dev/null", "-c", "user.name=p4", "-c", "user.email=p4@example.invalid", "commit", "-qm", "preview install"],
           out, env, logf)
    if a.prep_only:
        return 0
    vp = os.path.join(work, "node_modules/.bin/vp")
    rec["vp_version"] = subprocess.run([vp, "--version"], cwd=work, env=env, capture_output=True, text=True).stdout
    rec["installed"] = json.load(open(os.path.join(work, "node_modules/vite-plus/package.json")))["version"]
    rec["bindings"] = sorted(os.path.basename(p) for p in glob.glob(os.path.join(work, "node_modules/.pnpm/@voidzero-dev+vite-plus-linux*")))
    log("vp", rec["installed"], rec["bindings"])

    # run 1: the repo's own script
    cmd = ["node", "scripts/test-cached.ts", "--concurrency", a.concurrency]
    if a.shard:
        cmd += ["--shard", a.shard]
    for u in a.uncached:
        cmd += ["--uncached", u]
    cmd += a.dirs
    o1 = os.path.join(out, "run1.txt")
    rc, wall = sh(cmd, work, env, o1, 7200)
    s1 = save_summary(work, out, "run1")
    if not s1:
        rec["error"] = "no-summary-run1"
        json.dump(rec, open(os.path.join(out, "record.json"), "w"), indent=1)
        return 1
    files = files_from_summary(work, s1)
    uncached = [os.path.normpath(u) for u in a.uncached if os.path.normpath(u) in files]
    rec["files"] = files
    c1 = classify(s1)
    rec["runs"]["run1"] = {"rc": rc, "wall": round(wall, 1), "groups": c1}
    log("run1", rc, round(wall), "groups", len(c1))

    def vprun(name, verb):
        req = {"run": secrets.token_hex(16), "files": files, "groupSize": 1, "uncached": uncached}
        e = dict(env, T3_CACHED_TESTS=json.dumps(req))
        o = os.path.join(out, f"{name}.txt")
        rc, wall = sh([vp, "run", verb, "--concurrency-limit", a.concurrency, "test-cache"], work, e, o, 7200)
        s = save_summary(work, out, name)
        c = classify(s) if s else {}
        rec["runs"][name] = {"rc": rc, "wall": round(wall, 1), "groups": c}
        txt = open(o, errors="replace").read()
        rec["runs"][name]["tracking_incomplete_lines"] = sum(1 for l in txt.splitlines() if "tracking incomplete" in l.lower())
        log(name, rc, round(wall), {k: sum(1 for v in c.values() if v[0] == k) for k in sorted({v[0] for v in c.values()})})
        return s, c

    s2, c2 = vprun("run2", "-vv")
    # run 3: one test file whose group passed and hit in run 2, not the shared file's reader set preference
    cands = sorted(t for t, v in c2.items() if v[0] == "hit")
    by_task = {}
    for t in s1["tasks"]:
        if t["task_name"] in c1:
            fs = files_from_summary(work, {"tasks": [t]})
            if len(fs) == 1:
                by_task[t["task_name"]] = fs[0]
    shared_readers2 = readers(s2, a.shared_file) if s2 else set()
    pick = [t for t in cands if t in by_task and t not in shared_readers2] or [t for t in cands if t in by_task]
    edited_test = by_task[pick[0]] if pick else None
    rec["run3_edit"] = {"file": edited_test, "task": pick[0] if pick else None}
    if edited_test:
        append_comment(os.path.join(work, edited_test))
    s3, c3 = vprun("run3", "-vv")
    rec["shared_readers_run2"] = sorted(shared_readers2)
    rec["shared_readers_run3"] = sorted(readers(s3, a.shared_file)) if s3 else []
    append_comment(os.path.join(work, a.shared_file))
    s4, c4 = vprun("run4", "-vv")
    rec["shared_readers_run4_baseline"] = sorted(readers(s4, a.shared_file)) if s4 else []
    rec["task_files"] = by_task
    if not rec["runs"]["run1"].get("tracking_incomplete_lines"):
        rec["runs"]["run1"]["tracking_incomplete_lines"] = sum(
            1 for l in open(o1, errors="replace").read().splitlines() if "tracking incomplete" in l.lower())
    json.dump(rec, open(os.path.join(out, "record.json"), "w"), indent=1)
    for n in ("run2", "run3", "run4"):
        for p in (os.path.join(out, f"{n}.txt"), os.path.join(out, f"{n}.summary.json")):
            if os.path.exists(p) and os.path.getsize(p) > 20_000_000:
                subprocess.run(["gzip", "-f", p])
    log("done")
    return 0


if __name__ == "__main__":
    sys.exit(main())
