"""run.py LABEL MODE KIND [CACHE_IN] -- one run in the molten triage copy.
KIND: file (vp test run tests/overlap-layout.a11y.tsx in tools/a11y) or full (vp run --no-cache a11y at root).
CACHE_IN: dir with saved vitest results.json files to restore before the run. Saves the cache after the run."""
import os, subprocess, sys, time, shutil, re, json
sys.path.insert(0, os.path.expanduser("~/exp/r2/harness"))
from common import base_env, parse_cli_summary
T = os.path.expanduser("~/exp/r2/triage/moltenship")
W = f"{T}/lane/work/Moltenship__time"
OUT = f"{T}/runs"
BIN = os.path.expanduser("~/exp/r2/bin")
CACHES = ["node_modules/.vite/vitest", "tools/a11y/node_modules/.vite/vitest"]
label, mode, kind = sys.argv[1:4]
cache_in = sys.argv[4] if len(sys.argv) > 4 else None
os.makedirs(OUT, exist_ok=True)
def memavail():
    for ln in open("/proc/meminfo"):
        if ln.startswith("MemAvailable"):
            return int(ln.split()[1]) // 1024
t0 = time.time()
while memavail() < 3500 and time.time() - t0 < 1200:
    time.sleep(15)
mem0 = memavail()
if cache_in:
    for c in CACHES:
        dst = f"{W}/{c}"
        shutil.rmtree(dst, ignore_errors=True)
        src = f"{cache_in}/{c.replace('/', '__')}"
        if os.path.isdir(src):
            shutil.copytree(src, dst)
env = base_env("molten", 24)
if os.environ.get("MOLTEN_PW"): env["PLAYWRIGHT_BROWSERS_PATH"] = os.environ["MOLTEN_PW"]
env["EXP_RUN_TAG"] = f"molten-{label}"
vp = f"{W}/node_modules/.bin/vp"
if kind == "file":
    cwd, args = f"{W}/tools/a11y", [vp, "test", "run", "tests/overlap-layout.a11y.tsx"]
else:
    cwd, args = W, [vp, "run", "--no-cache", "a11y"]
csv = f"{OUT}/{label}.csv"
wrap = [] if mode == "untracked" else [f"{BIN}/fspy-cli-{mode}", "-o", csv]
argv = ["taskset", "-c", "4-5", "timeout", "-k", "10", "1500"] + wrap + args
t1 = time.time()
with open(f"{OUT}/{label}.out", "wb") as fo, open(f"{OUT}/{label}.err", "wb") as fe:
    rc = subprocess.run(argv, cwd=cwd, env=env, stdout=fo, stderr=fe, stdin=subprocess.DEVNULL, start_new_session=True).returncode
wall = time.time() - t1
err = open(f"{OUT}/{label}.err", errors="replace").read()
if wrap:
    acc, child = parse_cli_summary(err)
    rc = child if child is not None else rc
    if os.path.exists(csv):
        os.unlink(csv)  # access sets were compared from the sweep's raw.gz
out = re.sub(r"\x1b\[[0-9;]*m", "", open(f"{OUT}/{label}.out", errors="replace").read())
tests = next((l.strip() for l in out.splitlines() if re.match(r"\s+Tests\s", l)), "")
files = [l for l in out.splitlines() if re.match(r"^ ?[✓❯×] \|", l)]
pos = next((i + 1 for i, l in enumerate(files) if "overlap-layout" in l), None)
fails = sorted({l.strip() for l in out.splitlines() if l.strip().startswith("×")})
sv = f"{OUT}/cache-after-{label}"
for c in CACHES:
    if os.path.isdir(f"{W}/{c}"):
        shutil.copytree(f"{W}/{c}", f"{sv}/{c.replace('/', '__')}", dirs_exist_ok=True)
rec = dict(label=label, mode=mode, kind=kind, cache_in=cache_in and os.path.basename(cache_in), rc=rc, wall=round(wall, 1),
           tests=tests, overlap_pos=pos, nfiles=len(files), nfail=len(fails), memavail_mb=mem0)
print(json.dumps(rec, ensure_ascii=False), flush=True)
with open(f"{OUT}/summary.jsonl", "a") as f:
    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
