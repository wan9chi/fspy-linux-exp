import csv, gzip, re, sys, collections
d = sys.argv[1]
def load(m):
    s = set()
    with gzip.open(f"{d}/{m}.raw.gz", "rt", errors="replace") as g:
        for r in csv.reader(g):
            if r:
                s.add(r[0])
    return s
def norm(x):
    x = re.sub(r"/proc/\d+", "/proc/<pid>", x)
    x = re.sub(r"\d{3,}", "<n>", x)
    x = re.sub(r"failure-screenshots/[^\"]*", "failure-screenshots/<...>", x)
    return x
S = {m: load(m) for m in ["new1", "new1_r", "new2", "new2_r", "main"]}
N = {m: {norm(x) for x in s} for m, s in S.items()}
for m in S: print(m, len(S[m]), "norm", len(N[m]))
stable1 = N["new1"] & N["new1_r"]; stable2 = N["new2"] & N["new2_r"]
any1 = N["new1"] | N["new1_r"]; any2 = N["new2"] | N["new2_r"]
only2 = sorted(stable2 - any1); only1 = sorted(stable1 - any2)
print("== in both new2 runs, in neither new1 run:", len(only2))
c = collections.Counter(re.sub(r"(/[^/\"]+){2,}\"?\)?$", "/...", x)[:110] for x in only2)
for k, v in c.most_common(40): print(v, k)
print("== in both new1 runs, in neither new2 run:", len(only1))
c = collections.Counter(re.sub(r"(/[^/\"]+){2,}\"?\)?$", "/...", x)[:110] for x in only1)
for k, v in c.most_common(40): print(v, k)
for tag, s in (("proc", "/proc/"), ("font", "font"), ("chrome", "chrome-headless")):
    for m in ("new1", "new2", "main"):
        print(tag, m, len([x for x in N[m] if s in x]))
print("== /proc rows new2 vs new1 (normalized), new2 only / new1 only")
p1 = {x for x in any1 if "/proc/" in x}; p2 = {x for x in any2 if "/proc/" in x}
for x in sorted(p2 - p1)[:60]: print(" +", x)
for x in sorted(p1 - p2)[:60]: print(" -", x)
print("== full only2")
for x in only2: print(" ", x)
