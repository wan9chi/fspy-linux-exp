"""Gate A item A5 from the full-repo sweep results.

  python3 -I a5-from-sweep.py B6_SCAN_JSON R1_RESULTS OUT_DIR MACHINE=DIR [MACHINE=DIR ...]

B6_SCAN_JSON: the scans agent's b6-scan.json (`a5_cases`: repo, machine vm|gha|cs, case).
R1_RESULTS: round 1's results root (vm/, gha/, cs/). MACHINE=DIR: round-2 results roots, vm and x86
(round-1 vm cases are read from vm, gha and cs cases from x86). Only full-repo dirs `<slug>/` are read; the retired
A5-only dirs `<slug>~a5` ran a case without the earlier cases it depends on and are ignored.
Per case: PASS when round 2's classes equal round 1's (EXTRA, MISS_KIND, SLOW ignored, as in compare-rounds.py);
boardsesh/boardsesh c1-typecheck (B6, CRASH_SIG under NEW1 in round 1) passes when NEW2 is PASS with no
BREAK/FLAKY/CRASH_SIG. PENDING = no round-2 result yet; INCONCLUSIVE = round 2's untracked run failed (ENV_FAIL)
or the case was skipped. A5 = PASS when all cases pass, FAIL when any fails, else INCOMPLETE.
Writes OUT_DIR/a5.json and a5.md.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import read_json, slug  # noqa: E402

IGNORED = {"EXTRA", "MISS_KIND", "SLOW"}
BAD = {"BREAK", "FLAKY", "CRASH_SIG"}
MUST_PASS = {("boardsesh/boardsesh", "c1-typecheck")}
R2_OF = {"vm": "vm", "gha": "x86", "cs": "x86"}


def classes(res):
    return list((res or {}).get("classes") or [])


def main():
    b6, r1root, out = sys.argv[1], sys.argv[2], sys.argv[3]
    roots = dict(a.split("=", 1) for a in sys.argv[4:])
    cases = (read_json(b6, {}) or {}).get("a5_cases") or []
    rows = []
    for x in cases:
        repo, m, cid = x["repo"], x["machine"], x["case"]
        sl = slug(repo)
        r1 = read_json(os.path.join(r1root, m, sl, cid, "result.json"))
        r2root = roots.get(R2_OF[m])
        rdir = os.path.join(r2root, sl) if r2root else None
        r2 = read_json(os.path.join(rdir, cid, "result.json")) if rdir else None
        if r2 is None and rdir:
            done = read_json(os.path.join(rdir, "done"))
            if done and cid in done.get("classes", {}):
                r2 = {"classes": done["classes"][cid]}
            elif os.path.exists(os.path.join(rdir, "fail")):
                r2 = {"classes": ["SETUP_FAIL:" + (read_json(os.path.join(rdir, "fail"), {}) or {}).get("stage", "")]}
        c1, c2 = classes(r1), classes(r2)
        n1 = ((r2 or {}).get("new1") or {}).get("classes") or []
        k1, k2 = set(c1) - IGNORED, set(c2) - IGNORED
        if r2 is None:
            st = "PENDING"
        elif not c2 or "ENV_FAIL" in k2 or any(c.startswith(("SKIPPED", "SETUP_FAIL", "HARNESS_ERROR", "NO_RUN")) for c in k2):
            st = "INCONCLUSIVE"
        elif (repo, cid) in MUST_PASS:
            st = "PASS" if "PASS" in k2 and not (k2 & BAD) else "FAIL"
        else:
            st = "PASS" if k1 == k2 else "FAIL"
        rows.append({"repo": repo, "r1_machine": m, "r2_machine": R2_OF[m], "case": cid, "status": st,
                     "r1_classes": c1, "r2_classes": c2, "new1_classes": n1,
                     "rule": "NEW2 must PASS (B6)" if (repo, cid) in MUST_PASS else "same classes as round 1"})
    sts = [r["status"] for r in rows]
    verdict = "FAIL" if "FAIL" in sts else "PASS" if sts and all(s == "PASS" for s in sts) else "INCOMPLETE"
    os.makedirs(out, exist_ok=True)
    summary = {"verdict": verdict, "cases": len(rows), "counts": {s: sts.count(s) for s in sorted(set(sts))}, "rows": rows}
    with open(os.path.join(out, "a5.json"), "w") as f:
        json.dump(summary, f, indent=1)
    L = [f"# A5 from the sweep: {verdict}", "", f"{len(rows)} cases: " + ", ".join(f"{k} {v}" for k, v in summary["counts"].items()), "",
         "| status | repo | case | r1 (machine) | r2 NEW2 (machine) | r2 NEW1 | rule |", "|---|---|---|---|---|---|---|"]
    for r in sorted(rows, key=lambda r: (r["status"] == "PASS", r["repo"], r["case"])):
        L.append(f"| {r['status']} | {r['repo']} | {r['case']} | {'|'.join(r['r1_classes'])} ({r['r1_machine']}) | "
                 f"{'|'.join(r['r2_classes'])} ({r['r2_machine']}) | {'|'.join(r['new1_classes'])} | {r['rule']} |")
    with open(os.path.join(out, "a5.md"), "w") as f:
        f.write("\n".join(L) + "\n")
    print(L[0], "-", L[2])


if __name__ == "__main__":
    main()
