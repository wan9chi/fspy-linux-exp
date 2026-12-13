"""usage: python3 -I strace_check.py WORK OUT TESTS(comma) FILES(comma)
For each test: find its package dir and `test` script, run it for that one file under strace -f (no vp run, no fspy),
and record every syscall line mentioning each FILE."""
import json, os, re, shlex, subprocess, sys

work, out, tests, files = sys.argv[1], sys.argv[2], sys.argv[3].split(","), sys.argv[4].split(",")
env = {k: v for k, v in os.environ.items() if k in ("PATH", "HOME", "USER", "LANG", "TERM", "TMPDIR")}
env.update(CI="1", NO_COLOR="1", UV_USE_IO_URING="0")
res = {}
for i, t in enumerate(t for t in tests if t):
    d = os.path.dirname(os.path.join(work, t))
    while not os.path.exists(os.path.join(d, "package.json")):
        d = os.path.dirname(d)
    script = json.load(open(os.path.join(d, "package.json"))).get("scripts", {}).get("test", "vp test run")
    rel = os.path.relpath(os.path.join(work, t), d)
    argv = shlex.split(script)
    argv[0] = os.path.join(work, "node_modules/.bin/vp")
    tr = os.path.join(out, f"trace-{i}.txt")
    cmd = ["strace", "-f", "-qq", "-s", "300", "-e", "trace=%file,%desc", "-e", "signal=none", "-o", tr] + argv + [rel]
    p = subprocess.run(cmd, cwd=d, env=env, capture_output=True, text=True, errors="replace", timeout=1200)
    open(os.path.join(out, f"test-{i}.log"), "w").write(shlex.join(cmd) + "\n" + p.stdout[-20000:] + "\n--- stderr\n" + p.stderr[-20000:])
    hits = {}
    lines = open(tr, errors="replace").read().splitlines()
    for f in files:
        absf = os.path.join(work, f)
        base = os.path.basename(f)
        m = [l for l in lines if absf in l or ('"' + base) in l or ("/" + base + '"') in l]
        hits[f] = {"n": len(m), "opens": sum(1 for l in m if re.search(r"\bopen(at2?)?\(", l)),
                   "sample": m[:6]}
    res[t] = {"rc": p.returncode, "trace_lines": len(lines), "files": hits}
    print(t, p.returncode, {f: (h["n"], h["opens"]) for f, h in hits.items()}, flush=True)
json.dump(res, open(os.path.join(out, "strace.json"), "w"), indent=1)
