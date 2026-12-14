# E2 (Rocky Linux 8.10, kernel 4.18.0-553.197.1.el8.r2_4k, glibc 2.28, aarch64): per-environment steps 2–4 (phase 2)

Machine: lima VM `r2-rocky8` (see `E2-env.md`: Rocky's own 4.18 kernel source rebuilt with 4 KiB pages so Apple
Silicon can boot it; the genuine 64 KiB kernel was cross-checked under TCG in phase 1). Step 1 and the
B6/B4/`PR_SET_MM_MAP`/D6/K1 part of step 2 are in `E2-step1-2.md`. Agent: envs-vm, 2026-12-12 ~17:50–20:30Z. Builds:
NEW2 `03fbfbff`, NEW1 `e6699521`, main `1e28c757` (fspy-cli built in the VM). Scripts: `scripts/`. Raw: `raw/E2-*`.

Syscall probe (`E2-probe.txt`): openat2, faccessat2, statx, close_range present (RHEL backports); **clone3 and
pidfd_open ENOSYS**. SELinux enforcing. No Landlock.

## Step 2 — Gate B §4.1/§4.2 probes, A4, A9: PASS (one cosmetic finding)

### Probe suite (`round2/probes`, modes untracked,main,new1,new2, `--repeat-failing 3`, cpus 0-3)
Same command as E4 → rc 0. Tables `raw/E2-gateB/summary-table.md`, `raw/E2-gateB/summary-60.md`, runs
`raw/E2-gateB/results.jsonl`. Worst verdict per probe:

| section | probes | main | NEW1 | NEW2 |
|---|---|---|---|---|
| §4.1 altstack (#1106) | 13 run, dotnet SKIP | 10 PASS, 3 FAIL | 12 PASS, 1 FAIL | 10 PASS, 3 D4 |
| §4.2 /proc identity | 16 | 13 PASS, 3 FAIL | 2 PASS, 14 FAIL | 15 PASS, 1 FAIL (below) |
| §4.4 signals (D5) | 12 | 12 PASS | 12 PASS | 12 PASS |
| §4.6 mechanism matrix | 25 run, 5 SKIP | 23 PASS, 2 FAIL | 24 PASS, 1 KNOWN | 24 PASS, 1 KNOWN |

- **main can't trace static binaries on 4.18**: every main FAIL (go-preempt, esbuild-bundle, tsgo-typecheck,
  ident-names-static, the static half of ident-auxv-startstack, m-static, m-go-esbuild) is
  `SeccompInstallFailed { errno: 22 }` / `Invalid argument (os error 22)`: main's seccomp user-notification needs
  `SECCOMP_FILTER_FLAG_NEW_LISTENER` (5.0). NEW2 passes all of them, so on RHEL 8 NEW2 is an improvement over main.
  The same shows in the real cases (step 4: MAIN_FAIL wherever esbuild/tsgo run).
- NEW1 fails only nested-autodisarm in §4.1; altstack-churn and altstack-race64 pass on glibc 2.28 (as in phase 1,
  where only the B6b trap variant crashed NEW1 on glibc 2.28). NEW2's three D4s are the documented D4 behaviour.
- §4.2: NEW2's only FAIL is **ident-names-fexecve**, the same cosmetic pre-6.14 comm difference as on E4
  (`round2/findings/E2E4-fexecve-comm-pre614.md`, 4/4, plus the minimal repro 2/2 on 4.18). E4's pipe-inode artefacts
  don't appear here.
- §4.6 SKIPs: m-static-pie (EL8 glibc has no `rcrt1.o`), m-musl-dyn and m-musl-static (no musl-gcc in EL8/EPEL 8;
  musl is E1), m-k1-landlock (no Landlock in 4.18), m-i386. KNOWN = m-noexec-tmp.

### A4 — Jest workerThreads + next/jest + SWC Wasm plugin: PASS (via Next 15.5.29; Next 16 can't run on glibc 2.28)
`scripts/a4.sh`, `scripts/a4-15.sh`; logs `raw/E2-a4.log`, `raw/E2-a4-15.log`.
- **Next 16.4.6 doesn't run on glibc 2.28 at all**: `@next/swc-linux-arm64-gnu` needs `GLIBC_2.29`, so Jest falls back
  to Wasm bindings and runs 0 tests, and `next build` stops with "Turbopack is not supported on this platform … native
  bindings are not available", untracked and in every mode (untracked 2/2, main 2/2, NEW1 2/2, NEW2 10/10 all the
  same exit 1; `next build` 1/1/1/3 likewise). Environment, not fspy.
