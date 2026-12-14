# E2 (Rocky Linux 8.10, kernel 4.18.0-553.197.1 rebuilt with 4K pages, glibc 2.28, aarch64): steps 1–2 (phase 1)

Machine: lima VM `r2-rocky8` (see `E2-env.md`, including why the kernel is a 4K rebuild of Rocky's own source).
Cross-check **E2-64K**: the unmodified image on its genuine 64K-page `4.18.0-553.el8_10` kernel under qemu TCG
(inside r2-u2204), with the binaries/tests built on r2-rocky8. Agent: envs-vm, 2026-12-12 17:44–18:10Z.
Scripts `scripts/`, raw output `raw/E2-*`.

## Step 1 — fspy's own tests at NEW2 (03fbfbff): PASS (one crate can't be built on EL8)

`source ~/r2/env.sh 22; cd ~/r2/src/new2; CARGO_TARGET_DIR=~/r2/target/new2`, `scripts/fspy-tests.sh`:
1. All fspy* crates (same list as E4): **build failure in `fspy_elf_loader_tests`' build script**, environmental:
   it compiles C fixtures with `-static` and `-static-pie`; EL8 needed `glibc-static` (installed), and then
   `-static-pie` fails with `/usr/bin/ld: cannot find rcrt1.o` — RHEL 8's glibc 2.28 is built without static-pie
   support (no `rcrt1.o` in any EL8 package). Not an fspy failure; the crate can't be built on EL8 at all
   (`raw/E2-step1-summary.txt`, tail).
2. Same list without `fspy_elf_loader_tests` (`EXCLUDE=fspy_elf_loader_tests`) → rc 0, **216 passed, 0 failed**
   (= E4's 227 minus that crate's 11).
3. `pnpm install --frozen-lockfile && pnpm --filter vite-task-tools rebuild --pending` (Node 22.24.0, worked on
   glibc 2.28), then `-- --ignored` → rc 0, **33 passed, 0 failed** (node_fs 27, node_sea 1, oxlint 3,
   proc_self_exe 1, plus the elf-loader one not built).

**E2-64K (genuine 64K kernel, TCG):** the 30 test executables from (2), copied with the source tree at the same
absolute paths and run with `CARGO_MANIFEST_DIR` (`scripts/tcg64k-tests.sh`): 28 pass (200 tests); `static_executable`
first failed 15/15 only because `CARGO_TARGET_TMPDIR` wasn't copied — rerun with it: **15/15 pass**
(`raw/E2-tcg64k-static-rerun.log`); `fspy_nostd` `no_global_alloc` fails because it runs `rustc` at test time and the
guest has no toolchain (environmental). So **215/215 runnable tests pass on the 64K kernel**, including altstack,
proc_identity, own_seccomp, vfork_exec, shebang, nested.

No NEW2 failure on either kernel, so no main/NEW1 reruns and no findings file.

## Step 2 (partial)
`bash ~/r2/probe/step2.sh` + `scripts/step2-extra.sh` (Node 24.24.0, `TMPDIR=~/r2/tmp` on xfs, SELinux enforcing).
Logs: `raw/E2-step2.log`, `raw/E2-step2-extra.log`; E2-64K: `raw/E2-tcg64k-smoke.log`, `raw/E2-tcg64k-mmmap.log`.

### B6
| repro | untracked | main | NEW1 | NEW2 | E2-64K NEW1 / NEW2 |
|---|---|---|---|---|---|
| `findings/B6-freed-altstack.c` ×3 | ok | ok | **ok ×3** | ok ×3 | ok / ok |
| `scripts/B6b-freed-altstack-trap.c` ×3 | ok | ok | **SIGSEGV ×3** | ok ×3 | SIGSEGV ×3 / ok ×3 |

The original repro relies on glibc's thread exit making a trapped syscall (`rt_sigprocmask`); glibc 2.28 doesn't, so it
doesn't fire on EL8 even under NEW1. B6b makes the trapped call itself (an `open` after freeing the stack without
`SS_DISABLE`): NEW1 crashes, NEW2 passes, on both the 4K and the genuine 64K 4.18 kernel. **PASS**: #1106 holds on
4.18's signal delivery. (Same B6b result on E4.)

