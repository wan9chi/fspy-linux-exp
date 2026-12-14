# musl posix_spawn child stack vs the fspy SIGSYS frame (round 2, agent musl-stack)

## Verdict
**BLOCKER for linux-arm64-musl release builds, including the shipped `vp`.** Reproduced on GitHub `ubuntu-24.04-arm`
(Neoverse-N2, SVE2, kernel 7.0.0-1020-azure) with release NEW2 fspy-cli and with the preview `vp`
0.0.0-commit.30d9196d (vite-task NEW2). It also reproduces on VM `rwo` (Apple M4) with identical numbers. x86-64 musl
is not affected on the runners measured (margin 1.1–3.1 KiB).

On aarch64 a trapped syscall needs **4768 bytes** below the trapping `sp` (16 frame record + 4688 `rt_sigframe` + 64
entry-stub frame) on every machine measured. A musl `posix_spawn` child spawned from a thread that has **no
alternate signal stack** has 5120 bytes, and its own frames use 464 of them at its deepest trap. Release NEW2 therefore
writes **112 bytes past `stack[0]`** into the parent's `posix_spawn` frame, and the debug build writes 344 bytes past
it. What gets overwritten:
- **Release:** the default `posix_spawnattr_t`'s `__fn` slot gets the stub's saved x23, which is `posix_spawn`'s
  `file_actions` pointer. So **`popen()`, or `posix_spawn(&fa, NULL attr)`, called from a non-initial thread** of a
  process that has a signal handler installed **kills the child with SIGSEGV** (the child jumps to `fa`; the program
  never runs; `posix_spawn` still reports success). Count: 20/20 on N2 and on the VM for NEW2 release, NEW1 release and
  shipped `vp`. Untracked and on the main thread: 0/20.
- With a non-NULL attr (Rust std `Command`, so oxlint spawning tsgolint), the overrun lands in unused memory. `envp`
  is **224 bytes** further down, so oxlint `--type-aware` stays correct under release and under `vp run`. Debug needs
  232 more bytes and reaches the low byte of `envp` exactly (the original finding: 20/20 envp NULL on N2 debug).
- x86-64: there is no 4 KiB `__reserved` area, so the frame is 1.5–3.5 KiB. Need is 480 + trap bytes, which fits.
  Exception: a process granted AMX tile state (`arch_prctl(ARCH_REQ_XCOMP_PERM)`, e.g. oneDNN). Its frame is about
  12 KiB (`AT_MINSIGSTKSZ` 11952 on the Xeon 6975P-C) and would overflow. Not measured.

This is not a NEW2 regression: NEW1 behaves the same. main (LD_PRELOAD) has no SIGSYS frame and passes everything. Its
dynamic-musl build loads and tracks on musl (types.ts present 20/20), contrary to the expectation that it does not
load at all.

## Mechanism (NEW2 03fbfbff; file:line in vite-task at that commit)
1. The SIGSYS action has `SA_ONSTACK` and masks every other signal (`crates/fspy_elf_loader/src/sigsys/mod.rs:241-249`).
   The kernel writes the frame on the thread's alternate stack if one is registered. Otherwise it writes it at the
   current `sp`.
2. Only the **initial thread** gets a runtime alternate stack: `install()` calls `altstack::install()`
   (`sigsys/mod.rs:259`; `sigsys/altstack.rs:95-104`). Another thread gets one only when the target calls
   `sigaltstack` itself; that call is virtualised onto a runtime stack (`altstack.rs:114-179`; `claim` 203-251). The
   module comment (`altstack.rs:20-23`) relies on "musl's `posix_spawn` child ... shares its parent's alternate stack",
   which is true only when the parent has one. libuv pool threads, Rust threads in a napi addon (std's runtime init
   never runs there, so no guard altstack) and any `pthread_create`d C thread have none.
3. Kernel `copy_process()` calls `sas_ss_reset()` only when `(clone_flags & (CLONE_VM|CLONE_VFORK)) == CLONE_VM`. A
   `CLONE_VM|CLONE_VFORK` child therefore inherits its parent thread's altstack setting. Measured: children of the main
   thread put 0 bytes on their own stack (the frame goes to the runtime altstack); children of a pthread take the full
   frame.
