# gateB-x86: m-chromium-sandbox FAIL on x86-64 is a harness false positive (not an fspy gap)

**Verdict: not a tracker failure.** The Gate B suite's `m-chromium-sandbox` failed under NEW2 (and NEW1, pr13–pr15) on the
x86-64 Actions runner in run 49011743406 because two strace reference runs saw `stat()` of three `mime.cache` paths that no
fspy CSV had. Every one of those calls was refused by Chromium's own seccomp filter with `EPERM` (RET_ERRNO, no SIGSYS), so it
never reached the filesystem; the call is also timing-dependent and, in fspy runs without strace, never happens. When it does
happen under fspy (fspy-cli-new2 run under strace), fspy traps it and records all three paths, 4/4. The suite's strace
normaliser drops calls the program's own filter refuses only when they are trapped (`--- SIGSYS` right after the call), not
when the filter returns an errno.

## Where

GitHub Actions `ubuntu-24.04`, AMD EPYC 7763, kernel 7.0.0-1020-azure, glibc 2.39, Playwright Chromium 1243 (chrome-linux64),
playwright-core 1.63.0, Node 24.22.3. Not seen on arm64 (Actions Neoverse N2 and the VM): no strace run there makes these calls.

## Evidence (`round2/results/gateB/x86-64-gha/chromium-debug/`)

- The missing paths (normalised): `stat $HOME/.local/share/mime/mime.cache`, `stat /usr/local/share/mime/mime.cache`,
  `stat /usr/share/mime/mime.cache`.
- Over three Actions runs (49011743406, 49021038436, 49023652925): the suite's strace runs saw them in 8/10 runs; fspy CSVs had
  them in 0 of 33 runs without strace (new2 0/9, new1 0/9, pr13/pr14/pr15 0/5 each; main 0/12, which fails this probe anyway).
  The probe fails only when *every* strace run of a pass saw the path, so it failed in 3 passes and passed in 2
  (`run-*/main|perpr/results.jsonl`).
- Every observed result is `-1 EPERM`: `run-49023652925/suite-strace-logs.tgz` (suite strace runs), `excerpt-untracked-1.txt`.
  The caller is a `ThreadPoolForeg` thread of a sandboxed Chromium process in its own PID namespace (`gettid() = 6`).
  ENOENT would be expected if it were the namespace sandbox's chroot; EPERM is Chromium's seccomp policy.
- fspy under strace (`excerpt-new2-1.txt`, `new2-1.csv`, `summary.txt`): each `stat` is first trapped by fspy's filter
  (`--- SIGSYS {si_code=SYS_SECCOMP, si_errno=21328, si_syscall=__NR_stat}`; RET_TRAP outranks Chromium's RET_ERRNO), fspy's
  handler re-issues it, Chromium's filter answers `-1 EPERM`, and the CSV has `Read` rows for all three `mime.cache` paths.
  4/4 runs: `strace_mime=7 csv_mime=3`.

## Repro

Public `wan9chi/fspy-linux-exp`: `gh workflow run gateb-x86.yml -f runners='["ubuntu-24.04"]' -f only=m-chromium-sandbox
-f perpr=none-x -f keep=1 -f extra=chromium-mime.sh`. The script `gateb/debug/chromium-mime.sh` runs the probe's Playwright
script 4x untracked under `strace -f`, then 4x as `strace -f fspy-cli-new2 -o new2.csv node chromium-sbx.mjs CHROME
file://page.html`, and prints, per run, how many strace lines and CSV rows name `mime/mime.cache`.

## Suggested harness fix (not applied; the suite belongs to the gateB agent)

In `lib/fsnorm.py`, also drop calls refused by the program's own filter with an errno: trace `seccomp` and `prctl` too, mark
a pid as filtered once it installs a filter (and its later children/threads), and drop that pid's tracked calls that return
`EPERM` (or `EACCES`) like the SIGSYS case. Without it, x86-64 runs of `m-chromium-sandbox` fail intermittently on this
EPERM'd mime lookup in other environments too (§6).
