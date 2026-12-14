# integ — `vp run` integration with the preview build (vite-task NEW2), 2026-12-12 17:25–19:22Z

Builds: preview `vite-plus@0.0.0-commit.30d9196d72264e125a9e0c0f9ae45c9e80fc9f09` (bridge registry; every vite-task
crate at NEW2 `03fbfbff`) vs released `vite-plus@1.10.0` (npm latest, 2026-12-09; vite-task `ddfa02ff`, LD_PRELOAD
backend). Scripts: `public/integ/` in wan9chi/fspy-linux-exp (commit `88b2de4`), workflow `integ.yml`, run
https://github.com/wan9chi/fspy-linux-exp/actions/runs/49004878755. VM wrappers: `scripts/`.

Machines: **VM** = lima `rwo`, arm64, Ubuntu 26.04, kernel 7.0.0-48, glibc 2.43, CPUs 6-7 only (load 8–15 from other
lanes). **VM musl** = node:24-alpine `sha256:0b019592717d952c939500c73f855a8441f7b6d0b9ad4b4cdcaf086c7de477c4`
(Alpine 3.25) under rootless nerdctl on the VM. **GHA x64** = ubuntu-24.04 runner (Xeon 6975P-C, 4 vCPU,
7.0.0-1018-aws, glibc 2.39). **GHA x64 musl** = the same image via `docker run` on an ubuntu-24.04 runner
(7.0.0-1020-azure). **GHA arm** = ubuntu-24.04-arm (Neoverse-N2, 4 vCPU, 7.0.0-1020-azure, glibc 2.39).

| check | target / machine | outcome | pass/fail |
|---|---|---|---|
| A10 cached task, miss then hit | arm64 gnu / VM | miss → cached, then hit; no tracking-incomplete text | PASS |
| A10 | arm64 musl / VM container | same | PASS |
| A10 | x64 gnu / GHA x64 | same | PASS |
| A10 | x64 musl / GHA container | same | PASS |
| A10 | arm64 gnu / GHA arm (2nd machine) | same | PASS |
| A12 noexec TMPDIR (D6) | arm64 gnu / VM | fails at once: `Failed to spawn process: underlying os error: Permission denied (os error 13)`, exit 1; not cached (also after an input change); exec TMPDIR then miss, then hit. main: untracked + cached + false hit after input change | PASS |
| A12 | arm64 musl / VM container | same for new2; main (musl) tracks without preload, no false hit | PASS |
| A12 | x64 gnu / GHA x64 | same as VM; main false hit | PASS |
| A12 | x64 musl / GHA container | same as VM musl | PASS |
| A12 | arm64 gnu / GHA arm | same as VM; main false hit | PASS |
| A8 Landlock K1 as a task (D2) | arm64 gnu / VM | task fails `execv: Permission denied`, exit 1, ~80 ms; not cached (run 2 misses and fails). main: untracked, cached | PASS |
| A8 | arm64 musl / VM container | same | PASS |
| A8 | x64 gnu / GHA x64 | same | PASS |
| A8 | x64 musl / GHA container | same | PASS |
| A8 | arm64 gnu / GHA arm | same | PASS |
| §4.5 cold-start race (8 × vp run, no launcher) | arm64 gnu / VM | 0 failed of 160 runs (20 it.) + 0 of 1,600 (200 it.); always exactly one launcher | PASS |
| §4.5 cold-start race | arm64 musl / VM container; x64 gnu, x64 musl, arm64 gnu / GHA | 0 failed of 160 each; one launcher | PASS |
| §4.5 nested: fspy-cli under vp | arm64 gnu / VM, x64 gnu, arm64 gnu / GHA | refused by design (`already tracked by an outer fspy session`, same on main) — not a failure | n/a (by design) |
| §4.5 nested: vp in vp (new2⊃new2, new2⊃main, main⊃new2) | arm64 gnu / VM, x64 gnu, arm64 gnu / GHA | outer miss → hit → miss after inner input change; inner `NestedTracking`; outer inputs identical across combos and equal to fspy-cli NEW2 standalone (modulo vp's normalisation) | PASS |
| §4.5 nested: `vp run --dry-run` in a task | same | succeeds, reports inner cache hit; outer caches with the dry run's reads | PASS |
| §4.5 seccomp unavailable | all five | task runs, `NotUpdated(TrackingIncomplete)` "could not install seccomp filter … Operation not permitted (os error 1)", next run not a hit; without the filter miss then hit | PASS |
| §4.5 long/odd paths | arm64 gnu / VM, x64 gnu, arm64 gnu / GHA | spaces+non-ASCII, non-UTF-8 repo path, non-UTF-8 file name, 3.8 KB accessed path: miss → hit; NEW1 = NEW2 fspy-cli; vp inputs = NEW1 reads except the non-UTF-8 name (vp drops it, main too). ~1 KB repo root: vp can't open its cache DB (main too) | PASS (2 vp-level gaps, same on main) |
| B7 at vp run level | all five, 3 graph variants × 100 | new2 0 / 1,500 iterations, main 0 / 1,500; no ETXTBSY or spawn error | not reproduced |

## D6 message (A12, new2, identical on all five)
```
$ node build.mjs
✗ Failed to spawn process: underlying os error: Permission denied (os error 13)
  [1] tiny#build: $ node build.mjs
      → Cache miss: no previous cache entry found
      ✗ Error: Failed to spawn process
        ↳ underlying os error: Permission denied (os error 13)
```

## D2 message (A8, new2, identical on all five)
```
$ /…/landlock-exec /usr:/lib:/etc:/bin -- /bin/echo hello
execv: Permission denied
  [1] tiny#build: $ /…/landlock-exec /usr:/lib:/etc:/bin -- /bin/echo hello ✗ (exit code: 1)
      → Cache miss: no previous cache entry found
```

## B7 rates
0 / 1,500 for new2 and 0 / 1,500 for main (fresh TMPDIR each iteration; `mixed`, `cached`, `wide` graphs), plus 0
failures in 2,400 cold-start race runs. Structural reason: vt's scheduler runs every task future on one thread and the
launcher is materialized synchronously inside the first traced spawn, so `vp run` itself never forks during the window.
E1 stays an in-process multi-threaded-embedder issue (vite-plus `vp_command` tests; possibly `vp create`). No section
added to E1.

## Notable side results (comparisons, not judged)
- Released vp on glibc with a noexec TMPDIR (and under the K1 Landlock rule) runs the task untracked behind ld.so's
  preload warning **and caches it**; on the VM and both Actions glibc machines an input change after that still hits
  (false hit). NEW2 fails closed instead.
- vp (both builds) drops non-UTF-8 file names from inputs and can't run under a repo root of ~1 KB (sqlite open fails).

Files: `A10.md`, `A12.md`, `A8.md`, `4.5-integration.md`, `B7.md`; evidence `vm/`, `gha-x64-gnu/`, `gha-arm64-gnu/`,
`gha-x64-musl/`; judgement calls `round2/decisions-integ.md`.
