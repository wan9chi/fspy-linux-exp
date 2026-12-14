# NEW3 re-check — `vp run` integration (§4.5, A12, A8, B7 at vp level, unwritable TMPDIR, smoke cache), 2026-12-13 09:00–09:45Z

**Builds.** NEW3 preview `vite-plus@0.0.0-commit.92f0572ae9505054e5f2c79122dcc8cf4b00108b` (bridge registry; its panic
paths show vite-task checkout `fb9b87d`, i.e. NEW3 `fb9b87d8`). Reference: the round-2 NEW2 preview
`0.0.0-commit.30d9196d…` (vite-task `03fbfbf`), run side by side in the same jobs. fspy-cli NEW3 `fb9b87d8` and NEW2 `03fbfbff`.
Slot mapping in the logs (the round's harness convention): checks.sh slot `new2` = **NEW3**, slot `main` = **NEW2**,
F2 = fspy-cli NEW3, F1 = fspy-cli NEW2.

**Where.** Actions in wan9chi/fspy-linux-exp, workflow `integ-new3.yml` (scripts `integ/checks.sh` unchanged from round 2,
plus `integ3/extra.sh`), full run https://github.com/wan9chi/fspy-linux-exp/actions/runs/49092176046 (commit `c0eda0d`),
after smoke runs 49091212672 and 49091427335. Machines: **x64 gnu** ubuntu-24.04 (AMD EPYC 9V45, 4 vCPU, kernel
7.0.0-1020-azure, glibc 2.39, Node 24.22.3); **arm64 gnu** ubuntu-24.04-arm (Neoverse-N2, 7.0.0-1020-azure, glibc 2.39,
Node 24.23.0); **x64 musl** node:24-alpine `sha256:0b019592…c4c7de477c4` (Alpine 3.25, Node 24.24.0) under `docker run`
on an ubuntu-24.04 runner. The VM rows from round 2 (VM rwo gnu and musl) weren't rerun: rwo was off limits.

## Verdicts

| check | x64 gnu | arm64 gnu | x64 musl | NEW3 vs NEW2 |
|---|---|---|---|---|
| A12 noexec TMPDIR (D6) | PASS | PASS | PASS | identical. Fails at once (`SpawnError`, rc 1), not cached in two runs or after an input change. The exec-allowed TMPDIR then gives a miss followed by a hit. Message byte-identical to round-2 NEW2 and to NEW2 in the same run |
| A8 Landlock K1 task (D2) | PASS | PASS | PASS | identical. `execv: Permission denied`, `Failed({"exit_code":1})`, run 2 misses and fails again |
| §4.5 cold-start race | PASS 0 / 2,400 | PASS 0 / 2,400 | PASS 0 / 2,400 | NEW2: 0 / 2,400 over all machines; NEW3: **0 / 7,200** (300 iterations × 8 processes per target). Every iteration left exactly one launcher and no stray temp files |
| B7 at vp level | 0 / 1,500 | 0 / 1,500 | 0 / 1,500 | NEW3: **0 / 4,500** graph iterations (mixed, cached, wide × 500 per target). NEW2 in the same jobs: 0 / 4,500 (round 2: 0 / 1,500) |
| nested vp in vp (NEW3⊃NEW3, NEW3⊃NEW2, NEW2⊃NEW3) | PASS | PASS | not run (as round 2) | identical. Outer: miss, hit, then a miss after the inner input changes. Inner: `NotUpdated(NestedTracking)`. Outer inputs are the same for all 3 combos and the same as round-2 NEW2's |
| nested fspy-cli as a task | refused by design | refused by design | not run | identical: `already tracked by an outer fspy session`, rc 1, no CSV. Standalone: 33 accesses on x64, 32 on arm64, exit 0 |
| `vp run --dry-run` in a task | PASS | PASS | not run | identical. Inner run reports `cache hit, nothing was run`; outer misses, then hits. Outer inputs the same as round-2 NEW2's |
| seccomp unavailable | PASS | PASS | PASS | identical. Both denied runs: `NotUpdated(TrackingIncomplete)` and no hit. Then a miss followed by a hit. Message identical to round 2 (below) |
| odd paths | PASS (2 vp gaps) | PASS (2 vp gaps) | not run | identical. Spaces+non-ASCII, a non-UTF-8 repo path, a non-UTF-8 file name and a 3,801-byte accessed path all miss, then hit. fspy-cli NEW2 vs NEW3: 0 diff lines in all 5 cases. Same vp gaps as round 2 on both builds: vp drops the non-UTF-8 name from inputs, and a 1,008-byte repo root can't open the cache DB |
| unwritable TMPDIR | see below | same | skipped (root) | same behaviour; one message difference (below) |
| smoke cache, real repo | PASS | PASS | PASS | identical on both builds |

No FIX_REGRESSION. The only NEW3-vs-NEW2 output difference is the text of the unwritable-dir panic.

## D6 message (A12, NEW3; byte-identical to NEW2 on all three targets, ANSI and timings stripped)
```
$ node build.mjs
✗ Failed to spawn process: underlying os error: Permission denied (os error 13)
  [1] tiny#build: $ node build.mjs
      → Cache miss: no previous cache entry found
      ✗ Error: Failed to spawn process
        ↳ underlying os error: Permission denied (os error 13)
```
The noexec dir afterwards holds only the launcher (`fspy_preload_<hash>`, 0755) and `vt_client_napi_<hash>.node`, as
with NEW2. #1118's forked-child write leaves no `.tmp*` file behind.

## D2 message (A8, NEW3; identical to NEW2)
```
$ /home/runner/integ/w/bin/landlock-exec /usr:/lib:/etc:/bin -- /bin/echo hello
execv: Permission denied
  [1] tiny#build: $ /…/landlock-exec /usr:/lib:/etc:/bin -- /bin/echo hello ✗ (exit code: 1)
      → Cache miss: no previous cache entry found
```

## Seccomp-unavailable message (identical to round 2)
`→ Not cached: automatic file tracking couldn't record everything this task did: could not install seccomp filter for
`<node>`: Operation not permitted (os error 1). Configure `input` and `output` manually to enable caching.`

## Unwritable TMPDIR (F5 follow-up: does the fspy-cli panic show in vp?)
Three shapes, each run with NEW3 and NEW2, on x64 gnu and arm64 gnu. Afterwards a writable TMPDIR gives a miss, then a hit, in every case.

| shape | NEW3 | NEW2 |
|---|---|---|
| `TMPDIR` mode 0555 | clean task error before fspy runs: `✗ Failed to set up task communication: Permission denied (os error 13) at path "$TMPDIR/vt_socket_ipc_XXXX"`, `SpawnError`, rc 1, not cached (2 runs) | same |
| `$TMPDIR/vp_run-<uid>` 0555, empty | **vp panics** before fspy runs: `Vite+ panicked. This is a bug in Vite+, not your code.` … `panicked at …/crates/vt/src/napi_client.rs:27:14: materialize vt_client_napi: Custom { kind: PermissionDenied, error: PathError { path: "…/vp_run-1001/.tmpXXXX", … } }`, core dump, rc 134, no summary | same |
| `vp_run-<uid>` 0555, holding vp's napi artifact, launcher removed | **vp panics in fspy** (the fspy-cli panic, in vp): `Vite+ panicked. This is a bug in Vite+, not your code.` / `thread '<unnamed>' panicked at …/fb9b87d/crates/fspy/src/lib.rs:28:38:` / `Failed to initialize global spy: Os { code: 13, kind: PermissionDenied, message: "Permission denied" }` / `Please report this issue at: https://github.com/voidzero-dev/vite-plus/issues/new?template=bug_report.yml`, rc 134 | same panic, but the error names the file: `Failed to initialize global spy: Custom { kind: PermissionDenied, error: PathError { path: "…/vp_run-1001/.tmpXXXX", err: Os { code: 13, … } } }` |
| fspy-cli, `TMPDIR` 0555 | `panicked at crates/fspy/src/lib.rs:28:38: Failed to initialize global spy: Os { code: 13, kind: PermissionDenied, … }`, rc 134 | same |

So F5's panic does show up in `vp run`. It appears only once vp's own `vt_client_napi` materialization has succeeded, and
that step panics the same way first (`napi_client.rs:27`). **NEW3 difference:** #1118 writes the launcher in a forked
child, and the error now loses the temp-file path: a bare `Os { code: 13 }` instead of `PathError { path: … }`. That is
a small diagnostics regression for the F5/D6 follow-up and doesn't change behaviour. Skipped in the musl container
because root ignores mode bits.

## Smoke cache on a real repo
The create-vite 9.4.0 `vanilla-ts` template, vite aliased to `@voidzero-dev/vite-plus-core` at the preview, TypeScript
~7.0.2. The task is `build: tsc && vp build`, which runs as two subtasks. Same result on NEW3 and NEW2 on all three targets:
run 1 miss → both cached; run 2 misses tsc once with `'dist' added in workspace root` (tsc lists the root and vp build
created `dist/`); run 3 hits both; editing `src/counter.ts` misses both with `'src/counter.ts' modified`; run 5 hits
both. Each subtask records 465 inputs on both builds. PASS. Side note, the same on both builds and from vp or vite: the
inputs include `home/runner/…/index.html.* (missing)` entries, which are workspace-relative copies of absolute probe paths.

## Evidence
`round2/results/new3/integ/full/` (`out-X64-gnu/`, `out-ARM64-gnu/`, `out-x64-musl/`: results.txt, logs, message files,
race logs tgz), smoke runs in `integ/smoke-run/`, `integ/smoke-run2/`. Scripts used for the summary:
`round2/scripts-new3-integ/{sum.sh,cmp.sh}`. Judgement calls: `round2/decisions-new3-integ.md`.
