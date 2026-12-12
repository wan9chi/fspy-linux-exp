# Gate B probe suite (round 2, ROUND-2.md §4.1, §4.2, §4.4, §4.6)

Portable probes for the new fspy Linux backend. One driver builds what each probe needs into a work dir, runs every
probe untracked and under each fspy-cli build, and judges each tracked run against the untracked run by the rule
written in the probe's code (`rule` attribute, `judge()` method).

## Run

```sh
./run-probes.sh --bin-dir DIR --modes untracked,main,new1,new2 --out OUT [--only NAME,...] [--skip NAME,...]
                [--work WORK] [--cpus 4-7] [--repeat-failing 3] [--cc CC] [--keep] [--list]
```

- `--bin-dir`: holds `fspy-cli-<mode>` (or `fspy-cli-<mode>-musl`). A mode without a binary is skipped (e.g. no
  `main` on musl). `untracked` is always run.
- `--out`: `results.jsonl` (one line per probe, mode and run, appended), `summary-table.md` (per section: probe | rule |
  one cell per mode), `logs/<probe>/<mode>-<run>.log` (argv, status, stdout, stderr), `sets/` (normalised access sets).
- `--work`: build cache, npm deps, clones and run dirs (default `$TMPDIR/gateB-work`). The launcher goes to
  `WORK/tmp` (the driver sets `TMPDIR` there). Run dirs are deleted after each probe unless `--keep`.
- `--cpus`: `taskset -c` list for every run (keeps the suite inside a CPU budget on shared machines).
- `--repeat-failing N` (default 3): a tracked mode that fails or errors is rerun N more times.
- `--only`/`--skip` take names or `prefix*` (e.g. `--only 'sig-*,m-git*'`). `--list` prints every probe and its rule.
- `ci-gha.sh` is the wrapper used on GitHub Actions (`.github/workflows/gateb-x86.yml`): tools come from the job,
  paths from the environment (`GATEB_BIN`, `GATEB_WORK`, `GATEB_OUT`).

