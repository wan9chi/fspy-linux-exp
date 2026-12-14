# E4 (Ubuntu 22.04, GA kernel 5.15.0-203-generic, glibc 2.35, aarch64): per-environment steps 1–2 (phase 1)

Machine: lima VM `r2-u2204` on the Mac (see `E4-env.md`). Agent: envs-vm, 2026-12-12 16:57–17:20Z.
Scripts: `scripts/` (copied into the VM as `~/r2/*.sh`, `~/r2/probe/*`). Raw output: `raw/E4-*`.

## Step 1 — fspy's own tests at NEW2 (03fbfbff): PASS

`source ~/r2/env.sh 22; cd ~/r2/src/new2; CARGO_TARGET_DIR=~/r2/target/new2` then (`scripts/fspy-tests.sh`):
1. `cargo test -p fspy -p fspy_client_unix -p fspy_e2e -p fspy_elf_loader -p fspy_elf_loader_test_launcher -p fspy_elf_loader_tests -p fspy_exec -p fspy_nostd -p fspy_nostd_alloc -p fspy_preload_linux -p fspy_shared -p fspy_shared_unix -p fspy_shm -p fspy_test_bin --no-fail-fast`
   (every `crates/fspy*` except the benchmark crates, which only build their static target on x86-64, and the
   Windows/macOS-only crates) → rc 0, **227 passed, 0 failed** (33 ignored).
2. `cargo test --release -p fspy_elf_loader_tests` (as CI) → rc 0, 11 passed, 0 failed.
3. `pnpm install --frozen-lockfile && pnpm --filter vite-task-tools rebuild --pending` (Node 22.24.0), then the same
   package list with `-- --ignored` → rc 0, **33 passed, 0 failed**: node_fs 27, node_sea 1, oxlint 3,
   proc_self_exe 1, exec_elf 1.

Per-binary counts: `raw/E4-step1-summary.txt`. Includes `altstack` (3), `proc_identity` (7), `own_seccomp`,
`static_executable` (15), `vfork_exec`, `shebang`, `nested`, `sigsys`. No failures, so no main/NEW1 reruns were needed.

## Step 2 (partial) — B6, B4, PR_SET_MM_MAP, D6, K1

Command: `bash ~/r2/probe/step2.sh` (`scripts/step2.sh`), Node 24.24.0, `TMPDIR=~/r2/tmp` (ext4). Full log:
`raw/E4-step2.log`. Modes: untracked / main / NEW1 / NEW2 (`~/r2/bin/fspy-cli-<m> -o /dev/null <abs program>`).

### B6 C repro (`findings/B6-freed-altstack.c`, `gcc -O2 -pthread`), 3 runs each — PASS
| mode | result |
|---|---|
| untracked | `ok` rc 0 ×3 |
| main | `ok`, exit 0 ×3 |
| NEW1 | **SIGSEGV** ×3 (expected: the bug) |
| NEW2 | `ok`, exit 0 ×3 |

