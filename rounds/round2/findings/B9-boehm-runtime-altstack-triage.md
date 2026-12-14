# B9 triage: Boehm GC with GC_register_altstack crashes under the seccomp backend (and B10, found on the way)

By b9-triage, 2026-12-13. Probe: `boehm-gc-altstack` (ROUND-2.md §4.1; source `round2/probes/src/c/boehm.c`, also
`public/gateb/src/c/boehm.c`). First report and NEW2/NEW3 rates: `findings/envs-ctr-boehm-gc-runtime-altstack.md`
(envs-ctr). Workflow `public/.github/workflows/b9.yml` with scripts in `public/b9/`. Variants are in
`b9/src/boehm-var.c`, the in-job core analyser is `b9/gdb_sp.py`, and the Go/cgo/HotSpot check is `b9/rt.sh`. Results
are in `round2/results/b9/{smoke-49096200013,run-49096451680,run-49097314424}/` (per-run outcome files, summary.txt,
gdb analyses, up to 4 gzipped cores per item).

## Summary
- **Attribution: #1106, first commit `d5738b87`** ("give the kernel alternate stacks the runtime owns"). The crash is
  absent at its base `76905b9f` (#1105 head) and in NEW1, and present at `d5738b87`, at #1106's head `651953ef`, in NEW2
  and in NEW3. It is not NEW3-specific: NEW2 and NEW3 rates match (p = 1).
- **Mechanism: confirmed.** The program's SA_ONSTACK SIGUSR1 handler runs on an fspy runtime stack instead of the
  stack it registered. Boehm's suspend signal interrupts that handler, and Boehm records the handler's sp. That sp lies
  neither in the registered altstack nor in the thread stack, so Boehm scans from it up to the thread's stack top,
  across the guard pages in between. A parallel marker thread then faults on one of those guards. All 112 symbolized
  crash cores (x86 and arm64, container and bare runner) show this exact geometry.
- **Scope.** Docker's seccomp is not needed: the crash reproduces on the bare runner on x86 (4/700) and arm64
  (19/700). Plain Boehm programs are unaffected: Boehm never installs its suspend handler with SA_ONSTACK (it is
  harmless on its own). The B9 trigger needs a program handler with SA_ONSTACK *and* an altstack registered with
  `GC_register_altstack`, interrupted by a collection. Real users of that combination are rare: Mono's legacy Boehm
  mode is one, and it blocks the suspend signal in that handler.
- **B10 (NEW3 only, already messaged): #1117 makes SA_ONSTACK handlers run on runtime stacks in threads that never
  set an altstack.** Commit 1 `3344ca65` did it for every handler. `fb9b87d8` limits it to after a block-every-signal
  call, but the lent stack stays registered after the mask is restored, so after the first `raise()` or
  `pthread_create()` about 99.7% of handlers run on a runtime stack. With Boehm, this crashes programs that never call
  sigaltstack: NEW3 15/1000 vs NEW2 0/1000 (p = 6e-5).

## 1. Attribution (B9)
All runs: x86-64 `ubuntu-24.04` runner, `node:24-bookworm` container (glibc 2.36, libgc 1:8.2.2-3), Docker's default
seccomp, the same setup as envs-ctr. Each item does N direct runs of `fspy-cli -o /dev/null /w/rp/boehm` (or the bare
program). `orig` = the unchanged probe.

| build | SHA | SIGSEGV | run / job |
|---|---|---|---|
| untracked | — | 0/400, 0/200 | 49096451680 attr-a, attr-b |
| NEW1 | `e6699521` | 0/400 | attr-b |
| pre-#1106 (#1105 head) | `76905b9f704f127c18e93983a1189f3513082134` | **0/400** | attr-a |
| #1106 commit 1 | `d5738b87b53a8266a22b0763bf824bdde39e2fc9` | **15/400** | attr-b |
| #1106 head (= current PR head) | `651953efb5059f547f0fb7be24e38e8876f1df95` | **23/400** | attr-a |
| NEW3 | `fb9b87d8` | 18/400 | attr-a |
| NEW2 / NEW3, instrumented `sp` variant | `03fbfbff` / `fb9b87d8` | 10/300 / 13/400 (+3/100 smoke) | mech, 49096200013 |

Fisher two-sided: pre-#1106 0/400 vs `d5738b87` 15/400, p = 5e-5; vs `651953ef` 23/400, p = 2e-7. NEW2 vs NEW3 on the
`sp` variant: p = 1. envs-ctr's earlier runs agree (x86 NEW2 14/300, NEW3 12/300; arm64 NEW2 13/300, NEW3 23/300;
untracked and main 0). Run URLs: https://github.com/wan9chi/fspy-linux-exp/actions/runs/49096451680 (main fan-out),
https://github.com/wan9chi/fspy-linux-exp/actions/runs/49096200013 (smoke).