Verdicts: `PASS` meets the rule; `FAIL`; `D4` differs only as #1106's listed limits (accepted by D4); `KNOWN`
expected failure of a known gap (K1/D2, noexec/D6, i386/D3, `int 0x80` from a 64-bit process), failing cleanly; `SKIP` with the reason; `ERROR` harness
problem; `BASE` untracked reference (`BASE-BAD` = the probe didn't behave as designed untracked); `REF` strace run.
Nothing passes or fails on timing, except `go-preempt` (inherently ~10 s, generous timeout) and the watchdogs.

## Requirements

Always: Linux, `python3` (3.6+, standard library only), `sh`, a C compiler (`--cc`, default `cc`; glibc gcc or
musl gcc), coreutils. Everything else is optional per probe; a missing tool makes that probe `SKIP` with the reason.

| Probe(s) | Needs (beyond the above) |
|---|---|
| `rust-overflow-*`, `m-rust-command` | `rustc` |
| `go-preempt`, `sig-go-*` | `go` (any recent; builds with `CGO_ENABLED=0`) |
| `esbuild-bundle`, `m-go-esbuild` | `node`, `npm`, network (esbuild 0.28.2 from npm) |
| `tsgo-typecheck` | `node`, `npm`, `git`, network (`@typescript/native-preview` 7.0.0-dev.20260707.2, type-fest v4.41.0) |
| `asan-*` | the compiler's ASan runtime (`libasan`; usually absent with musl) |
| `boehm-gc-altstack` | Boehm GC headers and library (`libgc-dev` / `gc-dev`) |
| `dotnet-hello` | `GATEB_DOTNET` (or `dotnet` on PATH) with an SDK |
| `ident-names-static`, `ident-auxv-startstack` (static half), `m-static*` | a static libc (`libc.a`) |
| `ident-names-*` | `ps`, `top`, `pgrep` (procps or BusyBox; compared with untracked, so either works) |
| `ident-cmdline-title`, `ident-node-pslist`, `sig-node-*`, `m-node-cp` | `node` (pslist: `npm` + network for ps-list 9.0.0) |
| `ident-gdb-attach` | `gdb` |
| `m-musl-*` | `musl-gcc` (on musl hosts plain `cc` already covers musl) |
| `m-bun` | `GATEB_BUN` or `bun` on PATH |
| `m-python` | `python3` |
| `m-chromium-sandbox` | `node`, `npm`, network (playwright-core 1.63.0), `GATEB_CHROMIUM` = a Playwright Chromium executable; unprivileged user namespaces |
| `m-git-*` | `git`, network (shallow bare copy of vuejs/core) |
| `m-pnpm-install`, `m-yarn-install` | `node`, `pnpm` / `yarn` (corepack shims are fine), network; set `NODE_EXTRA_CA_CERTS` behind TLS inspection |
| `m-noexec-tmp` | `GATEB_NOEXEC_DIR` (a `noexec` mount) or passwordless `sudo mount` |
| `m-k1-landlock` | Landlock (kernel ≥ 5.13 with it enabled) and its headers |
| `m-i386` | x86-64 host (skipped elsewhere) |
| `m-int80` | x86-64 host with IA-32 emulation (skipped elsewhere) |
| every §4.6 `m-*` strace comparison | `strace` (without it only status/output are compared) |

Network is needed only while preparing (npm installs, clones); everything lands in `WORK/deps` and is reused.
Downloaded data stays in its own dirs and is never executed by the harness itself beyond the tools named above.

## What each section checks

- **§4.1** (`rust-overflow-*`, `go-preempt`, `esbuild-bundle`, `tsgo-typecheck`, `asan-*`, `altstack-churn`,
  `altstack-race64`, `fork500`, `vfork-sigaltstack`, `nested-autodisarm`, `boehm-gc-altstack`, `dotnet-hello`):
  C sources in `src/c`, Rust in `src/rust`, Go in `src/go`. Maps bounds (criterion 10): peak `/proc/self/maps` lines
  ≤ untracked × 1.5 + 200.
- **§4.2** (`ident-*`): a traced observer (`src/sh/ident-observe.sh`, run under the mode) starts a target, waits for
  its ready file and inspects it with ps/top/pgrep and `/proc`; the driver inspects it too from outside fspy (the
  `u_*` fields; an untracked observer seeing the launcher as `exe` is D1's accepted residual and noted, not failed).
  `ident-mm-denied` installs a filter that fails `prctl(PR_SET_MM)` with EPERM inside the tracked tree
  (`seccomp-wrap`). `ident-exe-race` records how long a traced observer sees the launcher before the child's first
  output. `ident-odd-paths` and `ident-nest20` compare the access set with NEW1's.
- **§4.4** (`sig-{node,go,pipe}-{int,term,kill1,stopcont}`): `sigwrap` (run under the mode) starts the workload as
  the leader of its own process group and records its exit status; the driver waits for the ready markers, signals,
  creates the `go` marker, and compares the top status, the output files and the processes left with the run's
  unique `GATEB_TAG` in their environment. For tracked modes SIGTERM goes to the workload's root process, not to
  fspy-cli (which forwards nothing).
- **§4.6** (`m-*`): each item untracked, under each mode and under `strace -f -qq -y -s 4096 -e
  trace=%file,%process,chdir,fchdir`. `lib/fsnorm.py` resolves strace's paths (dirfd `<path>`, `AT_FDCWD<cwd>`,
  tracked cwd for non-at calls), keeps only the syscalls fspy reports (open/openat/openat2/creat, stat family,
  statx, access/faccessat/faccessat2, getdents, mkdir, rename, link, symlink, execve/execveat), drops calls the
  program's own seccomp filter refused (a SIGSYS right after the call), and canonicalises both sides (parent
  dirs realpath'd, run dirs → `$RUN`, mkstemp suffixes masked). A path every strace run saw that the CSV lacks fails
  the probe, except pseudo-fs paths, unresolvable paths, fspy's launcher files and random-looking names (ignored by
  design), and paths another tracked run recorded (run-to-run variation of the program).

## Other machines

Copy this directory, put the fspy-cli builds in one dir, set `TMPDIR` to an exec-allowed local disk, and run e.g.:

```sh
export PATH=/path/to/node/bin:/path/to/go/bin:$PATH NODE_EXTRA_CA_CERTS=/etc/ssl/certs/ca-certificates.crt
./run-probes.sh --bin-dir ~/bin --modes untracked,main,new1,new2 --out ~/gateB-out --cpus 0-3
```

- Alpine/musl (E1): `apk add build-base python3 strace procps nodejs npm git go rust` as available; modes
  `untracked,new1,new2` with `fspy-cli-*-musl`; `asan-*` and `boehm-*` usually SKIP.
- Docker default seccomp (E3): run unprivileged; `m-chromium-sandbox` and `ident-gdb-attach` may SKIP/fail untracked
  (the profile blocks userns/ptrace) — those show as `BASE-BAD`, not as fspy failures.
- Rocky 8 / 4.18 (E2), Ubuntu 22.04 / 5.15 (E4): `m-syscall-avail`'s untracked row records which of openat2,
  faccessat2, clone3 and statx return ENOSYS; `ident-auxv-startstack` and `ident-cmdline-*` show whether
  `PR_SET_MM_MAP` took effect.
- `tools/show.py RESULTS.jsonl [PREFIX] [--full]` prints results compactly.
- `tools/summarize.py RESULTS.jsonl [MODES] [WIDTH]` regenerates the plan-style tables (e.g. after merging a rerun);
  `MODES` defaults to `untracked,main,new1,new2`, `WIDTH` cuts each cell's observation.
