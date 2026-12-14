# NEW4 re-check: `vp run` integration (A10, A12, A8, §4.5 cold-start race, nested, `--dry-run`, seccomp unavailable, B7 at vp level, smoke cache), 2026-12-13 18:08–19:22Z

**Builds.** NEW4 preview `vite-plus@0.0.0-commit.c2045d237c147f6c7165fb377edbe42f866923f0` (vite-task `5a449ad8`, see
`results/preview/NEW4.md`). Reference: the NEW3 preview `0.0.0-commit.92f0572a…` (vite-task `fb9b87d8`), run side by
side in the same jobs. fspy-cli NEW4 `5a449ad8` and NEW3 `fb9b87d8` (built in the job; sha256 prefixes x86_64 NEW4
`e1285498…`, NEW3 `79d33d71…`; aarch64 NEW4 `a44452b4…`, NEW3 `deb7bb66…`; static musl builds for the Alpine job).
Slot mapping in the logs (the round's harness convention): checks.sh slot `new2` = **NEW4**, slot `main` = **NEW3**,
F2 = fspy-cli NEW4, F1 = fspy-cli NEW3.

**Where.** Actions in wan9chi/fspy-linux-exp, workflow `integ-new4.yml` (scripts `integ/checks.sh` and
`integ3/extra.sh` unchanged, plus `integ4/build-fspy-musl.sh`), full run
https://github.com/wan9chi/fspy-linux-exp/actions/runs/49150112706 (commit `16a2fec`), after smoke run 49144886793
(racen=2, b7n=2, all checks on all 3 jobs). Machines: **x64 gnu** ubuntu-24.04 (AMD EPYC 9V74, 4 vCPU, kernel
7.0.0-1020-azure, glibc 2.39, Node 24.22.3); **arm64 gnu** ubuntu-24.04-arm (Neoverse-N2, 7.0.0-1020-azure, glibc
2.39, Node 24.23.0); **x64 musl** node:24-alpine `sha256:0b019592…c4c7de477c4` (Alpine 3.25, Node 24.24.0) under
`docker run` (default seccomp profile) on an ubuntu-24.04 runner. The VM rwo was not used.

Changes from the NEW3 integ run: `a10` added on all three targets; `nested` (vp in vp, `--dry-run` in a task, fspy-cli
as a task) now also runs in the musl container, with static musl fspy-cli builds; `paths` and `unwritable` dropped
(not in the NEW4 list; their code is unchanged NEW3 → NEW4).

## Verdicts

| check | x64 gnu | arm64 gnu | x64 musl | NEW4 vs NEW3 |
|---|---|---|---|---|
| A10 fresh repo, miss then hit | PASS | PASS | PASS | identical: run 1 `Miss(NotFound)->Updated`, run 2 hit, no tracking-incomplete text; inputs `.`, `build.mjs`, `src/input.txt` on both builds |
| A12 noexec TMPDIR (D6), vp level | PASS | PASS | PASS | identical. `SpawnError` (EACCES), rc 1, not cached in two runs or after an input change; the exec-allowed TMPDIR then gives a miss followed by a hit. Message byte-identical to NEW3 (prior run and same-run slot) |
| A8 Landlock K1 task (D2) | PASS | PASS | PASS | identical. `execv: Permission denied`, `Failed({"exit_code":1})`, run 2 misses and fails again |
| §4.5 cold-start race | PASS 0 / 2,400 | PASS 0 / 2,400 | PASS 0 / 2,400 | **0 / 7,200** NEW4 runs (300 iterations x 8 processes per target), every iteration exactly one launcher (NEW3: 0 / 7,200) |
| B7 at vp level | 0 / 1,500 | 0 / 1,500 | 0 / 1,500 | NEW4 **0 / 4,500** graph iterations (mixed, cached, wide x 500 per target); NEW3 in the same jobs 0 / 4,500 |
| nested vp in vp (NEW4⊃NEW4, NEW4⊃NEW3, NEW3⊃NEW4) | PASS | PASS | PASS (new) | outer: miss, hit, then a miss after the inner input changes; inner: `NotUpdated(NestedTracking)`. Outer inputs identical to NEW3's (gnu: prior run and same-run slot; musl: same-run slot) |
| `vp run --dry-run` in a task | PASS | PASS | PASS (new) | inner reports `cache hit, nothing was run`; outer misses, then hits. Outer inputs identical to NEW3's |
| nested fspy-cli as a task | refused by design | refused by design | refused by design | identical: `already tracked by an outer fspy session`, rc 1, no CSV. Standalone: 33 accesses (x64 gnu), 32 (arm64), 27 (musl), exit 0 |
| seccomp unavailable | PASS | PASS | PASS | identical. Both denied runs `NotUpdated(TrackingIncomplete)`, no hit; then miss, hit. Message identical to NEW3 |
| smoke cache, real repo | PASS | PASS | PASS | identical on both builds: run 1 miss → cached; run 2 misses tsc once (`'dist' added in workspace root`); run 3 hits both; editing `src/counter.ts` misses both; run 5 hits both. 465 inputs per subtask on gnu, 463 on musl, for both builds (as NEW3) |

No FIX_REGRESSION, no NOTE lines (no failing race/B7 iteration) and no NEW4-vs-NEW3 output difference in any compared
message or input list.

## Messages (NEW4, identical to NEW3)
- A12: `✗ Failed to spawn process: underlying os error: Permission denied (os error 13)`.
- A8: `execv: Permission denied`, `tiny#build … ✗ (exit code: 1)`, `Cache miss: no previous cache entry found`.
- Seccomp unavailable: `→ Not cached: automatic file tracking couldn't record everything this task did: could not
  install seccomp filter for `<node>`: Operation not permitted (os error 1). Configure `input` and `output` manually to
  enable caching.`

## Evidence
`round2/results/new4/integ/full/` (`out-X64-gnu/`, `out-ARM64-gnu/`, `out-x64-musl/`: results.txt, run logs, message
files, env.txt, race logs tgz), smoke run in `integ/smoke-run/`. Summary scripts: `round2/scripts-new3-integ/{sum.sh,cmp.sh}`
(cmp.sh's "round-2 NEW2" column is the NEW3 run here). Judgement calls: `round2/decisions-new4-preview.md`.