### B4: traced observer (`scripts/observe.sh`) — PASS
| check on the child `sleep` | untracked | main | NEW1 | NEW2 (4K and 64K) |
|---|---|---|---|---|
| `exe` | `/usr/bin/sleep` | same | launcher `…/fspy_preload_d449…` | `/usr/bin/sleep` |
| `comm` / stat 2 / `ps -o comm` | `sleep` | `sleep` | `fspy_preload_d4` | `sleep` |
| `pgrep -x sleep` | found | found | missing | found |
| `pidof sleep` / `pidof /usr/bin/sleep` | found / found | found / found | found / found (procps-ng pidof also matches argv) | found / found |
| `killall -0 sleep` / `/usr/bin/sleep` | match / match | match / match | no match / no match | match / match |
| `FSPY_LAUNCH=` in child environ | 0 | 0 | 1 | 0 |

### B4: untracked observer (D1 residual, accepted)
NEW2: exe = launcher `…/vp_run-501/fspy_preload_2347…`, comm `sleep`, cmdline `/usr/bin/sleep 3` (4K and 64K alike).
main: `/usr/bin/sleep`. NEW1: launcher + `fspy_preload_d4`.

### B4: `PR_SET_MM_MAP` with the launcher's values on 4.18 — SUCCEEDS (4K and genuine 64K)
- `process.title` → `/proc/<child>/cmdline` read by a traced Node parent (`scripts/title.mjs`): untracked/main
  `"my-title"`; NEW1 original argv + exe = launcher; **NEW2 `"my-title"`, exe = node** — on r2-rocky8 and on E2-64K.
- `strace -f -e trace=prctl fspy-cli-new2 -o /dev/null /usr/bin/true`: `prctl(PR_SET_NAME, "true") = 0`,
  `prctl(PR_SET_MM, PR_SET_MM_MAP, 0x…, 0x68, 0) = 0` (r2-rocky8 and E2-64K). Node child exec'ing `/usr/bin/true`:
  two `PR_SET_MM_MAP … = 0`. So 4.18's stricter validation (`start_data < end_data`, `brk` above `end_data`) accepts
  the launcher's values.
- ps-list 9 (`scripts/find.mjs`): untracked / main / **NEW2 found the started process by name**; NEW1 not found
  (`fspy_preload_d449…`).

### D6: noexec `TMPDIR` (`tmpfs -o noexec,nosuid,nodev`)
main: ld.so `cannot be preloaded (failed to map segment…): ignored`, `hello`, exit 0, 2 accesses (untracked run).
NEW1 / NEW2: `Error: underlying os error: Permission denied (os error 13)`, fspy-cli rc 1, no CSV. Same as E4: fails
visibly, no hang/crash (D6 as accepted).

### K1: Landlock — not applicable on E2
Kernel has no Landlock (`landlock_create_ruleset` → ENOSYS, not in the LSM list; `linux/landlock.h` absent from EL8's
kernel-headers, so `B5-landlock-exec.c` doesn't compile). K1 cannot occur on RHEL 8. (On E4, Landlock ABI 1: K1
reproduces as in round 1.)

## Verdict
E2 steps 1 and the step-2 items here pass on both the 4K rebuild and the genuine 64K Rocky 8 kernel: NEW2 fixes B6
and B4, `PR_SET_MM_MAP` succeeds with the launcher's values on 4.18, D6 fails visibly. Environment limits found:
`fspy_elf_loader_tests` can't build on EL8 (no static-pie in glibc 2.28); Playwright Firefox doesn't run on EL8
(libstdc++/NSS too old); Landlock absent. Phase 2 still to run: A1/A4/A6/A9, §4.1/§4.2 probes, §4.6 matrix, real cases.

## Phase-2 readiness
`~/r2/harness2` (public/harness2 at 8e01eee), EXP=~/r2: `setup-machine.sh e2` ran (SKIP_BUILD, SKIP_PW_DEPS — its apt
steps are no-ops on EL8; the packages they would install were pre-installed with dnf): Node 20/22/24/26, Bun 1.4.5,
shims. harness2 assumes apt in places; anything else Ubuntu-specific shows up in phase 2.