- Next 15.5.29 (`@swc/plugin-remove-console@9.0.0`, jest 30.5.2, the variant vm-gateA also ran): its SWC binary needs
  only GLIBC_2.17.

| Jest, Next 15.5.29, plugin applied | untracked | main | NEW1 | NEW2 |
|---|---|---|---|---|
| E2 (glibc 2.28) | ok 2/2 | ok 2/2 | ok 2/2 | **ok 10/10** |
| `rwo` reference (glibc 2.43) | ok 3/3 | ok 3/3 | SIGSEGV 3/3 | ok 20/20 |

NEW1 doesn't crash here either: the B6 trigger in these workloads is glibc's thread-exit `rt_sigprocmask` after the
altstack is freed, which glibc 2.28 doesn't do. Phase 1 showed the bug and the fix on this kernel with the explicit B6b
variant (NEW1 SIGSEGV, NEW2 ok; `E2-step1-2.md`).

### A9 — earlier fixes D, A + #1104, B: PASS
`scripts/a9-r2.sh`, 3 runs, identical apart from pids/timings. Logs `raw/E2-a9-run{1,2,3}.log`.

| Row | untracked | NEW1 | NEW2 | main |
|---|---|---|---|---|
| owntrap | handler ran, getppid 4242, openat trapped | same | same | same |
| Playwright Firefox | **fails untracked** (`libmozsandbox.so` needs GLIBCXX_3.4.26): not applicable on EL8 | – | – | – |
| headless Chromium sandbox on (`chrome`) | CONTENT; renderer own userns | CONTENT; renderers as `zygote` | CONTENT 3/3; renderer own userns | CONTENT |
| headless Chromium (`chrome-headless-shell`) | CONTENT | CONTENT | CONTENT 3/3 | CONTENT |
| TSYNC (#1104) | NULL probe EFAULT; TSYNC 0; plain 0 | EINVAL; EINVAL; 0 | EINVAL; EINVAL; 0 | as untracked |
| `/proc/self/exe` forms | reference | equal except the `readlinkat(O_PATH\|O_NOFOLLOW fd, "")` form | same as NEW1 | equal |
| ELOOP for NOFOLLOW exec | ELOOP; file runs (exit 7) | same | same | same |
| exec stack tunable (informational) | ok | ok | ok | ok |
| comm (M) | `sleep`, found | `fspy_preload_d4`, missed | `sleep`, found | `sleep`, found |
| vfork leak, 500 posix_spawns | maps 21 flat | 37→39, flat | 37→39, flat | 35→36, flat |

Chromium's `Seccomp_filters` field reads `?`: `/proc/<pid>/status` has no `Seccomp_filters` line on 4.18. Unlike on
5.15/7.0, main runs Chromium fine here. dotnet/PyInstaller/AppImage not run (as E4).

## Step 3 — §4.6 mechanism matrix: PASS
NEW2 24 PASS, 1 KNOWN (m-noexec-tmp), 5 SKIP (above).
- **clone3 ENOSYS fallback recorded**: `m-syscall-avail` untracked row: `openat2 OK, faccessat2 OK, clone3 ENOSYS,
  statx OK`. m-clone3 (raw clone3, gets ENOSYS, falls back; `clone3 ok=18 fails=0`), m-rust-command and m-node-cp pass in all
  three modes.
- Who actually calls clone3 here (`scripts/clone3-check.sh`, strace, `raw/clone3-check.log`): Node `execFileSync`,
  `sh` and Rust std `Command` use `clone` only on this host, untracked and under NEW2; no clone3 attempt was seen. So
  the ENOSYS path is exercised by the raw m-clone3 probe only (and NEW2's filter returns ENOSYS for clone3 by
  design on every kernel).
- **openat2/faccessat2 fallbacks are not exercised on E2**: RHEL 8.10's 4.18 has both backported (syscall probe), so
  the kernel answers them natively.

## Step 4 — real cases: PASS for every case that can run on EL8 (24 of 28 slots; 3 unfilled, 1 not applicable)
Same harness and method as E4 (`machine.json` env E2, `python3.11 -I lane.py run --lane L1 --cpus 0-3`, CA bundle
`/etc/pki/tls/certs/ca-bundle.crt`). Per-case table `raw/E2-step4-table.md`.

**Every case that ran: same classes as the soak reference, with MAIN_FAIL in place of MISS_KIND/EXTRA where main
can't run (14 cases), and NEW1 = NEW2 (NEW1 classes PASS everywhere). No BREAK, CRASH_SIG, FLAKY, MAPS or SLOW.**
MAIN_FAIL is main's static-binary limitation on 4.18 (`SeccompInstallFailed { errno: 22 }` for esbuild, tsgo and
others), the same as in the probes. On those cases there is no main reference for MISS bucketing, so the NEW1-vs-NEW2
comparison is the check.

