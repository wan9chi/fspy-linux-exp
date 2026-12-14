# aarch64 musl, debug builds only: a tracked program's posix_spawn child passes `envp = NULL` (NEW1 and NEW2)

Found by: envs-ctr (E1, Alpine `node:24-alpine`, aarch64, VM `rwo`), 2026-12-12 ~18:10Z.
Status: deterministic (10/10), same at NEW1. **Not a NEW2 regression and not in release builds** (release 10/10 fine),
so it doesn't affect shipped `vp`; it makes one fspy test fail in a debug `cargo test` on aarch64 musl.

## Symptom
E1 step 1 (`cargo test` of the fspy crates in `node:24-alpine`, CI's musl RUSTFLAGS `-D warnings -C
target-feature=-crt-static`, debug), `-- --ignored` after `pnpm install`:
`fspy tests/oxlint.rs oxlint_type_aware` FAILS ("Expected accesses to …/types.ts"), at NEW2 03fbfbff and at NEW1
e6699521 (`round2/results/envs/raw/E1-step1-*.log`). CI's musl job (x86-64) passes it; aarch64 glibc debug (A2) passes it.

## What happens
`strace -f -v -e trace=execve` of the test binary: oxlint (Node + its Rust napi addon) spawns `tsgolint` from a
`clone(CLONE_VM|CLONE_VFORK)` child (musl `posix_spawn`) with `execve(".bin/tsgolint", [..., "headless"], NULL)`.
The launcher then execs the shim with only `FSPY_LAUNCH`, BusyBox `sh` falls back to its default PATH
(`/sbin:/usr/sbin:/bin:/usr/bin`), can't find `node` (in `/usr/local/bin`), and type-aware linting never runs.
Untracked, the same exec carries the full environment.

## Isolation (all in `node:24-alpine` on `rwo`, same NEW2 source)
oxlint `--type-aware` on the test's fixture, 10 runs each, counting tsgolint execs with `envp = NULL`
(`round2/envs-ctr/oxlint-check8-in.sh`, `oxlint-check9-in.sh`):

| build | envp NULL |
|---|---|
| untracked | 0/10 |
| `fspy-cli-new2-musl` (VM-built release, static-pie) | 0/10 |
| `fspy-cli-new1-musl` (release) | 0/10 |
| fspy-cli built in Alpine with CI's RUSTFLAGS, **release** (dynamic musl, as vp ships) | 0/10 |
| fspy-cli built in Alpine with CI's RUSTFLAGS, **debug** (the config `cargo test` uses) | **10/10** |

Environment content doesn't matter (the test's exact env reproduced it with the debug CLI and not with release).
Node's own `child_process` (libuv) spawns keep their environment under the debug build (`execFileSync("env")`
prints all 12 vars), so it is specific to this spawn path.

## Likely cause (hypothesis, not proven)
musl's `posix_spawn` runs the child on a small stack inside the parent's `posix_spawn` frame
(`char stack[1024+PATH_MAX]`) with `CLONE_VM`. The child resets signal dispositions (trapped `rt_sigaction` calls
since #1106 virtualises SA_ONSTACK) before it execs. If a SIGSYS handler frame in the child lands on that stack, a
debug-build handler (much larger frames) can overrun it into the parent's frame, where the spawn arguments (including
`envp`) live. glibc's posix_spawn uses a separate mmap'd stack, which fits "musl only"; release frames are small enough
to fit, which fits "debug only". If true, release has a margin, not a guarantee: worth checking which stack the
handler uses in a musl `posix_spawn` child (memory: "sigaltstack for musl posix_spawn child", stack 1083).

## Repro
```
# in node:24-alpine with /src = NEW2 source after `pnpm install --frozen-lockfile --ignore-scripts`
apk add bash curl git musl-dev gcc g++ python3 strace
RUSTFLAGS="-D warnings -C target-feature=-crt-static" cargo build -p fspy --example cli     # debug
d=$(mktemp -d); cd $d; printf "import type { Foo } from './types';\ndeclare const _foo: Foo;\n" > index.ts
PATH=/src/packages/tools/node_modules/.bin:$PATH strace -f -qq -e trace=execve -o s.txt \
  /src/target/debug/examples/cli -o /dev/null /src/packages/tools/node_modules/.bin/oxlint --type-aware
grep 'bin/tsgolint", \[.*\], NULL' s.txt     # matches with the debug build, not with --release
```

## Release builds (added by musl-stack, 2026-12-12 ~18:50Z) — BLOCKER for aarch64 musl
The hypothesis holds, and **release builds already overrun musl's child stack on aarch64**; with release the overrun
is just short of `envp` but lands on the default `posix_spawnattr_t`'s `__fn` slot, so `posix_spawn(..., &fa, NULL attr,
...)` and musl's **`popen()`** from a thread with no alternate signal stack crash the child (SIGSEGV, the program never
runs) 20/20 under release NEW2, release NEW1 and the shipped preview `vp` (vite-task NEW2).

Mechanism (NEW2 03fbfbff): only the initial thread gets a runtime alternate stack (`sigsys/mod.rs:259`
`altstack::install()`; `altstack.rs:20-23,95-104`); other threads get one only if they call `sigaltstack` themselves
(`altstack.rs:114-179`). A musl `posix_spawn` child (`clone(CLONE_VM|CLONE_VFORK)`) inherits its parent thread's
altstack (the kernel resets it only for `CLONE_VM` without `CLONE_VFORK`), so a thread that never set one (libuv
pool, rayon/tokio threads in a napi addon, any `pthread_create`d thread) spawns a child with none. The kernel then writes
each SIGSYS frame on the child's 5120-byte stack, and the handler's entry stub (`sigsys/arch.rs:260-268`, AArch64)
pushes 64 bytes and calls `stack::acquire` on that same stack before switching to its private stack (`arch.rs:272`);
`stack::release` also runs there (`arch.rs:278-283`). Bytes per trapped syscall below the trapping `sp` (measured):
release **4768** = 16 frame record + 4688 `rt_sigframe` + 64 stub (acquire/release are leaves); debug **5000** (+232).
musl 1.2.6 (Alpine 3.25) `posix_spawn` frame (objdump): child stack top = frame top, `stack[]` = top-5120..top,
default attr top-5456..top-5120 (`__fn` at top-5184), `args.envp` at top-5464..top-5456. The child's deepest trap
(`__libc_sigaction`, reached when the parent has handlers installed) sits 464 bytes below the top, so it needs
464+4768 = **5232** (release, 112 past `stack[0]`, writes `__fn` = the handler's saved x23 = posix_spawn's `fa`) and
464+5000 = **5464** (debug: exactly reaches the low byte of `envp`, as observed). Release margin to `envp`: 224 bytes.
With `attr != NULL` (Rust std `Command`, so oxlint→tsgolint) the overrun hits unused memory: oxlint stays correct.

Repro (twice on VM `rwo`, aarch64 M4, kernel 7.0, node:24-alpine; `round2/musl-stack/spawnstk.c`, logs in
`round2/results/musl-stack/vm/logs/c-run1.log`, `c-run2.log`, `popen-rel.strace`):
```
gcc -O2 -o spawnstk spawnstk.c -lpthread
fspy-cli -o /dev/null $PWD/spawnstk popen thread 20    # popen("echo ran") from a pthread; 8 signal handlers set
# untracked: ok=20; release NEW2 (ctrrel, static -musl) and release NEW1: ok=0 other=20 status=139 (SIGSEGV,
# si_code=SEGV_ACCERR at the stack address of popen's file-actions object); main thread: ok=20
```
| build | popen thread | posix_spawn(&fa, NULL) thread | posix_spawn(NULL, NULL) thread | main thread (all) |
|---|---|---|---|---|
| untracked | 0/20 crash | 0/20 | 0/20 | 0 |
| NEW2 release (dynamic musl, CI flags) | 20/20 crash | 20/20 crash | 0/20 | 0 |
| NEW2 release (static musl) | 20/20 crash | 20/20 crash | 0/20 | 0 |
| NEW1 release (static musl) | 20/20 crash | 20/20 crash | 0/20 | 0 |
| NEW2 debug | 10/10 crash | 10/10 crash | 10/10 crash | 0 |
| preview `vp` 0.0.0-commit.30d9196d (as `vp run` tasks) | 20/20 crash | 20/20 crash | 0/20 | — |
Not a NEW2 regression (NEW1 identical). main (LD_PRELOAD) does not apply on musl. Hardware-independent on aarch64: the
`rt_sigframe` size is fixed by the ABI (4096-byte `__reserved`) unless records overflow it (SVE/ZA live in the child),
which only makes it worse. GitHub `ubuntu-24.04-arm` numbers: see `round2/results/musl-stack/summary.md`.

## Release builds on GitHub hardware (added by musl-stack, 2026-12-12 ~20:05Z)
Actions run 49010020428 (`wan9chi/fspy-linux-exp` 7b7ec4f, `musl-stack/ci-in.sh` / `vp-in.sh`, node:24-alpine,
fspy-cli built in the container with `-D warnings -C target-feature=-crt-static`) on **ubuntu-24.04-arm (Neoverse-N2,
sve/sve2, kernel 7.0.0-1020-azure, AT_MINSIGSTKSZ 4720)**:
- `popen thread 20` and `realfa thread 20`, run by release NEW2 fspy-cli, release NEW1 and the **preview `vp`** (as
  `vp run` tasks): 20/20 SIGSEGV for each. Untracked: 0/20. Main thread: 0/20. main (LD_PRELOAD): 0/20.
- Bytes per trap: 4768 (release) and 5000 (debug), the same as the VM. Debug oxlint shows tsgolint `envp = NULL` 20/20;
  release shows 0/20.
- x86-64 (EPYC 7763 / Xeon 6975P-C AVX-512): 1536–3728 bytes per trap, so it fits with 0.9–3.1 KiB margin and shows no
  crash. Full table: `round2/results/musl-stack/summary.md`.

## Update 22:30Z — x86-64

On x86-64 (GitHub ubuntu-24.04 runner, node:24-alpine under Docker's default seccomp, debug build with CI's musl RUSTFLAGS) `oxlint_type_aware` passes at NEW2 (step 1 ignored run 22/0). So far the debug-only NULL envp is aarch64-only; release builds were clean on both.

## NEW3 (fb9b87d8, #1117) — B8 verdict: FIXED (added by musl-stack, 2026-12-13 ~08:55Z)
Each cell is N=20, with NEW2 run in the same job as the control.
- aarch64 musl, `popen`/`realfa` from a thread:
  - NEW3 release: 0/20 crashes on VM rwo (M4) and on GitHub arm64 (Neoverse-N2).
  - NEW3 debug: 0/20 crashes on VM rwo, N2 and Neoverse-V3.
  - NEW2 release control: 20/20 crashes; NEW2 debug control: 20/20 crashes.
- tsgolint `envp = NULL`: NEW3 debug 0/20 everywhere, against 20/20 for NEW2 debug (Neoverse-V3).
- x86-64 margin is unchanged (Xeon AVX-512: 3520 bytes per trap, +1120 margin).

Why it is fixed: musl's `posix_spawn` blocks every signal bit around the clone, so #1117 lends that thread a runtime
alternate stack, and the child inherits it.

Residual: a hand-rolled `vfork`/`clone(CLONE_VM)` child whose parent masked with musl's `sigfillset` (all bits but
32–34) gets no lend and still takes 4768 bytes on its own stack.

Cost: about 350 KiB of virtual memory, 2 maps and about 12 KiB of RSS per thread that ever blocks every signal. The
stacks are kept and reused: 64 threads cost +22.6 MiB VmSize, +138 maps and +0.8 MiB RSS, and a second wave adds
nothing. Details are in `round2/results/musl-stack/summary.md` § "NEW3 re-check".

## Update 2026-12-13: fixed at NEW3 (fb9b87d8, #1117 thread-altstack on #1118)
In one `node:24-alpine` container on GitHub `ubuntu-24.04-arm` (kernel 7.0.0-1020-azure, Docker default seccomp), I
ran the debug `cargo test -p fspy --test oxlint -- --ignored --exact oxlint_type_aware` 10 times per build, with the same
node_modules and CI's musl RUSTFLAGS:

| build | pass |
|---|---|
| NEW3 fb9b87d8 | **10/10** |
| NEW2 03fbfbff (control) | 0/10 (same symptom: tsgolint's shim searches the default `/sbin:/usr/sbin:/bin:/usr/bin` for `node`) |

The single debug ignored run on VM rwo (`node:24-alpine`, aarch64) also passes it at NEW3: 22/22 ignored tests.
NEW3 fixes this; it was the B8 class (#1117 lends an alternate stack to posix_spawn/vfork children).
Logs: `round2/results/envs/NEW3-arm-e1-main/step1/oxlint-rep-*.log.gz`, `NEW3-aarch64-vm/e1-out/step1/test-ignored.log`.
