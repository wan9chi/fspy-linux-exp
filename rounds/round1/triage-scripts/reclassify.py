"""Re-classify every case under the given results roots with the current analyze.py (rewrites result.json).
  python3 -I reclassify.py HARNESS_DIR ROOT [ROOT ...]
Prints a per-root class count and the list of cases whose class set changed."""
import collections, json, os, sys
sys.path.insert(0, sys.argv[1])
import analyze  # noqa: E402

for root in sys.argv[2:]:
    cnt, changed, n = collections.Counter(), [], 0
    for rdir in sorted(os.listdir(root)):
        if ".partial-" in rdir or ".attempt" in rdir:
            continue
        rpath = os.path.join(root, rdir)
        info = analyze.read_json(os.path.join(rpath, "repo.json"))
        if not info:
            continue
        ctx = analyze.read_json(os.path.join(rpath, "ctx.json"), {})
        for c in info.get("cases") or []:
            cdir = os.path.join(rpath, c["id"])
            if not os.path.exists(os.path.join(cdir, "runs.json")):
                continue
            old = analyze.read_json(os.path.join(cdir, "result.json"), {}) or {}
            if "ENV_SKIP" in " ".join(old.get("classes", [])) or any(k.startswith("SKIPPED") for k in old.get("classes", [])):
                cnt.update(old.get("classes", [])); continue
            try:
                res = analyze.classify(cdir, ctx)
            except Exception as e:  # keep going, report
                res = {"classes": ["HARNESS_ERROR"]}
                print(f"ERROR {rdir}/{c['id']}: {e!r}")
            n += 1
            cnt.update(res.get("classes", []))
            if sorted(old.get("classes", [])) != sorted(res.get("classes", [])):
                m = (res.get("cmp") or {}).get("miss", 0)
                changed.append(f"{rdir}/{c['id']}: {old.get('classes')} -> {res.get('classes')} miss={len(m) if isinstance(m, list) else m}")
    print(f"== {root}: reclassified {n}; classes {dict(cnt.most_common())}")
    for line in changed:
        print("  changed", line)
