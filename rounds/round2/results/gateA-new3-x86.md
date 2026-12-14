# Gate A on x86-64 GHA: NEW3 re-check

- **Builds:** NEW3 = fb9b87d83d2c9b07dfba21b544e47ce1a172a232. Reference NEW2 = 03fbfbff. Also NEW1 and main.
- **Runner and workflow:** GHA `ubuntu-24.04` (x86-64) in wan9chi/fspy-linux-exp, workflow `gatea-new3.yml`, scripts in `gatea/`. E5 used `ubuntu-24.04-arm`.
- **Same-job pairing:** every item ran NEW3 and NEW2 in the same job.
- **Evidence:** in `round2/results/gateA-new3-x86/<item>/`. A failed attempt is kept in `a3a7-attempt2-argparse/`.
- **Harness mapping for A3 and A7:** `harness2` label `new2` = NEW3 binary, label `new1` = NEW2 binary.
- **CPU varies by job:** the x86 pool mixes hardware.

| item | run / job | CPU |
|---|---|---|
| A1, A8, A9, A11, A12 | 49088945075 `small` | Intel Xeon Platinum 8370C, Azure 7.0.0-1020, AT_MINSIGSTKSZ 3632 |
| A4 | 49088945075 `a4` | Intel Xeon Platinum 8573C, AT_MINSIGSTKSZ 3632 |
| A3 | 49089825447 `a3` | AMD EPYC 9V74 |
| A7 | 49089825447 `a7` | Intel Xeon Platinum 8573C |
| E5 | 49088945075 `e5` | Neoverse-N2, AT_MINSIGSTKSZ 4720 |

## Per-item verdicts

