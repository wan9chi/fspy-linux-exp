# Boehm GC with registered alternate stacks segfaults about 4–5% of the time under the new backend (NEW2 and NEW3, not main)

Found by: envs-ctr, 2026-12-13. First seen in E3 probes (`node:24-bookworm`, glibc 2.36, Docker default seccomp):
`boehm-gc-altstack` hit SIGSEGV in 1 of 4 NEW3 runs on x86 (`ubuntu-24.04`) and 1 of 4 on arm64 (`ubuntu-24.04-arm`).
Status: reproduced 26 times. **Not a NEW3 regression**: NEW2 03fbfbff crashes at the same rate, and main 1e28c757 and
untracked never do. This is the D4 limit "handlers run on the runtime's stack", and here it crashes, so D4 counts it as
a FAIL; it predates NEW3 (#1106 or earlier in the new backend).

## Program
`round2/probes/src/c/boehm.c` (built with `gcc -O1 -g … -lpthread -lgc`, Debian libgc 8.2). Each of 8 GC-registered
threads mmaps a 64 KiB alternate stack, calls `sigaltstack` and then
`GC_register_altstack(stack_base, stack_size, alt, 64K)`, and allocates lists. Collections stop the world with signals.

## Rates (x86-64, run 49094536013, same container, same binaries)
| mode | SIGSEGV, 300 direct runs | probe loop (30) |
|---|---|---|
| untracked | 0 | BASE |
| main (old backend) | 0 | 0/30 FAIL |
| NEW2 03fbfbff | **14** (4.7%) | 1/30 FAIL |
| NEW3 fb9b87d8 | **12** (4.0%) | 1/30 FAIL |

arm64: NEW2 13/300, NEW3 23/300 (see the update below).

## What the cores show
All 26 cores (`round2/results/envs/NEW3-x86_64-e3-repro/repro/cores/*.gdb.txt`, cores gzipped beside them) fault the same
way:
- The faulting thread is a GC marker thread (`GC-marker-N`) or the main thread inside libgc's mark loop
  (`mov (%rdx),%rdi` at the same offset each time).
- It reads a PROT_NONE page: either the 4 KiB guard just below a 16 MiB thread stack, or a 64 KiB PROT_NONE region.
- Every mutator thread is parked in Boehm's suspend handler (`__sigsuspend` ← libgc ← `<signal handler called>` ←
  `GC_malloc_kind`/`pthread_mutex_lock`).

So the collector scans a stack range that crosses unmapped memory.

## Likely cause (not confirmed in the fspy code)
Since #1106 the kernel-registered alternate stack of each thread is one of the runtime's stacks. The target's own
stack is kept only as a virtual record. Boehm's suspend handler, an `SA_ONSTACK` handler, therefore runs on the runtime's
stack. Boehm compares the handler's sp with the alternate stack it was told about (`GC_register_altstack`: the target's
`alt`). The sp is not in that stack, so Boehm treats it as a normal-stack sp and scans from it up to the thread's stack
base. That range spans unrelated mappings and hits a guard page.

The old backend (main) and untracked run the handler on the target's own stack, which Boehm knows.

## Impact
Any program that uses Boehm GC with `GC_register_altstack` together with signal-driven stop-the-world can crash
nondeterministically under `vp run` tracking. Such programs: Boehm-based language runtimes that register alternate stacks
(Boehm's own docs pair it with Go-style runtimes). JS toolchains do not use this, and no real case in the E1/E3 sets
(36 + 10 per arch) hit it.

## Update: arm64 (`ubuntu-24.04-arm`, run 49094902808)
| mode | SIGSEGV, 300 direct runs | probe loop (30) |
|---|---|---|
| untracked | 0 | BASE |
| main | 0 | 0/30 |
| NEW2 | 13 | 3/30 |
| NEW3 | 23 | 0/30 |

All 36 arm cores look like the x86 ones: the GC marker thread faults in libgc's mark loop (`ldr x19, [x0|x1]`) while the
mutators sit in `sigsuspend` (`NEW3-aarch64-e3-repro/repro/cores/`).

Both arches, direct runs plus probe loops: NEW2 31/660 vs NEW3 36/660 (Fisher two-sided p = 0.62). On arm direct runs
alone, 13 vs 23 gives p = 0.12. NEW3 does not change the rate measurably.