4. The entry stub works on the delivery stack before and after switching to its private 256 KiB stack
   (`sigsys/stack.rs:21,33-41,65-74`). On AArch64, `sigsys/arch.rs:260` pushes 64 bytes, `:268` calls `stack::acquire`,
   `:272` switches stacks, `:278` switches back and `:283` calls `stack::release`. On x86-64 the same steps are at
   `arch.rs:94-103` and `:114-120`. In release, `acquire`/`release` are leaf functions and add 0 bytes. Debug adds 232
   bytes (aarch64) or about 208 (x86-64).
5. musl 1.2.6-r7 (Alpine 3.25 = `node:24-alpine`) `posix_spawn` layout, from objdump of `/lib/ld-musl-aarch64.so.1`
   and llvm-objdump of the x86_64 apk:
   - The child's stack top is at the top of `posix_spawn`'s frame; `char stack[1024+PATH_MAX]` spans top-5120..top.
   - The default attr (used when `attr == NULL`) spans top-5456..top-5120, with `__fn` at top-5184..top-5176.
   - `args.envp` is at top-5464..top-5456, with `args.argv` just below it.
   - The child calls `__libc_sigaction` for every signal that has a handler (`__get_handler_set`). Its deepest trapped
     syscall is therefore at top-464 on aarch64 (368 + 96) and top-480 on x86-64.
6. On aarch64 the stub's saved x23 ([stub sp+48]) lands exactly on `__fn`. Neither `child` nor `__libc_sigaction`
   touches x23, so it still holds `posix_spawn`'s `fa` argument. The child then runs
   `attr->__fn ? attr->__fn : execve` and jumps to `fa`. strace shows SIGSEGV `SEGV_ACCERR` at the stack address of
   popen's file-actions object (`vm/logs/popen-rel.strace`).
7. On arm64 the `rt_sigframe` size is fixed by the ABI (a 4096-byte `__reserved` area) unless the child has SVE or
   SME/ZA state live, and those only make the frame larger. Clone clears TIF_SVE. That explains why Neoverse-N2
   (SVE2) and M4 (SME2) give the same 4768, and why the arm64 overrun does not depend on the hardware.

## Measurements
Bytes per trap are measured from the `sp` at the trapping `svc`/`syscall` down to the deepest byte written. The
measuring program is a musl-style `clone(CLONE_VM|CLONE_VFORK)` child on a canary-filled stack (`spawnstk copy
thread`), spawned from a pthread with no altstack. Need = deepest child frame (aarch64 464, x86-64 480) + bytes per
trap. Margins are against musl 1.2.6's layout: to `stack[0]` (5120) and to `envp` (5456). Crash counts are for
`popen`/`posix_spawn(&fa,NULL)` from a thread, N=20 (VM debug N=10). envp NULL counts are tsgolint execs under strace,
from oxlint run alone or under `vp run`.

| machine | CPU features | AT_MINSIGSTKSZ | build | bytes/trap | need | margin to stack[0] | margin to envp | envp NULL (oxlint) | popen / fa crash |
|---|---|---|---|---|---|---|---|---|---|
| GHA ubuntu-24.04-arm, Neoverse-N2, 7.0.0-1020-azure | sve, sve2; no sme | 4720 | untracked | 0 | 464 | +4656 | +4992 | 0/20 | 0/20, 0/20 |
| same | | | **NEW2 release** (CI musl flags, dynamic) | **4768** | 5232 | **-112** | +224 | 0/20 | **20/20, 20/20** |
| same | | | **preview `vp`** (arm64-musl, NEW2) as `vp run` tasks | **4768** | 5232 | **-112** | +224 | 0/20 (`vp run lint`) | **20/20, 20/20** |
| same | | | NEW1 release | 4768 | 5232 | -112 | +224 | 0/20 | 20/20, 20/20 |
| same | | | NEW2 debug | 5000 | 5464 | -344 | **-8** | **20/20** | 20/20, 20/20 (+ attr-NULL/fa-NULL 20/20) |
| same | | | main release (LD_PRELOAD) | 0 | 464 | +4656 | +4992 | 0/20 | 0/20, 0/20 |
| VM `rwo`, Apple M4, 7.0.0-48 | asimd, sme, sme2; no sve | 4720 | NEW2 release (dynamic, and static) | 4768 | 5232 | -112 | +224 | 0/10 | 20/20, 20/20 (×2 runs) |
| same | | | preview `vp` | 4768 | 5232 | -112 | +224 | 0/20 | 20/20, 20/20 |
| same | | | NEW1 release (static) | 4768 | 5232 | -112 | +224 | 0/10 | 20/20, 20/20 |
| same | | | NEW2 debug | 5000 | 5464 | -344 | -8 | 10/10 | 10/10, 10/10 |
| GHA ubuntu-24.04, AMD EPYC 7763, 7.0.0-1020-azure | avx2; no avx512 | 1776 | NEW2 release | 1536 | 2016 | +3104 | +3440 | 0/20 | 0/20, 0/20 |
| same | | | main release | 0 | 480 | +4640 | +4976 | 0/20 | 0/20, 0/20 |
| GHA ubuntu-24.04, Intel Xeon 6975P-C, 7.0.0-1018-aws | avx512f, amx_tile | 11952 | NEW1 release | 3520 | 4000 | +1120 | +1456 | 0/20 | 0/20, 0/20 |
| same | | | NEW2 debug | 3728 | 4208 | +912 | +1248 | 0/20 | 0/20, 0/20 |
| GHA ubuntu-24.04 (CPU not recorded), 7.0.0-1020-azure | — | — | preview `vp` (x64-musl) | 3136 | 3616 | +1504 | +1840 | 0/20 | 0/20, 0/20 |
| any, main thread | | | all builds | 0 (runtime altstack) | — | — | — | — | 0 |