| item | command | NEW3 | NEW2 | other modes | verdict |
|---|---|---|---|---|---|
| A1 B6 freed-altstack C repro | `gatea/a1.sh` (MODES `new3 new2 main new1`) | ok 3/3 | ok 3/3 | main ok 3/3, NEW1 SIGSEGV 3/3, untracked ok | PASS, = NEW2 |
| A4 Jest + Next 16.4.6 SWC | `gatea/a4.sh` (N3=20) | ok 20/20 | ok 3/3 | untracked 3/3, main 1/1, NEW1 SIGSEGV 2/2 | PASS, = NEW2 |
| A4 Jest + Next 15.5.29 | `gatea/a4.sh` | ok 20/20 | ok 3/3 | untracked 3/3, main 1/1, NEW1 SIGSEGV 2/2 | PASS, = NEW2 |
| A4 `next build` (16.4.6) | `gatea/a4.sh` | exit 0 3/3, 15.8 s each | exit 0, 15.8 s | untracked 15.7 s; NEW1 SIGSEGV | PASS, = NEW2 |
| A3 boardsesh c1-typecheck | `gatea/harness-case.sh boardsesh__boardsesh c1-typecheck new2_1,untracked_1,new2_2,new1_1,new2_3` | rc 0 3/3: wall 201 / 127 / 135 s, peak tree RSS 10.16 / 8.84 / 10.46 GiB, 733k / 670k / 672k accesses | rc 0, 133 s, 10.02 GiB, 690k accesses | untracked rc 0, 129 s, 9.0 GiB | PASS, = NEW2. **No OOM**: no `Killed`, no timeout, 0 leftovers. 14 GiB available on the 16 GiB runner. NEW3 run 1 was slow (201 s) but runs 2 and 3 were not. |
| A7 palot c2-test | `gatea/harness-case.sh ItsWendell__palot c2-test new2_1,untracked_1,new2_2,new1_1,new2_3` | rc 0 3/3: 638 test files passed, 2 skipped; 6244 tests passed, 8 skipped; linux-install-lifecycle 12/12; wall 370 / 362 / 352 s | the same; 361 s | untracked the same; 329 s | PASS, = NEW2 |
| A8 Landlock K1 | `gatea/a8.sh` | `execv: Permission denied`, child exit 1, cli rc 0, about 0.01 s, 11 CSV rows | identical | main runs untracked, with an ld.so preload warning | KNOWN, = NEW2 |
| A11 i386 | `gatea/a11.sh` | `Exec format error`, 126 | identical | main `Bad system call (core dumped)`, 159 | KNOWN, = NEW2 |
| A12 noexec TMPDIR | `gatea/a12.sh` (tmpfs at `/mnt/gatea-nx`) | `Error: underlying os error: Permission denied (os error 13)`, cli rc 1, immediate. The same for /bin/true and for node. | identical | main: `ERROR: ld.so: object '/mnt/gatea-nx/vp_run-1001/fspy_preload_<hash>.dylib' from LD_PRELOAD cannot be preloaded (failed to map segment from shared object): ignored.` and the program runs untracked | KNOWN, = NEW2. **The message did not change with #1118.** With an exec-allowed TMPDIR, all modes are tracked: NEW3 5/56 rows, NEW2 5/56, main 2/19. The noexec dir still holds `fspy_preload_<hash>` launcher files written by the new builds. |
| A9 owntrap | `gatea/a9.sh` | identical to untracked | identical | | PASS |
| A9 TSYNC | `gatea/a9.sh` | −1 EINVAL, by design | identical | main 0 | KNOWN, = NEW2 |
| A9 Firefox | `gatea/a9.sh` | CONTENT | CONTENT | | PASS |
| A9 Chrome 1259 and headless shell, sandbox on and off | `gatea/a9.sh` | CONTENT, all 4 | CONTENT, all 4 | main fails with the sandbox on | PASS, = NEW2 |
| A9 /proc/self/exe | `gatea/a9.sh` | 15/16 forms give the program; `readlinkat(O_NOFOLLOW fd, "")` gives the launcher. reexec ok 5/5; eloop ELOOP. | identical | | = NEW2 (the known launcher form) |
| A9 dotnet 8.0.34, PyInstaller, AppImage (offset 944632, and extract-and-run), execstack, comm | `gatea/a9.sh` | ok | ok | | PASS |
| A9 500-spawn maps (before → after) | `gatea/a9.sh` | main thread 40→40, thread 46→46 | 40→40, 44→44 | untracked 24→24 / 28→28; main 35→35 | PASS. No growth. The thread variant has 2 more maps under NEW3. |
| E5 A1 on arm | `gatea/e5.sh` | ok 3/3 | ok 3/3 | NEW1 SIGSEGV 3/3 | PASS, = NEW2 |
| E5 A4 Jest 16 on arm | `gatea/e5.sh` (N3=10) | ok 10/10 | ok 3/3 | untracked 3/3, main 1/1, NEW1 SIGSEGV 3/3 | PASS, = NEW2 |

## NEW3 vs NEW2

- No item changed outcome. Every NEW3 result equals NEW2's.
- The A12 noexec message and the A8 Landlock message are byte-identical to NEW2's.
- Small differences, all within noise:
  - A9 spawn500 thread variant: 46 maps vs 44, flat across the 500 spawns.
  - A3 run 1 was slow: 201 s, against 127–135 s for the other NEW3 and NEW2 runs and 129 s untracked. It is a single outlier.
  - A3 NEW3 run 1 recorded 733k accesses vs about 670k for the other runs. It follows the same pattern as round 2's run-to-run variation.

## Harness notes

- **First A3/A7 attempt (49088945075):** failed in about 10 s. A literal glob was passed to upload-artifact.
- **Second attempt (49089535311):** failed with `lane.py: error: unrecognized arguments`. The runner's Python 3.12 argparse leaves the `rest` positional empty when options sit between the subcommand and the positionals. Fixed in c2857a3 by passing options before the subcommand.
- **`classes: [NO_RUN]` in A3 and A7:** an artifact of the numbered run labels (`untracked_1`, …). `analyze.classify` looks up the key `untracked`. The verdicts above come from rc, test output and RSS, not from the classifier.