## 2. Mechanism (B9)
**Where the program's handler runs.** The `sp` variant (the probe plus a record of the handler's own sp, with no
syscall added) gives:

| | handler sp in the registered altstack | in the thread stack | elsewhere |
|---|---|---|---|
| untracked | 9600 | 0 | 0 |
| NEW2 | 0 | 0 | 9280 |
| NEW3 | 0 | 0 | 12384 |

(mech job). So under NEW2 and NEW3, every SA_ONSTACK handler call runs on a stack the program didn't register. A query
from inside the handler reports that stack with SS_ONSTACK (`noaltq`, below), as #1106 documents.

**What Boehm scans.** Boehm 8.2.2 and master, source-checked (`pthread_stop_world.c`):
- The suspend handler stores `GC_approx_sp()`, the handler's own sp, as `stop_info.stack_ptr` (`GC_store_stack_ptr`).
- `GC_push_all_stacks` sets `lo = stack_ptr` and `hi = stack_end`. It replaces `hi` with the altstack top only if `lo`
  lies inside the altstack registered with `GC_register_altstack`.
- It then pushes `[lo, hi)`. If `lo > hi`, the push is empty.

**Cores.** `b9/gdb_sp.py` runs in-job on every core. It reads the core's PT_LOAD list (every VMA, PROT_NONE included),
the fault address (`$_siginfo`), and, for each thread stopped in a handler, the sp of the libgc frame directly above
the innermost `<signal handler called>` (Boehm's suspend handler). Results:
- **All 112 symbolized fspy crash cores** have exactly one thread whose chain is
  `sigsuspend > libgc suspend handler > signal frame > h > signal frame > raise`. They cover NEW2, NEW3, `3344ca65`,
  the orig/sp/noreg/noalt variants, x86 and arm64, container and bare. A typical one, from the smoke run (core
  `core.GC-marker-2.3631…-sp-new3`):
  - That thread's Boehm sp `0x7f8df0ae1500` lies in a 0x11000-byte RW mapping with a 64 KiB PROT_NONE mapping directly
    below it. This is fspy's `stack::map` layout: `GUARD_SIZE` = 64 KiB, and the 64 KiB the program asked for plus
    the `Altstack` header, rounded up.
  - The sp is not in the program's registered altstack (`alts[]` read from the core), and not in the thread's 16 MiB
    stack, which sits higher at `[0x7f8df1af6000, 0x7f8df2af6000)`.
  - Boehm's range for that thread is therefore `[0x7f8df0ae1500, 0x7f8df2af6000)`, about 32 MiB. It crosses two guard
    pages, and the fault address `0x7f8df1af5ff8` is the top word of the guard directly below the thread's own stack.
  - Every other thread's range is its own ~8 KiB of stack.
- The fault lands either in a 4 KiB glibc stack guard or in a 64 KiB fspy guard, depending on what lies between. This
  matches the two kinds envs-ctr saw. A marker thread (or main) faults because the parallel marker scans the range.
- The 38 cores from `d5738b87` and `651953ef` are not symbolized: gdb resolved no shared libraries from them, so the
  frames show as `??`. They were not used for the mechanism; their outcome counts stand.
- Control: `noreg` (sigaltstack + SA_ONSTACK handler, **no** `GC_register_altstack`) crashes *untracked*, 12/300. All
  12 cores show the same geometry with the sp inside the program's own unregistered altstack. Under NEW3 it crashes
  15/300 (p = 0.69 vs untracked). This is the failure `GC_register_altstack` exists to prevent, and under fspy the
  registration no longer matches the stack the handler runs on.

**Silent variant (inferred, not observed).** The runtime's altstack can lie *above* the thread's stack top, for example
a thread created later that takes over an exited thread's runtime stack. In that case `lo > hi` and Boehm scans
nothing for that thread during that collection, so objects reachable only from its stack could be freed: heap
corruption instead of SIGSEGV. In this probe every runtime stack was mapped after the thread stacks, so it lay below
them and the scan always crashed. No checksum mismatch appeared in any run (all non-crashing runs printed the
untracked checksum).

**Rate.** About 3–6% per run in the container, about 2.5% on arm64 bare, and lower on x86 bare (1/400 orig, 3/300
`sp`; x86 container vs bare p = 6e-5). The rate is how often a collection catches one of the 32 handler calls; it
depends on timing (libgc 8.2.6/glibc 2.39 on the runner vs 8.2.2/2.36 in bookworm, plus Docker's filter overhead),
not on the mechanism.

## 3. Scope
- **Container vs bare (B9):** reproduces on the bare runner, so Docker's default seccomp is not needed. x86 bare: orig
  NEW3 1/400 and `sp` NEW3 3/300, vs untracked 0/400 and pre-#1106 0/300; all 4 cores show the geometry above (job
  `bare`). arm64 bare: orig NEW3 10/400 and `sp` NEW3 9/300, vs untracked 0/300 (p = 0.006); 19/19 cores show it (job
  `bare-arm`). arm64 container: envs-ctr run 49094902808 (not rerun).
- **Plain Boehm programs (source-checked):** Boehm installs its suspend handler with `SA_RESTART | SA_SIGINFO`, never
  SA_ONSTACK (8.2.2 `GC_stop_init`; same in master). The handler's sp is the interrupted code's stack unless that code
  is itself a handler on an altstack. fspy's SIGSYS handler blocks every other signal (`sa_mask = !SIGSYS`, sigsys/mod.rs,
  source-checked), so the suspend signal never lands while the SIGSYS handler is on a runtime stack. Measured: `plain`
  (no SIGUSR1, no sigaltstack) gives 0/200 untracked, 0/200 NEW2, 0/300 NEW3.