Notes:
- oxlint result correctness: 0 wrong results everywhere, including debug. The npm layout's
  `#!/usr/bin/env node` finds node through musl's default PATH, which includes /usr/local/bin. pnpm's sh shim, used
  in the finding's layout, does not, so a debug build fails there. `src/types.ts` is in the fspy CSV 20/20 for every
  build.
- x86-64 runners vary between EPYC 7763 and Xeon 6975P-C, so the x86 rows mix NEW1/NEW2 and release/debug. NEW1 and
  NEW2 share this handler code; on aarch64 they measure identically.

## Preview `vp` (item 5)
Setup: node:24-alpine, `vite-plus@0.0.0-commit.30d9196d…` from the bridge, pnpm sh shims, oxlint 1.97.0 +
oxlint-tsgolint 7.0.2009. The project is `src/index.ts` importing type `Foo` (`= Promise<number>`) from
`./types.ts`, with `typescript/no-floating-promises` set to warn. The cached task is `oxlint --type-aware src`.

Results on ubuntu-24.04-arm, ubuntu-24.04 and the VM:
- With the cache cleared, 20/20 runs print the type-aware diagnostic, and 0/20 tsgolint execs have `envp = NULL`.
- A miss followed by a `-vv` hit gives `lint:hit`, and the 89 inputs include `src/types.ts` and `src/index.ts`.
- **But** the same vp running `spawnstk popen thread 20` / `realfa thread 20` as tasks shows 20/20 child SIGSEGV on
  arm64. x64 shows 0/20.

## Evidence
- Sources in `round2/musl-stack/`: `spawnstk.c` (modes: info, copy, real, realfa, popen, check), `ox-setup.sh`,
  `ox-run.sh`, `ci-in.sh`, `vp-in.sh`, VM drivers `run-vm-c.sh` and `run-vm-c2.sh`, and `gha-collect.sh`. Public copy:
  `wan9chi/fspy-linux-exp` 7b7ec4f, `musl-stack/` + `.github/workflows/musl-stack.yml`, run 49010020428 (10/10 jobs
  succeeded).
- GHA artifacts: `results/musl-stack/gha/out-*/` (`machine.txt`, `spawnstk.txt`, `oxlint.txt`, `vp-lint.txt`,
  `vp-tasks.txt`, `lint.inputs`, `run-*.log`).
- VM: `results/musl-stack/vm/logs/` (`c-run1.log` full matrix, `c-run2.log` second reproduction N=20, `ox-vm-run1.log`,
  `popen-rel.strace`) and `results/musl-stack/vm/out/aarch64-vm-vp/`.
- Finding: `round2/findings/envs-ctr-musl-debug-envp.md`, appended sections "Release builds" and "Release builds on
  GitHub hardware".

## NEW3 re-check (fb9b87d8; 2026-12-13 08:40–08:52Z)
**B8 verdict: FIXED.** NEW3 release and debug show 0 crashes and 0 envp NULL on aarch64 musl, on VM `rwo` (M4) and on
GitHub arm64 (Neoverse-N2 and Neoverse-V3). NEW2 run alongside crashes 20/20. x86-64 still has margin.

