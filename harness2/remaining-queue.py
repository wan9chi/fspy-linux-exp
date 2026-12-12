"""Queue of the entries no wave has finished yet (for a second Actions wave or a VM restart elsewhere).

  python3 -I remaining-queue.py QUEUE OUT RESULTS_DIR...

An entry is finished when <results>/<slug>[~variant]/ has `done` or `fail` in any RESULTS_DIR. Unfinished entries
keep their order and get new idx values 0..N-1 (shards split by idx).
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import rslug  # noqa: E402


def main():
    q, out, roots = sys.argv[1], sys.argv[2], sys.argv[3:]
    es = [json.loads(ln) for ln in open(q) if ln.strip()]
    left = [e for e in es if not any(os.path.exists(os.path.join(r, rslug(e), f)) for r in roots for f in ("done", "fail"))]
    with open(out, "w") as f:
        for i, e in enumerate(left):
            f.write(json.dumps(dict(e, idx=i), sort_keys=True) + "\n")
    print(f"{len(left)} of {len(es)} entries left -> {out}")


if __name__ == "__main__":
    main()