- **B9 trigger:** a program SA_ONSTACK handler that a collection interrupts, in a thread whose altstack is registered
  with `GC_register_altstack`. Without registration the program is already broken untracked (`noreg` above).
- **Who registers altstacks with Boehm:**
  - Mono, legacy Boehm build, source-checked: `mono_setup_altstack` calls `mono_gc_register_altstack` →
    `GC_register_altstack`. Mono's only SA_ONSTACK handler (SIGSEGV) adds the GC suspend signal to its `sa_mask`, with
    the comment "libgc will crash when trying to do stack marking for threads which are on an altstack". So Mono-Boehm
    avoids the trigger. Mono's default SGen ignores the registration (`// FIXME:`).
  - Crystal, source-checked: uses Boehm and sets a SIGSEGV/SIGBUS SA_ONSTACK handler on an altstack, but never calls
    `GC_register_altstack`. Its handler prints a stack overflow message and exits, so a collection inside it is
    unlikely (inferred).
  - A GitHub code search found no other non-vendored callers.
  - No JS toolchain in the E1/E3 sets uses Boehm (envs-ctr).
- **Other runtimes that read their own sp in a handler:**
  - Go, inferred from #1106's PR text: handlers adopt the reported stack when outside their own; GC scans goroutine
    stacks from saved state.
  - CoreCLR and Mono SGen, inferred: suspension uses the interrupted context from the ucontext, which lies in managed
    code on the thread stack.
  - HotSpot, inferred: safepoints and handshakes are cooperative; its handlers are not SA_ONSTACK as far as known.
  - CRuby, inferred: GC is not signal-driven; handlers defer work.
  - Guile, inferred: Boehm without `GC_register_altstack`; handlers only queue.
  - Measured on the bare x86 runner, 100 runs per mode: Go 1.27.5 (16 goroutines, GC plus async preemption), cgo (8 C
    pthreads calling into Go) and HotSpot (Temurin 21.0.13, 8 allocating threads) all ran with 0 failures and identical
    checksums under untracked, NEW2 and NEW3 (run 49097314424, job `b10-rt`).