**B7 verdict: FIXED.** NEW3 has 0/300 ETXTBSY on the VM and 0/300 on x86 Actions. The NEW2 control has 30/300 and
41/300.

Runs:
- Actions 49088489192 (B8 arm64 N2 + x64 Xeon), 49088735615 (B7 x64, EPYC 7763) and 49089052627 (arm64 debug
  controls, Neoverse-V3). Public commits 44bf146..(selector), workflow `musl-stack-new3.yml`. At most 3 concurrent
  jobs.
- Builds on Actions: node:24-alpine with CI musl flags (dynamic musl). Builds on the VM: static musl from
  `git archive fb9b87d8`.
- spawnstk: `real`/`realfa`/`popen` from a pthread with 8 handled signals, N=20. oxlint `--type-aware`, N=20.

### B8
| machine | build | popen thread crash | realfa thread crash | real thread failed | oxlint tsgolint envp NULL | wrong lint result |
|---|---|---|---|---|---|---|
| VM rwo aarch64 (M4) | untracked | 0/20 | 0/20 | 0/20 | 0/20 | 0/20 |
| same | NEW2 release (control) | **20/20** | **20/20** | 0/20 | 0/20 | 0/20 |
| same | **NEW3 release** | **0/20** | **0/20** | 0/20 | 0/20 | 0/20 |
| same | **NEW3 debug** | **0/20** | **0/20** | 0/20 | **0/20** | 0/20 |
| GHA arm64 Neoverse-N2 (sve2) | NEW2 release (control) | **20/20** | **20/20** | 0/20 | 0/20 | 0/20 |
| same | **NEW3 release** | **0/20** | **0/20** | 0/20 | 0/20 | 0/20 |
| same | **NEW3 debug** | **0/20** | **0/20** | 0/20 | **0/20** | 0/20 |
| GHA arm64 Neoverse-V3 (sve2) | NEW2 debug (control) | 20/20 | 20/20 | 20/20 | **20/20** | 0/20 |
| same | **NEW3 debug** | **0/20** | **0/20** | 0/20 | **0/20** | 0/20 |
| GHA x64 Xeon 6975P-C (avx512, amx) | NEW2 release | 0/20 | 0/20 | 0/20 | 0/20 | 0/20 |
| same | NEW3 release | 0/20 | 0/20 | 0/20 | 0/20 | 0/20 |

(The "wrong lint result" column stays 0 because the npm layout's `env node` finds node through musl's default PATH;
the envp column is the corruption signal.)

What #1117 changes: musl's `posix_spawn` blocks every signal bit before the clone. The trapped `rt_sigprocmask` now
lends that thread a runtime alternate stack, and the vfork child inherits it, so the frame no longer lands on the child's
5 KiB stack.

**x86-64 margin is unchanged by NEW3.** The synthetic `copy` child still takes 3520 bytes per trap on the Xeon (NEW2
3520), so the need is 4000 of 5120 bytes, a margin of +1120.

**Residual, outside musl's own `posix_spawn`/`popen`:** a lend happens only when all 64 mask bits are set. The
synthetic `copy` child's parent blocks with musl's `sigfillset`, which leaves out libc-internal signals 32–34, and it
still takes 4768 bytes (aarch64) on its own stack under NEW3. So a hand-rolled `vfork`/`clone(CLONE_VM)` child on a
small stack, whose parent masked with `sigfillset`, is still exposed. Callers that block every bit get the lend: musl
`posix_spawn` (all ones), glibc `posix_spawn`/`pthread_create` (`sigall_set`) and Go's runtime (`sigset_all`).

### Cost of the stack lend (`spawnstk lend 64`)
The test starts 64 threads that each block every bit via raw `rt_sigprocmask`, then idle, then unblock, then exit. It
measures the process (target under fspy-cli) and then repeats with a second wave of 64 threads.

