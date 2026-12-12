"""ENV_FAIL digest: python3 -I envfail.py RESULTS_DIR [--top-idx N]
Repo-level setup failures by stage, and case-level untracked failures with a guessed reason."""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import read_json  # noqa: E402

REASONS = [
    ("java", r"\bjava\b|JAVA_HOME|openapi-generator"),
    ("python", r"python3?:|No module named|pip install"),
    ("playwright/browser", r"playwright install|Executable doesn't exist|browserType\.launch|chromium|No usable sandbox"),
    ("network", r"ECONNREFUSED|ENOTFOUND|EAI_AGAIN|getaddrinfo|fetch failed|ETIMEDOUT|ECONNRESET|socket hang up"),
    ("secret/env", r"API_KEY|SECRET|TOKEN|DATABASE_URL|environment variable|env var|\.env\b"),
    ("missing build output", r"Cannot find module|ERR_MODULE_NOT_FOUND|Failed to resolve (import|entry)|does not provide an export|Could not resolve"),
    ("typecheck/lint errors", r"error TS\d+|Found \d+ errors?|✖ \d+ problems?|lint errors|eslint"),
    ("test failures", r"Tests? +\d+ failed|failed \(\d+\)|FAIL |AssertionError|expected .* to"),
    ("rust/cargo", r"cargo|rustc|napi build"),
    ("go", r"\bgo: |go build"),
    ("docker", r"docker"),
    ("timeout", r"TIMEOUT"),
    ("task not found", r"Task not found|not found in|No task|Unknown task|Missing script"),
    ("node version", r"Unsupported engine|requires Node|node version|The engine \"node\""),
    ("out of memory", r"heap out of memory|Killed|ENOMEM"),
]


def guess(text):
    for name, rx in REASONS:
        if re.search(rx, text, re.I):
            return name
    return "other"


def main():
    root = sys.argv[1]
    top = int(sys.argv[sys.argv.index("--top-idx") + 1]) if "--top-idx" in sys.argv else None
    stages, case_reasons, top_fail = {}, {}, []
    for sl in sorted(os.listdir(root)):
        d = os.path.join(root, sl)
        info = read_json(os.path.join(d, "repo.json"), {})
        fail = read_json(os.path.join(d, "fail"))
        done = read_json(os.path.join(d, "done"))
        if fail:
            k = f"{fail.get('class')}:{fail.get('stage')}"
            stages[k] = stages.get(k, 0) + 1
            if top is not None and info.get("idx", 999) < top:
                top_fail.append((info.get("idx"), info.get("repo"), k, guess(fail.get("tail", ""))))
            continue
        if not done:
            continue
        n_env = 0
        for cid, cl in done["classes"].items():
            if "ENV_FAIL" not in cl:
                continue
            n_env += 1
            t = ""
            for f in ("untracked.err", "untracked.out"):
                try:
                    with open(os.path.join(d, cid, f), errors="replace") as fh:
                        t += fh.read()[-6000:]
                except OSError:
                    pass
            r = read_json(os.path.join(d, cid, "runs.json"), {})
            if (r.get("untracked") or {}).get("timed_out"):
                t += " TIMEOUT"
            if r.get("pre_fail"):
                t += " PRE_FAIL"
            g = guess(t)
            case_reasons[g] = case_reasons.get(g, 0) + 1
        if top is not None and info.get("idx", 999) < top and n_env == len(done["classes"]):
            top_fail.append((info.get("idx"), info.get("repo"), "all-cases-ENV_FAIL", ""))
    print("repo setup failures:", json.dumps(dict(sorted(stages.items(), key=lambda kv: -kv[1]))))
    print("case ENV_FAIL reasons:", json.dumps(dict(sorted(case_reasons.items(), key=lambda kv: -kv[1]))))
    if top is not None:
        print(f"top-{top} queue repos with no passing case:")
        for x in sorted(top_fail, key=lambda x: x[0] or 0):
            print("  ", x)


main()
