# E1: the first traced spawn fails with ETXTBSY while other threads spawn (new backend only)

Found by: preview agent, 2026-12-12 ~17:00Z. Status: reproduced 3 times on NEW2 and once on NEW1; main does not fail.

## Where it showed up
The vite-plus preview CI on PR 3113 head `30d9196d` (all vite-task crates pinned to NEW2), job
`Test (namespace-profile-linux-x64-default, x86_64-unknown-linux-gnu)`
(https://github.com/voidzero-dev/vite-plus/actions/runs/48999935088/job/150714068203):

```
test tests::run_command_with_fspy_tests::test_run_command_with_fspy ... FAILED
Should run command successfully, but got error: Err(Anyhow(underlying os error: Text file busy (os error 26)))
test result: FAILED. 23 passed; 1 failed
```
The `vp_command` tests run in parallel threads of one process; other tests spawn `node`/`npm` at the same time as the
first fspy-traced spawn. The same job passed on the previous head (NEW1, run 48847596113), which fits a race.
Log copy: `round2/logs/preview/fail-linux-x64-test.log`.

## Mechanism (from source at 03fbfbff)
- `fspy::SPY_IMPL` (LazyLock) runs `SpyImpl::init` on the first traced spawn. It materializes the launcher with
  `vt_materialized_artifact::Materialize::at`: `tempfile_in(dir)` (open for writing, O_CLOEXEC), `write_all` (~700 KB),
  `persist_noclobber` (link + unlink), then drops the fd. Then the spawn execs that file.
- If another thread forks or `posix_spawn`s while the temp file is open, the child inherits the writable fd until its
  own exec. If the traced spawn's `execve` of the launcher happens while any such child still holds it, the kernel
  returns ETXTBSY. (Same class as golang/go#22315.)
- main's backend materializes an LD_PRELOAD library instead; mmap of a file with a writer is allowed, so main can't hit
  this. Only the first spawn after a fresh materialization is exposed (new launcher hash = every new vite-plus version,
  or a cleaned `$TMPDIR`); once the file exists, `at` takes the stat fast path.

## Repro (VM `rwo`, aarch64, kernel 7.0.0-48-generic)
Source: `round2/results/preview/repro/etxtbsy.rs` (NEW1/NEW2 API) and `etxtbsy-main.rs` (main API), driver `run.sh`.
The example starts N threads that loop `std::process::Command::new("/bin/true").status()`, waits 5 ms, then does one
`fspy::Command::new("/bin/true").spawn()`. `run.sh BIN spawn 4 N` uses a fresh `TMPDIR` per iteration so the launcher
is always materialized. Built as an extra example in scratch copies of each commit's source on the VM
(`~/exp/r2/tmp/preview/src*`, `cargo build --release -p fspy --example etxtbsy`), not in the vite-task repo.

| build | threads | iterations | ETXTBSY |
|---|---|---|---|
| NEW2 03fbfbff | 4 | 50 | 6 |
| NEW2 03fbfbff | 4 | 100 | 6 |
| NEW2 03fbfbff | 4 | 100 | 3 |
| NEW2 03fbfbff | 1 | 100 | 0 |
| NEW2, launcher already on disk | 4 | 100 | 0 |
| NEW1 e6699521 | 4 | 100 | 9 |
| main 1e28c757 | 4 | 100 | 0 |

Error as returned by `spawn`: `OsSpawn(Os { code: 26, kind: ExecutableFileBusy, message: "Text file busy" })`.
A `fork` mode (children that sleep 20 ms before `_exit`) gave 0/20; the realistic trigger is ordinary concurrent spawns.

## Impact
`vp run` starts tasks concurrently, so the first traced task after a vite-plus upgrade (or after `$TMPDIR` is cleared)
can fail to spawn when other tasks or tools spawn at the same moment. The failure is visible (spawn error), not silent,
and a rerun succeeds because the launcher then exists. Not introduced by NEW2 (NEW1 has it); a regression of the new
backend vs main. Whether this counts as a criterion-2 BREAK is for the supervisor.

## Possible fixes (not tried; no vite-task changes in this round)
Retry `execve` on ETXTBSY with a short backoff, or materialize the launcher under a lock that also
blocks concurrent spawns in the process, or exec the launcher via a sealed memfd / `O_PATH` copy that no writer holds.

## NEW3 (fb9b87d8, #1118) — B7 verdict: FIXED (added by musl-stack, 2026-12-13 ~08:55Z)
Repro `etxtbsy spawn 4` (4 spawning threads, fresh `TMPDIR` per iteration; driver `round2/musl-stack/b7-run.sh`):

| machine | NEW2 (control) | NEW3 |
|---|---|---|
| VM rwo aarch64, glibc (2×150 iterations, interleaved) | 30/300 ETXTBSY | **0/300** |
| GitHub ubuntu-24.04 x86-64, EPYC 7763 (run 49088735615) | 41/300 ETXTBSY | **0/300** |

No other errors in any run. Evidence: `round2/results/musl-stack/new3/vm/new3-vm-b7.log` and
`round2/results/musl-stack/new3/gha-b7-x64/b7.txt`.