| machine | build | maps before → blocked → after join | VmRSS KiB before → blocked → unblocked → after join | VmSize growth after join |
|---|---|---|---|---|
| GHA N2 | NEW2 release | 31 → 159 → 31 | 692 → 1204 → 1204 → 692 | +0 |
| GHA N2 | NEW3 release | 29 → 297 → **169** | 688 → 1480 → 1992 → **1480** | **+22.6 MiB** |
| GHA N2 | NEW3 debug | 29 → 315 → 187 | 1684 → 2512 → 3024 → 2512 | +25.0 MiB |
| VM M4 | NEW2 / NEW3 release | 31 → 161 → 33 / 29 → 299 → 171 | 696 → 1212 → 700 / 684 → 1480 → 1992 → 1480 | +0 / +22.4 MiB |
| GHA x64 Xeon | NEW2 / NEW3 release | 35 → 163 → 37 / 33 → 299 → 171 | 744 → 1260 → 752 / 676 → 1468 → 1724 → 1212 | +0 / +21.6 MiB |

Untracked, for reference: 14 → 142 → 14 maps (the 128 are the threads' own stacks).

Per thread that ever blocks every signal, NEW3 keeps:
- 2 extra maps (stack + guard) and about 350 KiB of virtual memory (256 KiB stack, 64 KiB guard, header).
- About 12 KiB of RSS on aarch64 (+0.8 MiB for 64 threads) and about 7 KiB on x86-64. The RSS appears once the
  thread's next trap writes a frame there.

These stay after the threads exit, because the runtime never unmaps the stacks. The second wave of 64 threads reuses
them, with 0 growth in maps, RSS and VmSize. So the cost is bounded by the peak number of threads that held a lend at
the same time, not by the total threads ever created.

A musl `pthread_sigmask(SIG_BLOCK, sigfillset)` does not lend. My first lend measurement used it: no growth.

### B7 (ETXTBSY on the first traced spawn)
`etxtbsy spawn 4`: 4 threads loop `Command::new("/bin/true").status()` while the process makes its first fspy spawn,
with a fresh `TMPDIR` per iteration. The source is the preview agent's `etxtbsy.rs`, built as an fspy example at each
SHA; driver `musl-stack/b7-run.sh`.

| machine | build | iterations | ETXTBSY | other errors |
|---|---|---|---|---|
| VM rwo aarch64, glibc | NEW2 (control) | 300 (2×150, interleaved) | **30** (18 + 12) | 0 |
| same | **NEW3** | 300 (2×150, interleaved) | **0** | 0 |
| GHA ubuntu-24.04 x86-64, EPYC 7763 | NEW2 (control) | 300 | **41** | 0 |
| same | **NEW3** | 300 | **0** | 0 |

The first B7 Actions attempt (run 49088489192, job b7-x64) failed to build. fspy's dev-dependencies need the
`x86_64-unknown-linux-musl` target and musl-tools; this was fixed and rerun as 49088735615. Its log is kept in
`new3/gha-b7-x64-run1-buildfail/`.

Evidence: `results/musl-stack/new3/` (`vm/new3-vm-b8.log`, `vm/new3-vm-b7.log`, `vm/binaries.sha`, `gha-b8-arm64/`,
`gha-b8-arm64-debug/`, `gha-b8-x64/`, `gha-b7-x64/`).
vp repeat: done, see the next subsection.

### B8 through the preview `vp` (NEW3 preview 0.0.0-commit.92f0572a; 2026-12-13 ~09:10Z)
Setup: Actions run 49090929448 (`musl-stack-vp.yml`, `musl-stack/vp-in.sh`), ubuntu-24.04-arm (kernel
7.0.0-1020-azure), node:24-alpine, `vite-plus-linux-arm64-musl` from the bridge, N=20. The spawnstk cases run as
`vp run` tasks. The lint task is cached `oxlint --type-aware src` (pnpm shims).

| vp | popen thread crash | realfa thread crash | real thread | `vp run lint` envp NULL / wrong result | cache hit, inputs include `src/types.ts` |
|---|---|---|---|---|---|
| NEW2 preview 30d9196d (control) | **20/20** | **20/20** | 0/20 failed | 0/20 / 0/20 | hit, yes |
| **NEW3 preview 92f0572a** | **0/20** | **0/20** | 0/20 failed | 0/20 / 0/20 | hit, yes |

The synthetic `copy` task shows 4768 bytes per trap for both, as expected: its parent masks with `sigfillset`, so it
gets no lend (the residual noted above). **B8 is fixed in the shipped NEW3 `vp`.** Evidence:
`results/musl-stack/new3/gha-vp-new3/`, `gha-vp-new2/`.