B6b variant (`scripts/B6b-freed-altstack-trap.c`: an explicit `open` after the free, written for E2's old glibc):
untracked/main ok ×3, NEW1 SIGSEGV ×3, NEW2 ok ×3 (`raw/E4-step2-extra.log`).

### B4: traced observer (`scripts/observe.sh` run by a traced `/bin/sh` on its child `/usr/bin/sleep 5`) — PASS
| check on the child | untracked | main | NEW1 | NEW2 |
|---|---|---|---|---|
| `readlink /proc/<pid>/exe` | `/usr/bin/sleep` | `/usr/bin/sleep` | `…/vp_run-501/fspy_preload_d449…` | `/usr/bin/sleep` |
| `comm` / `stat` field 2 / `ps -o comm` | `sleep` | `sleep` | `fspy_preload_d4` | `sleep` |
| `cmdline` | `/usr/bin/sleep 5` | same | same | same |
| `pgrep -x sleep` | found | found | missing | found |
| `pidof sleep` | found | found | found | found |
| `pidof /usr/bin/sleep` | found | found | missing | found |
| `killall -0 sleep` / `killall -0 /usr/bin/sleep` | match / match | match / match | no match / no match | match / match |
| `FSPY_LAUNCH=` entries in the child's `environ` | 0 | 0 | 1 | 0 |

### B4: untracked observer of a traced `sleep 3` (D1 residual, accepted)
main: exe `/usr/bin/sleep`, comm `sleep`. NEW1: exe launcher, comm `fspy_preload_d4`. NEW2: exe
`…/vp_run-501/fspy_preload_2347…` (launcher, the accepted D1 residual), comm `sleep`, cmdline `/usr/bin/sleep 3`.
(`raw/E4-untracked-obs.log`; the first attempt in `E4-step2.log` read the wrong pid — the bash subshell — and was
rerun with the fixed script.)

### B4: `PR_SET_MM_MAP` with the launcher's values on 5.15 — SUCCEEDS
- Node child sets `process.title = "my-title"`; its traced Node parent reads `/proc/<child>/cmdline`
  (`scripts/title.mjs`): untracked `"my-title"`, main `"my-title"`, NEW1 the original argv (`node -e …`) and exe =
  launcher, **NEW2 `"my-title"`, exe = `…/node-v24/bin/node`**, comm `my-title`. The cmdline follows process.title
  only if the kernel accepted the launcher's arg_start/arg_end, so PR_SET_MM_MAP succeeded.
- `strace -f -e trace=prctl fspy-cli-new2 -o /dev/null /usr/bin/true`: `prctl(PR_SET_NAME, "true") = 0`,
  `prctl(PR_SET_MM, PR_SET_MM_MAP, 0x…, 0x68, 0) = 0`. A Node child that execs `/usr/bin/true`: two
  `PR_SET_MM_MAP … = 0` (one per exec, root and nested), `PR_SET_NAME "node"` and `"true"` = 0.
- ps-list 9 (b4pslist, `scripts/find.mjs`): untracked / main / **NEW2 "found the started process by name"**; NEW1 "not
  found by name: fspy_preload_d449…".

### D6: `TMPDIR` on a `noexec` tmpfs (`mount -t tmpfs -o noexec,nosuid,nodev tmpfs /mnt/r2noexec`)
`TMPDIR=/mnt/r2noexec fspy-cli-<m> -o OUT.csv /bin/echo hello`:
- main: ld.so `cannot be preloaded (failed to map segment from shared object): ignored`, prints `hello`, exit 0,
  2 accesses recorded (runs untracked, as D6 describes).
- NEW1 and NEW2: `Error: underlying os error: Permission denied (os error 13)`, fspy-cli rc 1, no CSV written.
  Fails visibly with an error, no hang or crash — as D6 expects for today's NEW2 (the "nothing cached" half needs
  `vp run`, not part of this phase).

### K1: Landlock exec restriction (`findings/B5-landlock-exec.c`); Landlock is in the LSM list on 5.15
`landlock-exec /usr:/lib:/etc -- /usr/bin/echo hello`:
untracked `hello` rc 0; main ld.so `cannot be preloaded … ignored` + `hello`, exit 0; NEW1 and NEW2
`execv: Permission denied`, exit 1 — fails closed with an error, same as round 1 (D2).

Landlock ABI check (`scripts/landlock-abi.c`): ABI version 1.

## Phase-2 readiness
`~/r2/harness2` (copy of public/harness2 at 8e01eee) with EXP=~/r2: `setup-machine.sh e4` ran (SKIP_BUILD, binaries
pre-placed + `~/r2/bin/BUILDS.txt`): Node 20.20.2/22.24.0/24.24.0/26.15.0, Bun 1.4.5, corepack shims, python3-yaml,
Playwright system deps (`npx playwright install-deps`, rc 0).

## Verdict
E4 step 1 and the step-2 items run here pass: NEW2 fixes B6 and B4 on 5.15, `PR_SET_MM_MAP` with the launcher's
values succeeds, D6/K1 behave as the accepted decisions describe. Not run here yet (phase 2): Gate A A1/A4/A6/A9,
§4.1/§4.2 probe suite, §4.6 matrix, real cases.