## 4. B10: NEW3 runs handlers on runtime stacks in threads with no altstack
Variant `noalt`: no sigaltstack, no `GC_register_altstack`, SA_ONSTACK SIGUSR1 handler; the main thread allocates and
raises too. `noaltq` adds sigaltstack queries before `raise()` and inside the handler. Container as above, run
https://github.com/wan9chi/fspy-linux-exp/actions/runs/49097314424 plus job `variants` of 49096451680.

| build | SIGSEGV (noalt + noaltq) | handler calls off the thread stack |
|---|---|---|
| untracked | 0/300 + 0/300 + 0/100 | 0 |
| NEW2 `03fbfbff` | 0/300 + 0/600 + 0/100 | main thread only (NEW2's pre-installed initial stack): 2400/21600 |
| `651953ef` (#1106 reworked) | 0/600 + 0/100 | 0/21600 |
| `0f5b5292` (#1118 head = NEW3 without #1117) | 0/600 + 0/100 | 0/21600 |
| `3344ca65` (#1117 commit 1) | 13/600 + 2/100 | 21132/21132 (every call, every thread) |
| NEW3 `fb9b87d8` | 5/300 + 6/600 + 4/100 | 18009/21384 |

- Per raise in NEW3 workers (noalt, 600 runs): raise 1 off-stack 2020/5346, raises 2–4 5325–5332/5346. The main
  thread (it called `pthread_create` before its raises): 2376/2400.
- The loan outlives the blocking call. Both glibc's `raise()` (`__pthread_kill_implementation`) and `pthread_create`
  block every signal and then restore the mask. After that, the kernel keeps the lent stack registered.
- The program's view disagrees with the kernel. A query from normal code just before `raise()` reads disabled in
  0/3456 calls. A query from inside the off-stack handler reads the runtime's stack with SS_ONSTACK in 2925/2925
  calls.
- Statistics: NEW3 vs `0f5b5292`, 10/700 vs 0/700, p = 0.002. NEW2 vs NEW3 over all noalt/noaltq runs, 0/1000 vs
  15/1000, p = 6e-5. All 15 NEW3 and 15 `3344ca65` cores show the B9 geometry (Boehm's sp in a runtime stack, fault in
  that thread's scan range).
- This contradicts `fb9b87d8`'s stated intent ("No handler of the target runs while every signal is blocked"; "taken
  back once it unblocks one").
- Impact beyond Boehm: any program whose handlers assume they run on the thread stack, or that inspects `uc_stack` or
  the handler sp, now sees a runtime stack in threads that never set one. Go, cgo and HotSpot were unaffected in 100
  runs each (above).

## Suggested fix direction (for the PR author)
**B9.** The virtual altstack hides where SA_ONSTACK handlers really run, and Boehm's `GC_register_altstack` contract
depends on it. Make the kernel's stack for a thread that set its own altstack be *the program's own stack* whenever
it is usable. Keep the runtime-owned stack only for the cases #1106 exists for: the program unmapped or freed its
registered stack, or the stack is too small for a SIGSYS frame. For example, register the program's stack and switch
to a runtime stack only when the SIGSYS handler finds the registered range unmapped, or when the program later
disables or replaces it. A cheaper alternative keeps the virtual stack but runs SA_ONSTACK program handlers through a
trampoline that moves the frame onto the program's registered stack. That restores both the sp and `uc_stack` that
Boehm, GNU Pth and others rely on, at the cost of copying the signal frame.

**B10.** `end_loan` needs to take the lent stack back on every path that unblocks a signal. The data shows it doesn't
for glibc's `raise()` and `pthread_create` block/restore pairs. Also consider returning it on `rt_sigreturn` from the
handler that lent it, or lending only for the duration of the `clone`/`vfork` the loan exists for. A regression test:
a thread with no altstack calls `raise()` twice with an SA_ONSTACK handler that checks its sp lies on the thread stack.
