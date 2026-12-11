# fspy-linux-exp

Harness for a real-world compatibility and accuracy round of the fspy Linux backend
(seccomp + SIGSYS launcher) used by `vp run`, compared with the LD_PRELOAD backend.

- `queue.jsonl`: repos from [wan9chi/vite-task-usages](https://github.com/wan9chi/vite-task-usages) `data/sampled_repos.json`, ordered by `harness/queue.py`.
- `harness/`: per-repo setup, case discovery, the four runs per case (untracked, new, main, new), access-set comparison.
- `.github/workflows/exp.yml`: x86-64 fallback on GitHub Actions.
- `.devcontainer/`: codespace used for x86-64 runs.
