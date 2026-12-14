# fspy Linux backend — round 2: ship readiness (plan)

Follow-up to the real-world round in `$EXP/` (PLAN.md, REPORT.md). This file replaces the two drafts
`NEXT-ROUND.md` (environments) and the first `ROUND-2.md` (verify the fixes). Updated 2026-12-13 once both fixes were
confirmed in the stack.

**Ship rule.** If every criterion in §10 passes, under the decisions in §1 (all accepted 2026-12-13), the stack ships
as the Linux backend of `vp run`. Nothing is left to decide afterwards. Whatever this plan doesn't test is listed in §11
with the reason it doesn't affect the decision.

**NEW4 amendments (2026-12-13 ~22:45Z, from `round2/NEW4-PLAN.md` §4).** The build under test is now NEW4
`5a449ad8` (stack #1121), where #1106 and #1117 are gone; "NEW2" in §3–§10 reads as the build under test. Each edit
below rests on a decision in `DECISIONS.md` (`# Round 2`):
- the user's B6 and aarch64-musl B8 decisions (~16:50Z, quoted);
- D4 obsolete, the supervisor's inference from those two;
- the blocker rule (17:07Z);
- the approved NEW4 plan (17:34Z).
- D4 is obsolete (§1), and §4.1 loses its D4 row.
- Criteria 2 and 8 also exclude B6 (`KNOWN_B6`) and B8 on aarch64 musl (`KNOWN_B8`).
- Criterion 6 is informational under the blocker rule, which is stated in §10's preamble along with the documented
  limits.
- Criterion 11: arm64-musl is best effort.
- A1, A3, A4 and A5 measure B6's reach; criterion 1 says so too.

## Where round 1 left off

Round 1 tested the stack up to #1105 (`e6699521`) against main's LD_PRELOAD backend:
- ~1,665 tracked cases from 335 repos, on aarch64 (Ubuntu 26.04, kernel 7.0) and x86-64 (Ubuntu 24.04, 6.8-azure and
  7.0-azure);
- every MISS explained;
- 1.6% overhead against main (aarch64 only);
- no mapping growth, and no false cache hits in P4.

Criterion 1 failed on three blockers:
- **B6:** a thread that frees its alternate stack without disabling it gets SIGSEGV at exit (Wasmtime in Next.js 16).
- **B4:** other processes see fspy's launcher as a traced program's `/proc/<pid>/exe` and `comm`.
- **B2:** 32-bit executables get ENOEXEC. main kills them too.

K1 (formerly B5, a Landlock exec restriction) is a known incompatibility.

### The fixes (confirmed 2026-12-13)

Both fixes are in the stack:
- **B6: #1106** (`fspy-linux/13-virtual-altstack`). It traps `sigaltstack` and virtualizes it: the kernel always gets
  a stack the runtime owns and never unmaps.
- **B4:** b4-design (`busy-wozniak-b03aaa/target/b4-design.md`), in four pieces:
  - piece 0: `FSPY_LAUNCH` as a wincode struct, in #1029;
  - **#1111** (`14-proc-comm`): `comm` and `AT_EXECFN` from the exec'd filename;
  - **#1112** (`15-proc-mm-map`): `PR_SET_MM_MAP` publishes the program's `cmdline`, `environ`, `auxv`, `stat` code
    and stack addresses and the `[stack]` label. Best effort: without `CONFIG_CHECKPOINT_RESTORE`, or under a filter
    that denies the call, they keep describing the launcher;
  - **#1113** (`16-other-exe-links`): traced observers see the program behind other traced processes' `exe` links.
    It also adds D1's note to `crates/fspy/README.md` and a changelog sentence ("Processes outside `vp run` see the
    launcher as a tracked program's `/proc/<pid>/exe`").

Heads at confirmation: #1106 `500351f3`, #1111 `872cb620`, #1112 `a19441ad`, #1113 `03fbfbff`. They sit on main
`1e28c757`, round 1's BASE.

**B6 is wider than round 1 saw.** Any SWC wasm plugin in Next.js can trigger it. Next 16's `@next/swc` runs plugins
in Wasmtime 38 and Next 15's in Wasmer 6.1. Both register a 256 KiB alternate stack per thread and unmap it without
`SS_DISABLE`, so any such thread that exits while the process keeps running crashes it. Two real triggers:
- Jest worker threads under `next/jest`, which end when the run finishes;
- tokio's blocking threads in `next build`, which exit after 10 s idle, so only a build that keeps running 10 s after
  a plugin thread goes idle crashes.

boardsesh's plugin was `@swc-contrib/plugin-graphql-codegen-client-preset` in `experimental.swcPlugins`.

**Already verified.** Gate A repeats these on NEW2 and on x86-64.
- C repros on the VM (aarch64), built at each PR:
  - B6: SIGSEGV 3/3 under NEW1, `ok` 3/3 from #1106 on.
  - `comm`: `fspy_preload_…` through #1106, the program from #1111 on.
  - A traced observer's `exe`: the launcher through #1112, the program at #1113.
  - An untracked observer's `exe`: still the launcher (D1).
- Real tools on the VM:
  - Jest `workerThreads` with an SWC plugin, Next 16.4.6 and 15.5.29: NEW1 SIGSEGV 20/20, #1106 `ok` 20/20.
  - `next build` with an SWC plugin and a page that takes 12 s to generate: NEW1 SIGSEGV, #1106 passes.
  - a script that starts a child and looks it up with ps-list 9: NEW1, #1111 and #1112 return
    `fspy_preload_<hash>`, #1113 finds `node`.
- Two e2e cases in `crates/vt_bin/tests/e2e_snapshots`, each in the first PR that fixes its case. Each fails on the
  VM with its fix reverted (exit 139; the launcher's name) and passes in CI:
  - `jest_worker_threads_swc_plugin` (#1106): run, hit, edit the test file, miss. It runs on Linux gnu and musl,
    macOS and Windows x64. It is skipped on Windows ARM64, where Next 15's SWC build has no plugin runner.
  - `ps_list_finds_started_process` (#1113): Linux gnu, macOS and Windows x64. It is skipped on musl, where BusyBox
    `ps` ignores ps-list's options, and on Windows ARM64, where ps-list's helper is x64-only.
- Stack CI green at those heads, including the ignored (Node) tests. On Windows x64,
  `vitest_browser_firefox_runs_with_its_sandbox` timed out once at 60 s at `03fbfbff` and passed on rerun in 5 s.
  It is being investigated separately.

**Decisions taken (2026-12-13):** all six in §1 are accepted. D2's error and D6's fallback are follow-ups: they block
neither the run nor the release, and NEW2 doesn't wait for them.

Both fixes change code that runs in every traced process:
- every exec now carries a new `FSPY_LAUNCH` format and calls `PR_SET_NAME` and `PR_SET_MM_MAP`;
- every `sigaltstack` call traps;
- every `SA_ONSTACK` handler runs on a stack the runtime owns.

What still needs an answer:
1. Do the fixes hold on the real projects that hit them (boardsesh, palot), on NEW2 and on x86-64? (§3)
2. Do they break anything that worked in round 1? (§4, §5)
3. Does the backend hold where round 1 never ran it? musl, old and mid-range kernels, stock container profiles,
   other hardware. (§6)
4. Do the shipped `vp` binaries, with fspy inside, behave like the test builds on every Linux target? (§8)
5. Is overhead acceptable on both architectures? (§7)

## 0. Ground rules

Round 1's ground rules apply unchanged (PLAN.md §0, the security section, §8 known context). In short:
- unattended; every judgement call goes in `DECISIONS.md`;
- no changes to vite-task code, no pushes to `voidzero-dev` repos, no PR comments;
- downloaded data is untrusted (Python `-I`, scripts outside the clones);
- nothing private goes into `wan9chi/fspy-linux-exp`.

Changes for this round:
- **Files:** round 2 works in `$EXP/round2/` (`state.json`, `LOG.md`, results, `ROUND-2-REPORT.md`).
  Round 1's files stay as they are. Judgement calls go under `# Round 2` in `DECISIONS.md`. The repro scripts used to
  confirm the fixes are in `round2/repros/` and b4-design is `round2/b4-design.md`.
- **One write to vite-plus (the user's OK, 2026-12-13):** for the preview build, the run may push the commit that
  repins every vite-task crate to NEW2 to PR 3113's branch, remove and re-add its `preview-build` label, and rerun
  failed jobs of that build. Nothing else in `voidzero-dev/vite-plus`: no comments, no other branches or PRs.
- **Machines:** the VM `rwo`, a second lima VM per extra kernel (Rocky 8, Ubuntu 22.04), containers on `rwo`, one
  codespace on `wan9chi/fspy-linux-exp`, and Actions in that public repo, including `ubuntu-24.04-arm` runners and
  KVM guests on x86-64 runners.
- **Old-kernel coverage boots real kernel images.** No seccomp tricks that return ENOSYS to imitate an old kernel.
  Filters that deny a call are used only to test fspy's own degraded paths (§4.2, §4.5).

## 1. Decisions (accepted 2026-12-13)

These can't be measured; each sets a pass/fail criterion. All six were accepted as below. D2's and D6's actions are
follow-ups that block neither the run nor the release, so the round checks today's behaviour for both: the task fails
visibly and nothing is cached.

| # | Question | Decision | What the round checks |
|---|---|---|---|
| D1 | B4's residual: untracked observers still see the launcher as `/proc/<pid>/exe`. They include `pidof /path` or `killall /path` run outside `vp run`, `gdb -p`, `perf`, `lsof`, audit and EDR. The only complete fixes are backend redesigns (b4-design open question 3). | Accept and document it. #1113 already adds the README note and the changelog sentence | §4.3: no corpus repo depends on looking up a traced process by executable path from outside the task tree |
| D2 | K1 (Landlock exec restriction): ship fail-closed as is, or first make the failure explain itself | Ship fail-closed as is. Follow-up, not blocking: when the launcher's exec fails with EACCES, report that fspy's launcher was denied, possibly by a sandbox such as Landlock, and add a README note | A8: the K1 repro fails the task as in round 1 and nothing is cached; the message is recorded for the follow-up |
| D3 | B2 and other 32-bit code: i386 exec gets ENOEXEC (main SIGSYS), AArch32 untested, i386-ABI syscalls from a 64-bit process are not traced | Accept, same as main. Documented by the changelog, which says tracked programs must be native 64-bit ELF executables | A11: the behaviour is unchanged |
| D4 | **Obsolete (NEW4; the supervisor's inference from the user's B6/B8 decisions, DECISIONS ~16:50Z, approved through the NEW4 plan at 17:34Z).** #1106 is gone from the stack, so these limits no longer exist. Was: #1106's listed limits: the program's `SA_ONSTACK` handlers run on the runtime's stack, Go makes one extra trapped call per signal, a vfork child's `sigaltstack` changes the parent's record, fork children don't reuse inherited stacks | Was: accept, provided no probe or real case fails because of them | Nothing (obsolete) |
| D5 | Signals and cancellation: round 1 left them out | Include the backend's side: signals delivered to a traced tree (§4.4). `vp run`'s own cancellation logic is unchanged by the backend and stays out | §4.4 |
| D6 | A temp dir mounted `noexec`. The launcher is written to `$TMPDIR/vp_run-<uid>/` (`at_user_temp_dir` in `vt_materialized_artifact`) and the kernel must exec it, so every traced spawn fails with EACCES. The stack has no fallback. main's preload library sits in the same dir, but there the loader skips a library it can't map and the task runs untracked. Hardened hosts (CIS profiles) and containers with a `noexec` tmpfs set this up | Ship as is, although main runs such tasks untracked and NEW2 fails them. Follow-up, not blocking: when the launcher can't be exec'd from the temp dir, try an exec-allowed per-user dir (under `$XDG_CACHE_HOME` or `~/.cache`). If that also fails, run the task untracked and report tracking incomplete, as `SeccompInstallFailed` does, so the cache isn't updated | A12: traced tasks fail with an error and nothing is cached |

## 2. Inputs

- **NEW2:** #1113 at `03fbfbff`, pinned (the user, 2026-12-13). Commits that land on the stack later are out of scope
  for this round; after the report, a short check of the difference covers them.
- **BASE:** the main commit the stack is based on, `1e28c757` (round 1's). If the stack is rebased, use the new base.
- **NEW1:** round 1's `e6699521`, kept as `fspy-cli-new1`. It attributes changes: a case that differs from round 1 is
  rerun under NEW1.
- **Per-PR builds:** fspy-cli at #1106, #1111, #1112 and #1113 (`~/exp/bin/fspy-cli-<branch>` on the VM; build the
  same on the codespace). A NEW1-vs-NEW2 difference is bisected to one PR with them.
- **Preview build:** vite-plus with every vite-task crate pinned to NEW2 (PR 3113's mechanism, repinned by the run
  under §0's one write), for every Linux target vite-plus publishes. Record the list at setup; expected x64/arm64 ×
  gnu/musl.
- **Reference results:** round 1's per-case classes, explained groups G1–G14 (`explained.json`) and pinned commits.

## 3. Gate A — the blockers and earlier fixes (≈ 2.5 h; stop the round if anything fails)

Run each item untracked, under NEW2 and under main, on aarch64 (VM) and x86-64 (codespace) unless noted. Pass means
NEW2 behaves as untracked. Items marked † already passed on the VM at the confirmed heads ("The fixes" above). They
run again on the round's own builds and on x86-64, which hasn't run them.

| Item | What | Where | Pass |
|---|---|---|---|
| A1 † | B6 C repro (`findings/B6-freed-altstack.c`) | both | Measure reach (NEW4: B6 is a documented limit). Was: NEW2 prints `ok` |
| A2 | The fspy test suites, including #1106's `altstack.rs` and B4's `proc_identity.rs`; the vt_bin e2e suite with ignored tests, which has the two new cases | both (CI covers x86-64 glibc and musl, not aarch64 Linux) | pass |
| A3 | boardsesh/boardsesh c1-typecheck (Next 16.4.6, SWC plugin in Wasmtime 38), 6 runs on a quiet machine | codespace, where it crashed | Measure reach (NEW4). Was: 6/6 (round 1: 0/4) |
| A4 † | B6 with real tools beyond the e2e case: the Jest repro (`round2/repros/b6jest*.sh`) with Next 16.4.6 and with 15.5.29, 20 runs each; `next build` with an SWC plugin and a 12 s page (`round2/repros/b6next*.sh`), 3 runs. A timed trigger is fine here; only the e2e tests must not depend on timing | both | Measure reach (NEW4). Was: all `ok` (NEW1: all SIGSEGV) |
| A5 | Every round-1 case that ran Next.js 16 (39 cases on 30 repo-machine pairs, only boardsesh crashed), plus every corpus case the B6 scan (§4.3) flags: SWC plugins, or Next's SWC in Jest worker threads | where each ran | Measure reach (NEW4). Was: same classes as round 1; flagged cases as untracked |
| A6 † | B4 checks table from b4-design: `readlink exe`, `comm`, `pgrep -x`, `pidof /path`, `killall`, ps-list 9 (`round2/repros/b4pslist.sh`), the palot-style scan, `process.title` → `cmdline`, `FSPY_LAUNCH` gone from `environ`, exec through a sibling's `/proc/<pid>/exe` | both | traced-observer rows as untracked; the untracked-observer `exe` row shows the launcher (D1) |
| A7 | ItsWendell/palot c2-test (the real B4 case), 3 runs | codespace | 3/3 |
| A8 | K1 repro (`findings/B5-landlock-exec.c`) | codespace | the task fails as in round 1, with an error rather than a hang or a crash; nothing cached; message recorded (D2) |
| A9 | Earlier fixes: D (`/proc/self/exe`, ELOOP for NOFOLLOW exec), A and #1104 (Firefox/Chromium seccomp, TSYNC rejected), B (vfork leak), with the repros in `~/edge-research` on the VM. A Chromium-sandbox case that breaks only under new is a blocker (round-1 §8) | both | as before the fixes |
| A10 | Preview build: `vp run` on a small cached task in a fresh repo, run twice (miss then hit), on every Linux target (§8 has the machines) | all targets | hit on the second run; no tracking-incomplete message |
| A11 | B2 repro (`findings/B2-mk-i386.py`) | codespace | unchanged (D3) |
| A12 | `TMPDIR` on a `noexec` tmpfs; fspy-cli and the preview `vp run` on a cached task | both | the task fails with an error rather than a hang or a crash; nothing cached; with an exec-allowed `TMPDIR` the next run misses and the one after hits; message recorded (D6) |
| A13 | Stack CI at NEW2, read only (`gh` queries; no reruns or other writes) | CI | every Linux job green at `03fbfbff` (glibc, musl, including the ignored tests). A failing job on another platform is logged in `DECISIONS.md` with its log excerpt and doesn't stop the round. The Windows x64 Firefox timeout is a known flake under separate investigation |

A failure goes straight to triage with a repro. The round doesn't continue until it is fixed in NEW2 and Gate A rerun.

## 4. Gate B — what the fixes and the integration could break (≈ 4 h)

### 4.1 `sigaltstack` virtualization (#1106)

Synthetic probes, untracked vs NEW2 (vs main where it runs), on both architectures; musl versions in E1 (§6):

| Probe | Why | Pass |
|---|---|---|
| Rust stack overflow on the main thread and on a spawned thread | std's `SA_ONSTACK` SIGSEGV handler now runs on the runtime's stack | same "has overflowed its stack" message and SIGABRT |
| Go: many goroutines busy for ~10 s (async preemption, SIGURG); esbuild bundling a mid-size app; TypeScript 7's tsgo on a real repo | Go installs a stack per M and calls `sigaltstack` in its handlers | same output; cost in §7 |
| ASan-built C program, with and without a deliberate overflow | ASan unmaps whatever stack a query reports | same report / clean exit |
| Thread churn: 20,000 short threads in sequence, each registering and freeing an alt stack | stacks are reused after the owner exits | no crash; peak maps ≤ untracked × 1.5 + 200 |
| 64 threads registering and disabling alt stacks in a loop while signals arrive, 5 runs | lock-free list, takeover after `tgkill` ESRCH | no crash, no hang |
| A parent with 32 threads forks 500 children that make trapped calls and exit | fork children don't reuse inherited stacks | children run; maps bounded |
| Nested `SS_AUTODISARM` stacks set from a handler; `SS_ONSTACK` reported to a handler on the runtime's stack | Go adopts the reported stack | as untracked |
| Boehm GC with `GC_register_altstack`; a .NET hello world | B9 (NEW2, NEW3) | as untracked |

NEW4: #1106 is gone, so these probes check signal-stack handling without virtualization. The vfork-`sigaltstack` row
(D4 only) is dropped, and the Boehm row's "or recorded under D4" with it (D4 obsolete, §1).

### 4.2 `/proc` identity (piece 0, #1111, #1112, #1113)

| Probe | Why | Pass |
|---|---|---|
| `ps`, `top`, `pgrep`, the `stat` and `status` names, for dynamic, static, `#!` and long-named (> 15 bytes) programs and `fexecve` | #1111 | as untracked (b4-design table) |
| `cmdline` after `process.title` and an in-place argv rewrite; `environ` | #1112 | as untracked; no `FSPY_LAUNCH` |
| `/proc/self/auxv` vs `getauxval`; `stat` `startstack` inside `[stack]` | #1112 publishes both | consistent |
| Run under an extra filter that fails `prctl(PR_SET_MM, …)` with EPERM | sandboxes, kernels without `CONFIG_CHECKPOINT_RESTORE` | program runs; only `comm` fixed; record what a traced observer sees as its `exe` |
| A traced observer `readlink`s, `stat`s, opens and execs another traced process's `/proc/<pid>/exe` and `/proc/<pid>/task/<tid>/exe`, in a loop from the moment it spawns the process | #1113's lookup shows the launcher until the child publishes with `PR_SET_MM_MAP` | the program from the child's first output on; record how long the launcher shows before that |
| The same lookups on an untraced process, a process that has exited, and a zombie | #1113's other paths | as untracked |
| Node `process.title`, a pm2-style process list, `gdb -p` attach | real readers of `/proc` | as untracked, except D1's residual |
| A program path near `PATH_MAX`, with `:` and non-UTF-8 bytes; 20 levels of nested exec | piece 0's format | runs; access set equals NEW1's |

### 4.3 Static scans: who looks up processes (D1), who runs SWC plugins (B6)

Static scans of every corpus checkout (on the VM, as untrusted data, Python `-I`, nothing executed).

**B6 scan,** run at setup (minutes) so A5 includes its cases:
- `swcPlugins` in Next.js configs; `experimental.plugins` in `.swcrc` files and in swc options passed to `@swc/jest`,
  `swc-loader` or `unplugin-swc`;
- dependencies on `@swc/plugin-*` and `@swc-contrib/*`;
- Jest configs with `workerThreads: true`, especially with `next/jest`.

**Process lookup scan (D1's check),** with Gate B:
- `/proc/` together with `exe`, and `readlink` on `/proc`;
- `pgrep`, `pidof`, `killall`, `pkill`, `ps -C`;
- the `ps-list`, `find-process`, `process-exists` and `fkill` packages, and `process.title`.

ps-list 9 on Linux reads `/proc/<pid>/exe` and names each process after it, so a lookup from inside the task tree is
fixed by #1113 (the `ps_list_finds_started_process` e2e case). For each hit, record whether the lookup stays inside
the task tree (fixed by #1113) or reaches processes started outside it (D1's residual). Every corpus case with a hit
runs in §5. Pass: no hit depends on the residual in a way that changes a task's result.

### 4.4 Signals delivered to a traced tree (D5)

Each scenario runs untracked, under NEW2 and under main, on both architectures:
- a `vp run` of a cached multi-process task (a Node build with workers, a Go tool, a shell pipeline) gets SIGINT to
  its process group mid-run, as Ctrl-C does;
- the same with SIGTERM to `vp`;
- SIGKILL to one child of the tree;
- SIGSTOP and SIGCONT to the group.

Pass:
- same exit statuses as untracked;
- no process left behind (compare the tree before and after);
- the task's output files the same.

### 4.5 Integration with `vp run`

With the preview build's `vp` on aarch64 and x86-64:
- **Cold-start race:** 8 `vp run` processes start at once in the same TMPDIR, without a launcher file, 20 times.
  Pass: no failure; one launcher file.
- **Nested trackers:** `vp run` inlines nested `vp run` commands, so nesting happens only when a traced task starts
  another tracker as a process: fspy-cli under `vp run`, `vp run --dry-run` inside a task, and NEW1's fspy-cli under
  NEW2's and the reverse (a repo-local `vp` older or newer than the global one). This exercises the launcher's
  nested mode, which keeps the outer filter and signal mask. Pass: tasks succeed and each level records the same
  accesses as when run alone.
- **Seccomp unavailable:** under a filter that denies `seccomp()` and `prctl(PR_SET_SECCOMP)`. Pass: the task runs,
  `vp run` reports tracking incomplete and doesn't update the cache.
- **Long and odd paths:** a repo path with spaces, non-ASCII and non-UTF-8 bytes, and a path near `PATH_MAX`. Pass:
  same accesses as NEW1 with fspy-cli; cache hit on rerun.

### 4.6 Mechanism matrix (also run in each environment of §6)

Each item runs untracked, under NEW2, and under strace (`-f -e trace=%file,execve`). new's CSV is compared with
strace's paths for tracked syscalls, and exit status and output with untracked. Where main runs, it runs too.
- binaries: static and dynamic, glibc and musl; PIE and non-PIE; a `#!` script; exec through a relative path,
  `execveat`/`fexecve`, a symlinked interpreter
- process creation: `posix_spawn`, `vfork`, `fork`+`exec`, `clone3` (Rust `std::process`), Node `child_process`
  spawn/fork/exec, `worker_threads`
- runtimes with their own signal handling: Go (esbuild), Bun, Python
- nested seccomp: headless Chromium with its sandbox on (user namespaces + seccomp-bpf); a process installing its own
  filter with and without TSYNC
- heavy filesystem: `git status` and `git clone` of a mid-size repo; `pnpm install` and `yarn install` into an empty
  store
- ENOSYS paths (real old kernels only): code that tries openat2, faccessat2 and clone3 first; the fallback calls must
  be recorded
- known gaps, expected failures: the i386 exec (x86-64 hosts), K1, a `noexec` temp dir

## 5. Differential re-sweep (≈ 8 h, unattended, machines in parallel)

- **Corpus:** the same repos, commits and overrides as round 1 (REPORT appendix: 335 repos), with round 1's modes and
  NEW2 in place of new. Round 1's VM, codespace and Actions shards keep their repos.
- **Added:**
  - an Actions shard on `ubuntu-24.04-arm`: real arm64 server hardware (Neoverse, SVE), which round 1 never ran;
  - Node 26 for 20 repos that pass on Node 24;
  - every case §4.3 flagged.
- **Order:** the cases for §4's mechanisms first (Next.js builds, cases the B6 scan flagged, tsgo typechecks, esbuild
  and Rust-tool builds with worker threads, cases the process lookup scan flagged), then everything else.
- **Per-case comparison with round 1** (`compare-rounds.py`):
  - same class set: fine;
  - PASS before and BREAK, CRASH_SIG, FLAKY or MAPS now: rerun the case under NEW1 on the same lane the same day. If
    NEW1 passes, it is a fix regression and a blocker. If NEW1 also fails, it is drift (registry, network, time) and
    goes on the drift list with evidence.
  - MISS: match against round 1's groups G1–G14 automatically (same path shape, same case); only new groups need
    triage.
  - a new ENV_FAIL: same treatment as drift.
- **Access-set identity, NEW1 vs NEW2,** on a fixed sample of 100 tracked cases (both architectures), one run each,
  same lane, back to back. The only expected difference is paths that traced observers reach through another
  process's `exe` link (#1113). Anything else is triaged.
- Round 1's thresholds for MAPS, SLOW and NOISE apply.

## 6. Environments

Purpose: does the backend's machinery hold outside Ubuntu on 6.8 and 7.0? Working at the syscall level removed
glibc-version skew (no libc symbols are hooked), so another glibc distro adds little. What still varies:

| Environment | What can break |
|---|---|
| musl | the launcher handing off to musl's loader (`PT_INTERP`); the `SIGSYS` handler next to musl's signal masks and stacks (`posix_spawn` runs the child on a separate stack, `vfork`); musl's different syscalls (`open`, not `openat`); #1106's stacks with musl threads |
| Old kernel | ENOSYS fallbacks: no openat2 (5.6), faccessat2 (5.8) or clone3 (5.3); older seccomp and signal-delivery code; a much older glibc (2.28); #1112's `PR_SET_MM_MAP` validation (4.18 also requires `start_data < end_data` and `brk` above `end_data`) |
| Mid-range LTS kernel | between round 1's 6.8 and E2's 4.18; the kernels most self-hosted runners and WSL2 users have |
| Stock container profile | new's filter stacked on the container's; calls the profile denies push programs down other paths (clone3, user namespaces for Chromium); `PR_SET_MM_MAP` and `CONFIG_CHECKPOINT_RESTORE` in containers |
| Other hardware | larger signal frames (SVE on Neoverse), other CPU vendors |

| # | Environment | Where | Notes |
|---|---|---|---|
| E1 | Alpine (musl), official `node:24-alpine` | containers on `rwo` (aarch64, the musl CI repro rig, `nerdctl`) and on the codespace (x86-64) | fspy-cli built for `*-unknown-linux-musl`; main isn't available, so classify from untracked vs NEW2 plus strace |
| E2 | Rocky Linux 8 (kernel 4.18, glibc 2.28), on its own kernel | a second lima VM from the Rocky 8 image (aarch64); for x86-64, a Rocky 8 KVM guest on an Actions runner | Node 22/24 support Linux from 4.18 and glibc 2.28, the oldest system `vp run` can meet |
| E3 | containerd/Docker stock default seccomp profile, unmodified, not `--privileged` | glibc image (`node:24-bookworm`) on `rwo` and on the codespace; an SELinux-enforcing Fedora VM if cheap | record what the profile does to clone3 and unshare |
| E4 | Ubuntu 22.04 on its GA 5.15 kernel | a lima VM (aarch64); a KVM guest on an Actions runner (x86-64) | mid-range LTS |
| E5 | arm64 server hardware | the §5 `ubuntu-24.04-arm` shard | covered by the sweep; Gate A A1, A6 and §4.1 run there too |

x86-64 guests for E2 and E4 need `/dev/kvm` on the Actions runner; check it at setup. If it's missing, run the same
images under qemu TCG on the codespace. That's too slow for real cases, so x86-64 then gets steps 1–3 below and the
real cases run on aarch64 only.

RHEL kernels carry backports, so the version number is not proof. At the start of E2 and E4, run a probe that calls
openat2, faccessat2, clone3 and statx directly and records which return ENOSYS; put that in the report.

Node 24's official binary needs glibc 2.28, which Rocky 8 has. Some native prebuilds need a newer glibc or have no musl
build; record those repos as ENV_FAIL with the package name and pick a replacement from the soak's PASS list.

Before E1/E3, check what CI already covers and extend rather than duplicate it. The musl job runs
`cargo test -- --ignored` in a container, so the fspy suites and `jest_worker_threads_swc_plugin` already run on x86-64
musl on every push. If it uses Docker's default profile, part of E3 is exercised too.

### Per environment

1. **fspy's own tests** (minutes): `cargo test` for the fspy crates on that environment's build (the musl target on
   E1). They cover every tracked syscall, the exec styles, static binaries, and fixes D, A, #1104, B, #1106 and B4.
2. **Gate A items A1, A4, A6, A9,** and the §4.1 and §4.2 probes (on E2 and E4, record whether `PR_SET_MM_MAP`
   succeeds with the launcher's values).
3. **The §4.6 mechanism matrix** (~30 min).
4. **Real cases** (~1–2 h): the 27 below. They were picked from the soak's clean PASS cases on the VM (no
   MISS/MAPS/BREAK/FLAKY/MAIN_FAIL), spread over package manager, Node major, task kind and native toolchain.
   ✕ = also passed on the x86-64 codespace. Commits are pinned in the soak's `repo.json`, and each case's soak result
   is the reference.

| Repo | Case | PM | Node | Kind | Why |
|---|---|---|---|---|---|
| ueberdosis/tiptap | c1-build | pnpm | 24 | build | large monorepo build ✕ |
| cloudflare/kumo | c3-build-kumo | pnpm | 24 | build | ✕ |
| dineug/erd-editor | c1-build | pnpm | 22 | build | Node 22 ✕ |
| paperboytm/spool | c3-build | pnpm | 22 | build | Node 22, short ✕ |
| chenxin-yan/crust | c6-check-types-task | pnpm | 24 | typecheck | ✕ |
| pingdotgg/t3code | c4-typecheck | pnpm | 24 | typecheck | ✕ |
| usekaneo/kaneo | c4-typecheck | pnpm | 24 | typecheck | ✕ |
| TypeCellOS/BlockNote | c3-test | pnpm | 24 | test | Vitest workers ✕ |
| xaviergonz/mobx-keystone | c4-mobx-keystone-test | pnpm | 24 | test | ✕ |
| wobsoriano/vitest-canvas-mock | c2-test-ci | pnpm | 24 | test | native canvas addon ✕ |
| cloudflare/vinext | c5-vinext-cloudflare-test | pnpm | 24 | test | workerd/miniflare native binary (glibc-only: ENV_FAIL on E1 expected) ✕ |
| klink-ing/squircle | c2-klinking-squircle-test-browse | pnpm | 24 | test | Playwright Chromium |
| stefvw93/weft | c4-test-browser | pnpm | 24 | test | browser tests |
| langgenius/dify | c4-lint-tss | pnpm | 24 | lint | ✕ |
| dmmulroy/overseer | c5-check | pnpm | 24 | lint | ✕ |
| pingdotgg/t3code | c2-knip-check | pnpm | 24 | lint | knip ✕ |
| gajus/zod-compiler | c1-ci | pnpm | 24 | other | full CI chain ✕ |
| videojs/video.js | c4-videojs-sandbox-setup | pnpm | 24 | other | ✕ |
| raylee-ai/lancer | c1-ensure-electron | pnpm | 24 | other | downloads and execs Electron ✕ |
| evcc-io/evcc | c3-lint-tsc | npm | 24 | typecheck | ✕ |
| WatsonC-hub/sensor_admin | c5-devBuild | npm | 24 | build | ✕ |
| cloudflare/sandbox-sdk | c4-examples-check-bundles | npm | 24 | build | ✕ |
| frontsail-ai/aspicio | c1-test | bun | 24 | test | Bun runtime |
| cabinet-fe/ultra-ui | c2-build | bun | 24 | build | Bun |
| yielded-dev/agent | c6-typecheck | bun | 24 | typecheck | Bun |
| allure-framework/allure-js | c1-build | yarn-berry | 24 | build | Yarn PnP/berry ✕ |
| Tencent/cherry-markdown | c4-typecheck | yarn-berry | 24 | typecheck | ✕ |

Plus boardsesh c1-typecheck (A3) in every environment where Next.js runs.

Method: the harness from the public repo:
- `setup-machine.sh` per environment;
- `lane.py prep SLUG --lane L`, then `lane.py case SLUG CASE --lane L --modes untracked,new1,main,new2` (drop `main`
  on E1);
- `analyze.py case DIR` with the final rules.

On E1, without main:
- classify from untracked vs NEW2 (BREAK, CRASH_SIG) and new1 vs new2 (NOISE);
- cross-check 5 cases with strace (`cs-trace.py`-style);
- skip MISS bucketing.

Pass: no BREAK or CRASH_SIG caused by NEW2 (known exceptions: setuid/sudo under NO_NEW_PRIVS, i386 exec, K1, a `noexec`
temp dir),
new1 = new2 up to noise, and the same classes as the soak reference.

## 7. Timing (P3)

- **VM (aarch64) and codespace (x86-64)**, each a quiet machine, one after the other or at the same time (different
  machines). x86-64 is new; round 1 measured aarch64 only.
- **Cases:**
  - round 1's 59;
  - about 10 whose main work is Go (tsgo typecheck, esbuild-heavy builds) or many threads (Next 16 builds).
- **Modes:** untracked, NEW2, main and NEW1. The fixes' own cost shows up (NEW2/NEW1) as well as the total
  (NEW2/main).
- Before timing, run each repo's earlier cases once, so cases that need earlier outputs don't fail (8 of round 1's
  59 did).
- **Pass:** geomean NEW2/main ≤ 1.10 and no case above 1.25, on each architecture. A case above 1.10 NEW2/NEW1 is
  investigated; a Go-heavy one goes under D4.

## 8. Release artifacts and cache end to end (P4)

The preview build's `vp` uses fspy internally, so this phase tests what users install.

- **Targets:** every Linux target vite-plus publishes. arm64 gnu runs on the VM, x64 gnu on the codespace, and the
  musl targets in Alpine containers on each. If arm64 gnu also runs on the arm Actions shard, that counts as a second
  machine.
- **Repos:** every round-1 caching repo with a valid run: round 1's 15, plus those that failed only because of the
  preview's TypeScript or vite resolution, if the new preview fixes that. Add caching repos from the corpus until each
  architecture has at least 40 valid repos.
- **Runs:** round 1's four:
  1. cold;
  2. unchanged: every task hits;
  3. a comment appended to a source file a task read: every reader misses;
  4. a new file in an unrelated directory: no new misses.
- **Pass:** no false hit, every false miss explained, no unexpected "tracking incomplete" on any target.

## 9. Harness changes before starting (round 1 lessons)

- **Timing:** per-lane run tags and the task's exit status (done, public repo `5aedef3`). TMPDIR cleaned per repo in
  timing lanes too.
- **Copies:** every script copied to a machine is checked by size and hash after the copy. Round 1 ran two scripts
  that had been copied as 0 bytes while the disk was full.
- **Watchers:** a Monitor's pipeline must end in a line-buffered stage (no trailing `cut`), and every wait has a timeout
  that reports. Round 1 sat idle for 3 h after a watcher exited silently.
- **Disk:**
  - the prune guard runs from the start on every machine;
  - `~/exp/tools` caches are cleared before the round;
  - free space is checked before each phase (round 1's VM disk filled up several times).
- **Analyzer:** `compare-rounds.py` and the automatic G1–G14 matcher (§5).
- **Reclassify** all results with the final analyzer before aggregating, as round 1 did at the end.

## 10. Release criteria (all must pass to ship)

**Blocker rule (the user, 2026-12-13 17:07Z; DECISIONS `# Round 2`):** "Blockers must come from real projects." A
failure that only a synthetic repro or probe triggers is a documented limit or a follow-up, not a blocker. A probe
failure becomes a blocker only if a real project hits the same failure: a corpus case, the sweep, E1/E3 real cases,
P4 repos, or the A-rows built on real tools. When a probe fails, the round looks for a real trigger and reports it.

**Documented limits (not blockers; NEW4 plan §1 and §1b, approved 17:34Z):**
- B6 (`KNOWN_B6`): a program unmaps its own alternate stack while it is still registered. Any runtime that does this
  triggers it; Wasmtime < 48 (Next 16) and Wasmer 6.1 (Next 15) do, and Next.js ships them through 16.5.1. The user ruled it a program bug and out of scope.
- B8 on aarch64 musl (`KNOWN_B8`): musl's `posix_spawn`/`popen` child overflows its 5 KiB stack. aarch64 musl is best
  effort; on x86-64 musl, B8 still counts.
- The `execstack` tunable and executable-stack ELFs (round-1 item E; 0 real triggers).
- F3: fexecve `comm` before 6.14; only the `ident-names-fexecve` probe triggers it.
- §4.5 nested trackers: fspy-cli inside a traced task is refused by design. vp-in-vp, the real-world form, is the
  check.
- §4.5 long repo root (~1,000 bytes): synthetic, and a vp limit that main and released vp share.

| # | Criterion |
|---|---|
| 1 | Gate A passes on both architectures: B4 fixed on NEW2 and on the real projects, B6's reach measured (A1, A3–A5; documented limit since NEW4), earlier fixes intact, the preview build caches on every target, K1, B2 and `noexec` temp dirs fail cleanly with nothing cached (D2, D3, D6), stack CI's Linux jobs green at NEW2 |
| 2 | No BREAK or CRASH_SIG caused by NEW2 anywhere (sweep, environments, probes), except K1 (D2), the 32-bit cases (D3), a `noexec` temp dir (D6), setuid under NO_NEW_PRIVS (round-1 §8), B6 (`KNOWN_B6`) and B8 on aarch64 musl (`KNOWN_B8`). Probe-only failures fall under the blocker rule |
| 3 | No case that passed in round 1 fails under NEW2 while passing under NEW1 |
| 4 | NEW1 vs NEW2 access sets identical on the 100-case sample, apart from the #1113 paths |
| 5 | Every MISS explained (round-1 groups matched automatically, new groups triaged) |
| 6 | Informational (blocker rule): §4 probes run and every failure is triaged; a probe failure counts only when a real project hits it (criteria 2 and 8). Was: §4 probes pass, or a difference is one that D4 accepted |
| 7 | §4.3: no corpus repo depends on D1's residual |
| 8 | Environments E1–E5: no BREAK or CRASH_SIG from NEW2, except B6 (`KNOWN_B6`) and B8 on aarch64 musl (`KNOWN_B8`); `PR_SET_MM_MAP` works or degrades cleanly (4.18, 5.15, containers) |
| 9 | Overhead: geomean NEW2/main ≤ 1.10 and no case above 1.25, on aarch64 and on x86-64 |
| 10 | No MAPS growth, including the thread-churn and fork probes |
| 11 | P4 on every published Linux target (arm64-musl best effort): no false hits, every false miss explained, at least 40 valid repos per architecture |
| 12 | At least 30 passing repos on each architecture in the sweep (round 1: 160 aarch64, 286 x86-64) |

## 11. Not tested, and why it doesn't affect the ship decision

| Not tested | Why |
|---|---|
| macOS and Windows tracking | This plan covers the Linux backend; the other platforms' backends are unchanged by the stack |
| Long-running dev and watch servers | `vp run` traces only cached tasks with automatic inputs or outputs (`ExecutionMode::build` in `crates/vt/src/session/execute/mod.rs`); dev servers aren't cached |
| `vp run`'s own cancellation logic | unchanged by the backend; the backend's part, signals to a traced tree, is §4.4 |
| Kernels older than 4.18 | below Node's minimum, so `vp` can't run there |
| AArch32 code on arm64 hosts | none of the machines here runs AArch32 at EL0 (Apple silicon and the Neoverse N2 Actions runners don't); same class as i386, decided under D3 |
| 32-bit hosts | vite-plus publishes no 32-bit Linux binaries (confirm at setup from the preview build's packages) |
| gVisor, WSL1 and other non-Linux kernels | they implement Linux syscalls themselves, with different seccomp and signal behaviour. If `vp run` must support one, it needs its own smoke run; §4.5 checks that a failed seccomp install degrades to "tracking incomplete" |
| WSL2 | a real Linux kernel (Microsoft's 6.x LTS build), within the 5.15–7.0 range E4 and round 1 cover. Missing `CONFIG_CHECKPOINT_RESTORE` there would hit #1112's degraded path, which §4.2 tests |
| Other glibc distros (Debian, Fedora, Arch) | no libc symbols are hooked; containers in E3 run Debian's userland; RHEL's is E2 |
| setuid programs under NO_NEW_PRIVS | out of scope (round-1 §8); the seccomp filter requires NO_NEW_PRIVS |
| D2's error and D6's fallback | follow-ups that block neither the run nor the release (decided 2026-12-13); A8 and A12 check that both cases fail visibly and cache nothing |
| The B6 e2e case on Windows ARM64; the ps-list e2e case on musl and Windows ARM64 | the tools can't run the case there: Next 15's win32-arm64 SWC has no plugin runner, ps-list's Windows helper is x64-only, BusyBox `ps` ignores ps-list's options. The Linux backend's side is covered on musl by `proc_identity.rs`, A6 and the §4.2 probes in E1 |
| B6 in other runtimes that free an alternate stack without disabling it | #1106 fixes the mechanism, not Wasmtime or Wasmer in particular; A1's C repro and the §4.1 churn probes exercise it directly. NEW4: #1106 is gone, and B6 in any runtime is a documented limit (§10) |

## 12. Order and time

| Step | Time | Gate |
|---|---|---|
| Setup: build NEW2, NEW1, main and the per-PR builds (glibc and musl, both arches), preview build, harness changes, machines; the B6 scan | 2–3 h | – |
| Gate A | 2.5 h | stop on failure |
| Gate B (§4) and the process lookup scan | 4 h | failures go to triage; the sweep can start for unaffected areas |
| §5 sweep (VM, codespace, Actions x86-64 and arm64, in parallel), together with §6 environments (their own VMs, containers and Actions jobs) | 8–10 h | – |
| §7 timing (quiet VM and codespace) and §8 P4 | 4–5 h | – |
| Triage, report, teardown | 4 h | – |

About two days, mostly unattended.

**Done means** `ROUND-2-REPORT.md` with:
- a verdict per §10 criterion, with numbers;
- the Gate A table and the §4 probe tables;
- the round-1 comparison: every changed case explained, and the drift list;
- the NEW1-vs-NEW2 identity result;
- per environment, the exact versions (image digest, kernel, libc, seccomp profile) and the results;
- overhead on both architectures;
- P4 per target;
- the §4.3 scans and each §1 decision's check, with the messages A8 and A12 recorded for D2's and D6's follow-ups;
- teardown done.