| slot (ROUND-2 §6) | outcome on E2 |
|---|---|
| kumo, erd-editor, crust, kaneo, weft, overseer, video.js, sensor_admin, sandbox-sdk (c3 then c4), cherry-markdown | PASS, MAIN_FAIL |
| t3code c2-knip-check, dify, lancer, aspicio, ultra-ui, mobx-keystone (after `python3` → 3.11) | PASS, MISS_KIND, EXTRA = reference |
| vitest-canvas-mock, evcc | PASS, EXTRA = reference |
| tiptap c1-build | ENV_FAIL: `@codemod.com/cli-linux-arm64-gnu` needs GLIBC_2.34 → **cascivo/cascivo c1-build** PASS, MAIN_FAIL |
| spool c3-build | ENV_FAIL at install: `workerd` (GLIBC_2.35); `better-sqlite3` (prebuild GLIBC_2.29) → **pradel/esbuild-node-externals c1-build** PASS, MAIN_FAIL |
| vinext c5 test | ENV_FAIL: `@cloudflare/workerd-linux-arm64` (GLIBC_2.29+); 1st pick K-Mistele/stegosaurus also needs workerd → **aybinv7/capuchoo c2-test** PASS, MISS_KIND, EXTRA |
| squircle browser test | ENV_FAIL: Playwright WebKit needs ICU 74, GTK 4, GStreamer … (EL8 lacks them) → **raisiqueira/taipa c3-test** (Vitest browser, Chromium) PASS, MISS_KIND, EXTRA |
| zod-compiler c1-ci | ENV_FAIL: one Vitest test needs fine mtime granularity (fails untracked on 4.18 and 5.15) → **phthalo-dev/typestyles c1-ci** PASS, MAIN_FAIL |
| allure-js c1-build | ENV_FAIL untracked: esbuild `spawnSync … EINVAL` from the repo's own vite-plus 1.7.0 (main backend), see below → **discordkit/discordkit c1-build** (yarn-berry) PASS, EXTRA |
| t3code c4-typecheck | ENV_FAIL: `@effect/tsgo-linux-arm64` `tsrs` needs GLIBC_2.34 (and untracked `vp run` then hung to the 1200 s timeout with 4 zombie children). Replacements all failed for EL8 reasons: Threadlines/threadlines (node-pty: C++20, GCC 8.5), goat-si/goat (repo vp's seccomp listener EINVAL, below), SegaraRai/fraci (better-sqlite3: C++20). **Unfilled** |
| BlockNote c3-test | ENV_FAIL: better-sqlite3 (prebuild GLIBC_2.29; source build needs C++20, GCC 8.5 has only `-std=gnu++2a`); load-game/gamedev: msgpackr-extract, same C++20 problem. **Unfilled** |
| yielded-dev/agent c6-typecheck | ENV_FAIL: `@effect/tsgo-linux-arm64` (GLIBC_2.29/2.33); tedix-hq/tedix (4/47 tasks fail silently after `cf workers types`), Koutaro-Hanabusa/myslides (`write EPIPE`), both untracked. **Unfilled** |
| boardsesh c1-typecheck (A3) | **not applicable**: Next.js 16's native SWC needs GLIBC_2.29, so `next build` fails untracked ("Turbopack is not supported on this platform"); the plan runs A3 only where Next.js runs |

Every ENV_FAIL above fails untracked (or at install) the same way; none involves fspy-cli. Two of them are worth
reading on their own:
- **`findings/E2-released-vp-static-exec-einval.md`**: the repo's own pinned vite-plus (1.4.0 for goat, 1.7.0 for
  allure-js) traces cached tasks with main's backend, and on 4.18 its `SECCOMP_FILTER_FLAG_NEW_LISTENER` gets
  EINVAL. So released `vp run` can't exec static binaries (tsc-rs, esbuild) in cached tasks on RHEL 8. NEW2 runs the
  same binaries. strace in `raw/E2-goat-untracked.strace`.
- t3code c4-typecheck: after the `tsrs` children failed to load, untracked `vp run` (vite-plus 1.8.0) did not exit and
  left 4 zombies until the harness timeout. A toy 4-task workspace with the same binary exits at once. gdb backtrace
  in `raw/E2-t3code-vp-hang-gdb.txt`. This is about `vp`, not fspy; recorded as an observation.

Environment changes for step 4 (all in `decisions-envs-vm.md`): 6 GiB swap; `alternatives --set python3 python3.11`
(node-gyp needs Python ≥ 3.8; this rescued mobx-keystone); queue entries without `~variant` from 19:00Z on.
