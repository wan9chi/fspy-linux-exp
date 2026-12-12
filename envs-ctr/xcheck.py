"""strace cross-check of one case: paths the untracked strace run saw (tracked syscalls) that NEW2's CSV lacks.

usage: python3 -I xcheck.py STRACE_LOG CWD CASE_DIR REPO_DIR TMP_DIR > xcheck.json
Uses the probe suite's fsnorm (strace parsing, pseudo-fs/launcher exclusions, mkstemp masking). NEW2's set comes
from the harness's new2.raw.gz (unique CSV rows), NEW1's from new1.raw.gz.
"""
import gzip
import json
import os
import sys

sys.path.insert(0, "/probes/lib")
import fsnorm  # noqa: E402

log, cwd, case_dir, repo, tmp = sys.argv[1:6]
subs = [(repo, "$REPO"), (tmp, "$TMP")]
nz = fsnorm.Normaliser(subs)


def load_gz(p):
    out = set()
    if not os.path.exists(p):
        return None
    with gzip.open(p, "rt", encoding="utf-8", errors="surrogateescape") as g:
        import csv
        for rec in csv.reader(g):
            if not rec:
                continue
            m = fsnorm.ROW.match(rec[0])
            if m:
                out.add((m.group(1), nz(fsnorm.unescape_bstr(m.group(2)))))
    return out


raw, unresolved, denied = fsnorm.parse_strace(log, os.fsencode(cwd))
sset = {(k, nz(p)) for k, p in raw}
n2 = load_gz(os.path.join(case_dir, "new2.raw.gz"))
n1 = load_gz(os.path.join(case_dir, "new1.raw.gz"))
real, rand = fsnorm.compare_with_strace([sset], n2)
n1paths = {fsnorm.mask(p) for _, p in n1} if n1 else set()
spaths = {fsnorm.mask(p) for _, p in sset if not fsnorm.excluded(p)}
n2paths = {fsnorm.mask(p) for _, p in n2}
res = {
    "strace_paths": len(spaths), "new2_paths": len(n2paths), "new1_paths": len(n1paths),
    "strace_unresolved": unresolved, "strace_seccomp_denied": denied,
    "missing_from_new2": len(real), "missing_random_names": len(rand),
    "missing_from_new2_but_in_new1": len([p for p in real if p in n1paths]),
    "missing_sample": [p.decode("utf-8", "replace") for p in real[:40]],
    "missing_by_root": {k: len([p for p in real if p.startswith(k.encode())]) for k in ("$TMP/", "$REPO/node_modules/", "$REPO/")},
    "missing_outside_tmp": [p.decode("utf-8", "replace") for p in real if not p.startswith(b"$TMP/")][:60],
    "covered_pct": round(100.0 * len(spaths & n2paths) / max(1, len(spaths)), 2),
}
print(json.dumps(res, indent=1))
