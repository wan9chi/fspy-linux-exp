# E1 — Alpine/musl container, aarch64 (envs-ctr)

Run 2026-12-12 17:56–20:29Z on VM `rwo` (aarch64, kernel 7.0.0-48-generic), rootless nerdctl. Builds: NEW2 `03fbfbff`, NEW1 `e6699521` (musl, `aarch64-unknown-linux-musl`, release `fspy --example cli`; BUILDS.txt hashes new2 fc12e7edcb3cbb57, new1 14569f067fd41111). main has no musl backend, so E1 compares NEW2 with untracked and NEW1.

## Environment

| item | value |
|---|---|
| images | `node:24-alpine` = node@sha256:0b019592717d952c939500c73f855a8441f7b6d0b9ad4b4cdcaf086c7de477c4; `node:22-alpine` = node@sha256:2dcba0c1231f6aeb65339ab6c76a46f4c1e5f697de5a48243abdcbf50edbc498 |
| distro / libc | Alpine 3.25.0, musl 1.2.6, BusyBox 1.38.0 |
| Node | v24.24.0 (step 1–3, Node-24 cases), v22.24.0 (Node-22 cases) |
| runtime | nerdctl v2.4.1, containerd v2.4.1, runc 1.5.2, rootlesskit 3.2.0, cgroup v2 (systemd), `--cpus 2 --cpuset-cpus 4-7 --memory 5g` (4g for Node 22) |
| seccomp | containerd's built-in default profile (nerdctl default, not `--privileged`): `Seccomp: 2`, `Seccomp_filters: 1`, defaultAction ERRNO, 14 rules / 383 syscall names; clone3 → ENOSYS, unshare not listed → EPERM, clone with namespace flags → EPERM, prctl/seccomp/ptrace allowed |
| caps | default 14 (CAP_CHOWN … CAP_AUDIT_WRITE), NoNewPrivs 0 |
| tools | rustc nightly-2026-08-02 (1.99.0, host aarch64-unknown-linux-musl) for step 1; strace 7.2; gcc (Alpine, static-pie default); go, bun 1.4.5 (musl) |

Relation to CI: CI's musl job is x86-64 `node:25-alpine3.21` under Docker's default seccomp. E1 adds aarch64, Alpine 3.25/musl 1.2.6, containerd's profile and the full probe suite plus real projects.

## Step 1 — fspy tests (NEW2, CI musl config)

`RUSTFLAGS="-D warnings -C target-feature=-crt-static" RUST_TEST_THREADS=1`, every `crates/fspy*` package except benchmark/Windows/macOS crates.

| run | passed | failed | ignored |
|---|---|---|---|
| default (debug) | 211 | 1 | 23 |
| release `fspy_elf_loader_tests` | 10 | 1 | 1 |
| `-- --ignored` after `pnpm install` + bun rebuild | 22 | 1 | 0 |

- altstack 3/3, proc_identity 7/7, proc_self_exe 5/5, own_seccomp 2/2, vfork_exec 2/2, shebang 3/3, nested, sigsys, rust_std 12/12, rust_tokio 4/4 pass; node_fs 18/18 and node_sea 1/1 pass in the ignored run.
- `exec_elf::initializes_static_runtime` fails (fixture image type 3 vs 2: Alpine's gcc links static-pie by default). Same at NEW1 → environmental, not NEW2.
- `oxlint::oxlint_type_aware` fails at NEW1 and NEW2. Traced to debug builds only: in a debug build a tracked program's musl `posix_spawn` child is handed `envp=NULL` (oxlint → tsgolint) 10/10; release builds (NEW2, NEW1, CI-config release) 0/10, untracked 0/10, glibc debug passes. Non-blocking finding: `round2/findings/envs-ctr-musl-debug-envp.md`.

Verdict: PASS (no NEW2-only failure; two failures shared with NEW1, one environmental, one debug-only finding).

## Step 2 — B6, B4, A9, §4.1/§4.2/§4.4, A4

Container profile probe (same result untracked, NEW1, NEW2): clone3 ENOSYS, unshare(CLONE_NEWUSER) EPERM, unshare(CLONE_NEWNS) EPERM, clone(CLONE_NEWUSER) EPERM, `PR_SET_MM_MAP_SIZE` ok (104), `PR_SET_NAME` ok.

| check | untracked | NEW1 | NEW2 | verdict |
|---|---|---|---|---|
| B6 C repro (freed altstack) ×3 | ok 3/3 | SIGSEGV 3/3 | ok 3/3 | PASS (fixed) |
| A4 jest + Next 16.4.6 SWC plugin (`@next/swc-linux-arm64-musl`), workerThreads | ok 2/2 | SIGSEGV 2/2 | ok 5/5 (7900 accesses) | PASS (fixed) |
| B4 traced observer: exe/comm/cmdline of csleep, busybox `sleep` (exe /bin/busybox, comm sleep), pgrep, pidof, killall, process.title, FSPY_LAUNCH in environ, sibling exe exec | reference | launcher exe/comm, exec panic | = untracked on every row | PASS |
| B4 untracked observer under NEW2 | – | – | exe = launcher (D1), comm csleep, pgrep found, pidof/killall by path miss | D1 (accepted) |
| ps-list (pm2-style) | not found | not found | not found | N/A on BusyBox ps (all modes; e2e musl skip) |
| PR_SET_NAME / PR_SET_MM_MAP (strace) | – | none | `PR_SET_NAME "rtrue" = 0`, `PR_SET_MM_MAP … = 0` (node child: two MM_MAP = 0) | works in the container |
| own seccomp filter (owntrap) | ok | same | same | PASS |
| TSYNC | EFAULT / 0 / 0 | EINVAL / EINVAL / 0 | EINVAL / EINVAL / 0 | KNOWN (TSYNC rejected by design) |
| selfexe (/proc/self/exe variants) | reference | 0 lines differ | 0 lines differ | PASS |
| ELOOP (NOFOLLOW exec of symlink) | reference | same | same | PASS |
| comm after exec | sleep | fspy_preload_d4 (pgrep still found) | sleep | PASS |
| spawnloop 500 (maps / RSS) | maps 13 flat | 30→32 after spawn 1, flat | 30→32 after spawn 1, flat; RSS 684→792 kB | PASS (no growth) |

Probe suite (`round2/probes`, `--repeat-failing 3`, 165 s; `E1-aarch64-probes/`, Rust rows rerun with the toolchain pinned in `E1-aarch64-probes/rust-rerun/`):

| section | NEW2 PASS | D4 / KNOWN | SKIP | NEW2 FAIL | NEW1 |
|---|---|---|---|---|---|
| §4.1 runtimes on the virtual altstack (14) | go-preempt, esbuild, tsgo, altstack-race64, fork500, boehm-gc, rust-overflow-thread, rust-overflow-main (BASE-BAD untracked: musl main-thread overflow SIGSEGV without message; NEW2 = untracked) | D4: altstack-churn, vfork-sigaltstack, nested-autodisarm | asan ×2 (no musl ASan), dotnet | 0 | FAIL churn, race64, autodisarm |
| §4.2 identity (16) | all 16 (ident-mm-denied degrades to exe=LAUNCHER as designed; gdb attach; odd paths; nest20) | – | – | 0 | FAIL 14 |
| §4.4 signals (12) | all 12 (Node, Go, sh pipeline × INT/TERM/KILL1/STOPCONT; 0 leftovers) | – | – | 0 | PASS |

## Step 3 — §4.6 mechanism matrix

| group | rows | NEW2 |
|---|---|---|
| binaries | dyn-pie, dyn-nopie, static, static-pie, shebang, relexec, execveat, fexecve, symlink-interp | PASS (plain `cc` is musl here, so m-musl-dyn/static SKIP as duplicates) |
| process creation | posix_spawn, vfork, fork+exec, clone3 (falls back on the profile's ENOSYS), Rust Command, Node child_process + workers | PASS |
| runtimes | Go (esbuild, 200 modules), Bun 1.4.5 musl, Python | PASS |
| nested seccomp | own filter ± TSYNC | PASS (TSYNC rejected by design); Chromium SKIP (no musl Chromium) |
| heavy fs | git status, git clone, pnpm install, yarn install | PASS |
| ENOSYS paths | openat2 OK, faccessat2 OK, clone3 ENOSYS (profile), statx OK | PASS |
| known gaps | K1 Landlock exec, noexec TMPDIR | KNOWN; i386 SKIP (aarch64) |

## Step 4 — real cases (harness2 via my driver, modes untracked,new1,new2)

Each repo: `lane.py prep`, setup cases ("priors") once untracked, then the soak target case with `pre,untracked,new1,new2`; reruns `untracked_r,new2_r,new1_r` only if an rc differed (none did). Classes come from `analyze.classify`; without main's raw set the harness can't bucket misses, so a clean case reads PASS. "soak class" is the round-1 VM class of the same case. Clone and caches deleted after each repo.

| case | soak class | untracked | new1 | new2 | classes (NEW2 / NEW1) | verdict |
|---|---|---|---|---|---|---|
| ueberdosis/tiptap c1-build | PASS|MISS_KIND|EXTRA | rc 0, 77 s | rc 0, 94 s, 20830 acc | rc 0, 100 s, 20830 acc | PASS / PASS | PASS |
| cloudflare/kumo c3-build-kumo | PASS|MISS_KIND|EXTRA | rc 0, 21 s | rc 0, 22 s, 31274 acc | rc 0, 19 s, 31274 acc | PASS / PASS | PASS |
| chenxin-yan/crust c6-check-types-task | PASS|MISS_KIND|EXTRA | rc 0, 27 s | rc 0, 29 s, 28994 acc | rc 0, 27 s, 28994 acc | PASS / PASS | PASS |
| pingdotgg/t3code c4-typecheck | PASS|MISS_KIND|EXTRA | rc 1, 1 s | rc 1, 1 s, 1566 acc | rc 1, 1 s, 1566 acc | ENV_FAIL / ? | ENV |
| usekaneo/kaneo c4-typecheck | PASS|MISS_KIND|EXTRA | rc 0, 44 s | rc 0, 38 s, 42073 acc | rc 0, 32 s, 42073 acc | PASS / PASS | PASS |
| TypeCellOS/BlockNote c3-test | PASS|MISS_KIND|EXTRA | rc 1, 3 s | rc 1, 2 s, 9059 acc | rc 1, 2 s, 8508 acc | ENV_FAIL / ? | ENV |
| xaviergonz/mobx-keystone c4-mobx-keystone-test | PASS|MISS_KIND|EXTRA | rc 0, 65 s | rc 0, 70 s, 7429 acc | rc 0, 74 s, 7429 acc | PASS / PASS | PASS |
| wobsoriano/vitest-canvas-mock c2-test-ci | PASS|EXTRA | rc 0, 49 s | rc 0, 68 s, 5288 acc | rc 0, 66 s, 5288 acc | PASS / PASS | PASS |
| cloudflare/vinext c5-vinext-cloudflare-test | PASS|MISS_KIND|EXTRA | - | - | - | - | ENV (install-timeout) |
| klink-ing/squircle c2-klinking-squircle-test-browse | PASS|MISS_KIND|EXTRA | rc 1, 26 s | rc 1, 29 s, 5185 acc | rc 1, 23 s, 5185 acc | ENV_FAIL / ? | ENV |
| stefvw93/weft c4-test-browser | PASS|MISS_KIND|EXTRA | rc 1, 5 s | rc 1, 4 s, 9058 acc | rc 1, 4 s, 9059 acc | ENV_FAIL / ? | ENV |
| langgenius/dify c4-lint-tss | PASS|MISS_KIND|EXTRA | rc 0, 37 s | rc 0, 15 s, 53380 acc | rc 0, 11 s, 53380 acc | PASS / PASS | PASS |
| dmmulroy/overseer c5-check | PASS|MISS_KIND|EXTRA | rc 0, 34 s | rc 0, 38 s, 25230 acc | rc 0, 33 s, 25230 acc | PASS / PASS | PASS |
| gajus/zod-compiler c1-ci | PASS|MISS_KIND|EXTRA | - | - | - | - | ENV (install) |
| videojs/video.js c4-videojs-sandbox-setup | PASS|MISS_KIND|EXTRA | rc 0, 84 s | rc 0, 68 s, 59886 acc | rc 0, 65 s, 59884 acc | PASS / PASS | PASS |
| raylee-ai/lancer c1-ensure-electron | PASS|MISS_KIND|EXTRA | rc 0, 6 s | rc 0, 1 s, 1304 acc | rc 0, 1 s, 1304 acc | PASS / PASS | PASS |
| evcc-io/evcc c3-lint-tsc | PASS|EXTRA | rc 0, 20 s | rc 0, 17 s, 9966 acc | rc 0, 17 s, 9966 acc | PASS / PASS | PASS |
| WatsonC-hub/sensor_admin c5-devBuild | PASS|EXTRA | rc 0, 20 s | rc 0, 15 s, 20565 acc | rc 0, 17 s, 20565 acc | PASS / PASS | PASS |
| cloudflare/sandbox-sdk c4-examples-check-bundles | PASS|MISS_KIND|EXTRA | rc 0, 15 s | rc 0, 14 s, 3679 acc | rc 0, 14 s, 3679 acc | PASS / PASS | PASS |
| frontsail-ai/aspicio c1-test | PASS|MISS_KIND|EXTRA | rc 0, 19 s | rc 0, 14 s, 8088 acc | rc 0, 14 s, 8088 acc | PASS / PASS | PASS |
| cabinet-fe/ultra-ui c2-build | PASS|MISS_KIND|EXTRA | rc 0, 20 s | rc 0, 21 s, 47776 acc | rc 0, 19 s, 47777 acc | PASS / PASS | PASS |
| yielded-dev/agent c6-typecheck | PASS|MISS_KIND|EXTRA | rc 1, 1 s | rc 1, 1 s, 1577 acc | rc 1, 1 s, 1577 acc | ENV_FAIL / ? | ENV |
| allure-framework/allure-js c1-build | PASS|MISS_KIND|EXTRA | rc 0, 56 s | rc 0, 4 s, 10315 acc | rc 0, 4 s, 10315 acc | PASS / PASS | PASS |
| Tencent/cherry-markdown c4-typecheck | PASS|MISS_KIND|EXTRA | rc 0, 11 s | rc 0, 11 s, 7975 acc | rc 0, 11 s, 7975 acc | PASS / PASS | PASS |
| Michael-Obele/svelte-motion c1-build | PASS|MISS_KIND|EXTRA | rc 0, 19 s | rc 0, 16 s, 19612 acc | rc 0, 19 s, 19612 acc | PASS / PASS | PASS; strace: 18261/18263 paths, 11 missing |
| release-drafter/release-drafter c1-ci | PASS|MAIN_FAIL | rc 0, 38 s | rc 0, 34 s, 20607 acc | rc 0, 34 s, 20612 acc | PASS / PASS | PASS; strace: 18433/18433 paths, 124 missing |
| braintrustdata/braintrust-sdk-javascript c1-build | PASS|MISS_KIND|EXTRA | rc 0, 21 s | rc 0, 19 s, 12829 acc | rc 0, 18 s, 13403 acc | PASS / PASS | PASS |
| aletheics/zeno c1-test | PASS|MISS_KIND|EXTRA | rc 0, 54 s | rc 0, 54 s, 31298 acc | rc 0, 57 s, 31312 acc | PASS / PASS | PASS |
| phthalo-dev/typestyles c1-ci | PASS|MISS_KIND|EXTRA | rc 0, 83 s | rc 0, 80 s, 34079 acc | rc 0, 75 s, 34079 acc | PASS / PASS | PASS |
| discordkit/discordkit c1-build | PASS|EXTRA | rc 0, 20 s | rc 0, 16 s, 18752 acc | rc 0, 17 s, 18753 acc | PASS / PASS | PASS; strace: 14379/14380 paths, 20 missing |
| num-scope/pix c1-test | PASS|MISS_KIND|EXTRA | rc 0, 36 s | rc 0, 32 s, 21673 acc | rc 0, 31 s, 21679 acc | PASS / PASS | PASS |
| dineug/erd-editor c1-build | PASS|MISS_KIND|EXTRA | rc 0, 37 s | rc 0, 34 s, 42090 acc | rc 0, 36 s, 42090 acc | PASS / PASS | PASS; strace: 36974/36975 paths, 30 missing |
| paperboytm/spool c3-build | PASS|MISS_KIND|EXTRA | rc 0, 7 s | rc 0, 7 s, 5528 acc | rc 0, 7 s, 5528 acc | PASS / PASS | PASS; strace: 4795/4796 paths, 0 missing |

Totals: 33 cases run (31 Node 24 incl. 7 replacements, 2 Node 22) + boardsesh deferred. **26 PASS, 7 ENV, 0 BREAK, 0 CRASH_SIG, 0 FLAKY, 0 timeouts.** NEW1 and NEW2 unique-access counts are equal in 19 of 26 passing cases and within 0.05% in 6 more. braintrust-sdk-javascript differs by 4.5% (12829 vs 13403): NEW2 additionally reads 576 files under \`js/dist/\` (mostly \`dist/edge-light\`) that NEW1's run had just built (the modes run in order on one checkout, so later runs see earlier outputs). That is checkout state, not tracking. Walls are within noise; the first untracked run is cold for allure-js and lancer.

ENV cases (fail the same way untracked, all musl/toolchain gaps; not NEW2):
- t3code, yielded-dev: `effect-tsgo tsrs` has no linux-musl build.
- BlockNote: `vp run -r build` pre step runs wasm-pack, which needs a Rust toolchain (not in the container).
- vinext: install timeout in postinstall `cf workers types` (workerd has no musl build).
- squircle, weft: Playwright's glibc `chrome-headless-shell` can't spawn on musl (ENOENT).
- zod-compiler: the `node` npm package (glibc binary) in devDependencies breaks `vp config` in `prepare`.

Replacements (soak c1 cases that passed on the VM, plain build/test/check): svelte-motion, release-drafter, braintrust-sdk-javascript, zeno, typestyles, discordkit, pix — all PASS.

DEFERRED_MEM: boardsesh/boardsesh c1-typecheck (Node 22), at the supervisor's request (build peaks 9–12 GiB RSS; sweep lanes still running). To resume: no `lane.py` lane processes and MemAvailable ≥ 11 GiB, then `nerdctl exec -e ONLY=boardsesh/boardsesh envs-ctr-e1-n22 sh /scripts/e1-cases-in.sh` (container kept).

### strace cross-checks (5 cases)

One extra untracked run under `strace -f -qq -y -s 4096 -e trace=%file,%process,chdir,fchdir` (strace 7.2 in the container) in the same checkout after the tracked runs, compared with NEW2's unique rows by the probe suite's `fsnorm` (reported syscalls only; pseudo-fs and launcher files excluded; mkstemp suffixes masked). "missing" = paths strace saw that NEW2 lacks.

| case | strace paths | NEW2 paths | covered | missing | where | verdict |
|---|---|---|---|---|---|---|
| svelte-motion c1-build | 18261 | 18263 | 99.83% | 11 | all `$TMP`: Node compile-cache entries and `publint-pack-<rand>` | PASS |
| release-drafter c1-ci | 18433 | 18433 | 98.34% | 124 | 101 in per-run `$TMP/action-metadata-<rand>`, `forge-router-<rand>/.git/objects/*/tmp_obj_<rand>`; 23 in npm cacache `tmp/<rand>` extraction dirs | PASS |
| discordkit c1-build | 14379 | 14380 | 99.78% | 20 | all `$TMP` | PASS |
| erd-editor c1-build (Node 22) | 36974 | 36975 | 99.83% | 30 | all `$TMP` | PASS |
| spool c3-build (Node 22) | 4795 | 4796 | 99.94% | 0 | – | PASS |

No path in the repo or `node_modules` is missing in any case; every miss is a per-run random temp or cache name that differs between the strace run and the NEW2 run (the 19 release-drafter misses also "in NEW1" are masked names that coincide). Data: `E1-aarch64-cases/results/<slug>/<case>/xcheck.json`.

## Verdict

E1 aarch64: **PASS.** No BREAK/CRASH_SIG from NEW2; NEW1 = NEW2 up to noise on every real case; real-case classes match the soak (PASS where it ran); PR_SET_MM_MAP works in the container; B6 and A4 fixed (NEW1 SIGSEGV → NEW2 ok). Findings: `envs-ctr-musl-debug-envp` (debug builds only, non-blocking). Open: boardsesh DEFERRED_MEM.

Files: `raw/E1-step1-summary.txt`, `raw/E1-step1-logs.tgz`, `raw/E1-step2.log`, `raw/E1-a4.log`, `E1-aarch64-probes/`, `E1-aarch64-cases/`; scripts in `round2/envs-ctr/`.

## NEW3 (fb9b87d8 = #1117 thread-altstack on #1118 launcher-etxtbsy on #1113)
Harness slots: `new1` = NEW2 03fbfbff (reference), `new2` = **NEW3** fb9b87d8. Both were built inside each container with CI's
musl RUSTFLAGS (`-D warnings -C target-feature=-crt-static`).

Machines:
- VM rwo: nerdctl rootless `node:24-alpine` with containerd's builtin seccomp, kernel 7.0.0-48, 08:41–08:48Z.
  Data: `NEW3-aarch64-vm/e1-out/`.
- GitHub `ubuntu-24.04-arm`: Docker 28.0.4 builtin seccomp `node:24-alpine`, kernel 7.0.0-1020-azure, run 49089306327.
  Data: `NEW3-arm-e1-main/`, cases in `NEW3-aarch64-e1-cases/`.

### Steps 1–2

| check | VM rwo | ubuntu-24.04-arm |
|---|---|---|
| step 1 debug `cargo test` fspy* (at NEW3) | 205 / 0 / 22 ign | 205 / 0 / 22 ign |
| step 1 release `cargo test -p fspy` | 54 / 0 / 22 ign | 54 / 0 / 22 ign |
| #1117 `tests/altstack.rs` | 7/7 debug, 7/7 release | 7/7 debug, 7/7 release |
| `-- --ignored` (after pnpm install) | 22 / 0 | 22 / 0 |
| elf loader tests (debug, release) | 10/1/1 each: `initializes_static_runtime` (env, Alpine gcc static-pie, same at NEW1/NEW2) | same |
| debug `oxlint_type_aware` (NULL-envp finding) | pass (1 run) | **NEW3 10/10, NEW2 0/10** on the same runner |
| B6 C repro (3 runs) | NEW2 ok, NEW3 ok | ok / ok |
| A4 jest16 (2 + 5 runs) | rc 0, NEW2 8181 ×2; NEW3 8181 ×4 and 8157 ×1 | rc 0, 8180 everywhere |
| B4 / PR_SET_MM_MAP | `PR_SET_NAME` + `PR_SET_MM_MAP` (size 0x68) = 0 in each launcher; comm right; exe = launcher for untracked observers (by design) | same |
| profile probe | clone3 ENOSYS, NEWUSER/NEWNS EPERM, MM_MAP_SIZE 104 in every mode | same |
| TSYNC, own trap, selfexe, ELOOP, comm, vfork leak | NEW3 = NEW2 line for line (vfork maps at spawns=0: 28 vs 30, then flat 32 for both) | same |
| probes §4.1/§4.2/§4.4/§4.6 | 65 rows: NEW2 and NEW3 both 60 PASS, 3 D4, 2 KNOWN; 0 differences | 67 rows: 62 PASS, 3 D4, 2 KNOWN each; 0 differences |

The debug NULL-envp bug (`findings/envs-ctr-musl-debug-envp.md`) is **fixed at NEW3**.

### Real cases (26 E1 aarch64 PASS cases plus boardsesh; GitHub `ubuntu-24.04-arm` Docker, `node:24-alpine` / `node:22-alpine`; modes untracked, NEW2, NEW3)
The VM was kept for timing and disk, so the cases ran on Actions. Data: `NEW3-aarch64-e1-cases/`, `NEW3-aarch64-e1-bs/`.

| case | soak class | untracked | new1 | new2 | classes (NEW3 / NEW2) | verdict |
|---|---|---|---|---|---|---|
| ueberdosis/tiptap c1-build | PASS|MISS_KIND|EXTRA | rc 0, 73 s | rc 0, 76 s, 20829 acc | rc 0, 76 s, 20829 acc | PASS / PASS | PASS |
| cloudflare/kumo c3-build-kumo | PASS|MISS_KIND|EXTRA | rc 0, 24 s | rc 0, 26 s, 31271 acc | rc 0, 25 s, 31272 acc | PASS / PASS | PASS |
| chenxin-yan/crust c6-check-types-task | PASS|MISS_KIND|EXTRA | rc 0, 23 s | rc 0, 23 s, 28993 acc | rc 0, 23 s, 28993 acc | PASS / PASS | PASS |
| usekaneo/kaneo c4-typecheck | PASS|MISS_KIND|EXTRA | rc 0, 30 s | rc 0, 30 s, 42073 acc | rc 0, 30 s, 42073 acc | PASS / PASS | PASS |
| xaviergonz/mobx-keystone c4-mobx-keystone-test | PASS|MISS_KIND|EXTRA | rc 0, 36 s | rc 0, 39 s, 7428 acc | rc 0, 40 s, 7428 acc | PASS / PASS | PASS |
| wobsoriano/vitest-canvas-mock c2-test-ci | PASS|EXTRA | rc 0, 33 s | rc 0, 39 s, 5287 acc | rc 0, 40 s, 5287 acc | PASS / PASS | PASS |
| langgenius/dify c4-lint-tss | PASS|MISS_KIND|EXTRA | rc 0, 47 s | rc 0, 18 s, 53379 acc | rc 0, 18 s, 53379 acc | PASS / PASS | PASS |
| dmmulroy/overseer c5-check | PASS|MISS_KIND|EXTRA | rc 0, 30 s | rc 0, 32 s, 25233 acc | rc 0, 32 s, 25233 acc | PASS / PASS | PASS |
| videojs/video.js c4-videojs-sandbox-setup | PASS|MISS_KIND|EXTRA | rc 0, 79 s | rc 0, 85 s, 59904 acc | rc 0, 84 s, 59896 acc | PASS / PASS | PASS |
| raylee-ai/lancer c1-ensure-electron | PASS|MISS_KIND|EXTRA | rc 0, 3 s | rc 0, 1 s, 1303 acc | rc 0, 1 s, 1303 acc | PASS / PASS | PASS |
| evcc-io/evcc c3-lint-tsc | PASS|EXTRA | rc 0, 22 s | rc 0, 21 s, 9966 acc | rc 0, 22 s, 9966 acc | PASS / PASS | PASS |
| WatsonC-hub/sensor_admin c5-devBuild | PASS|EXTRA | rc 0, 17 s | rc 0, 17 s, 20563 acc | rc 0, 18 s, 20563 acc | PASS / PASS | PASS |
| cloudflare/sandbox-sdk c4-examples-check-bundles | PASS|MISS_KIND|EXTRA | rc 0, 22 s | rc 0, 24 s, 3678 acc | rc 0, 25 s, 3678 acc | PASS / PASS | PASS |
| frontsail-ai/aspicio c1-test | PASS|MISS_KIND|EXTRA | rc 0, 13 s | rc 0, 13 s, 8087 acc | rc 0, 13 s, 8087 acc | PASS / PASS | PASS |
| cabinet-fe/ultra-ui c2-build | PASS|MISS_KIND|EXTRA | rc 0, 23 s | rc 0, 24 s, 47772 acc | rc 0, 25 s, 47772 acc | PASS / PASS | PASS |
| allure-framework/allure-js c1-build | PASS|MISS_KIND|EXTRA | rc 0, 58 s | rc 0, 6 s, 10314 acc | rc 0, 6 s, 10314 acc | PASS / PASS | PASS |
| Tencent/cherry-markdown c4-typecheck | PASS|MISS_KIND|EXTRA | rc 0, 19 s | rc 0, 20 s, 7978 acc | rc 0, 20 s, 7978 acc | PASS / PASS | PASS |
| Michael-Obele/svelte-motion c1-build | PASS|MISS_KIND|EXTRA | rc 0, 22 s | rc 0, 23 s, 19611 acc | rc 0, 23 s, 19611 acc | PASS / PASS | PASS; strace: 18256/18258 paths, 10 missing |
| release-drafter/release-drafter c1-ci | PASS|MAIN_FAIL | rc 0, 35 s | rc 0, 35 s, 20611 acc | rc 0, 35 s, 20599 acc | PASS / PASS | PASS |
| braintrustdata/braintrust-sdk-javascript c1-build | PASS|MISS_KIND|EXTRA | rc 0, 18 s | rc 0, 19 s, 12828 acc | rc 0, 19 s, 12818 acc | PASS / PASS | PASS |
| aletheics/zeno c1-test | PASS|MISS_KIND|EXTRA | rc 0, 49 s | rc 0, 59 s, 31306 acc | rc 0, 58 s, 31303 acc | PASS / PASS | PASS |
| phthalo-dev/typestyles c1-ci | PASS|MISS_KIND|EXTRA | rc 0, 75 s | rc 0, 80 s, 34076 acc | rc 0, 82 s, 34076 acc | PASS / PASS | PASS |
| discordkit/discordkit c1-build | PASS|EXTRA | rc 0, 31 s | rc 0, 31 s, 18752 acc | rc 0, 31 s, 18751 acc | PASS / PASS | PASS; strace: 14377/14378 paths, 16 missing |
| num-scope/pix c1-test | PASS|MISS_KIND|EXTRA | rc 0, 27 s | rc 0, 31 s, 21670 acc | rc 0, 31 s, 21675 acc | PASS / PASS | PASS |
| dineug/erd-editor c1-build | PASS|MISS_KIND|EXTRA | rc 0, 43 s | rc 0, 44 s, 42089 acc | rc 0, 45 s, 42089 acc | PASS / PASS | PASS |
| paperboytm/spool c3-build | PASS|MISS_KIND|EXTRA | rc 0, 7 s | rc 0, 7 s, 5527 acc | rc 0, 7 s, 5527 acc | PASS / PASS | PASS; strace: 4788/4788 paths, 0 missing |
| boardsesh/boardsesh c1-typecheck | PASS|MISS_KIND|EXTRA | rc 0, 179 s | rc 0, 151 s, 127358 acc | rc 0, 143 s, 127489 acc | PASS / PASS | PASS |

All 27 PASS (26 + boardsesh, which was deferred on the VM). There is no NOISE class between NEW2 and NEW3, so classes are
identical. Unique counts are equal in 19/26. The other 7 differ by 0.003–0.08% (kumo +1, video.js −8, release-drafter −12,
braintrust −10, zeno −3, discordkit −1, pix +5); boardsesh differs by 0.1% (127358 vs 127489).

strace cross-checks (svelte-motion, discordkit, spool): 99.84 / 99.78 / 99.94% covered. Paths seen by NEW2 but missing
from NEW3: 0 in each.

**E1 aarch64 on NEW3: PASS.** The NULL-envp debug bug is fixed. The Boehm crash is recorded as B9, predates NEW3 and is
not specific to E1.

## NEW4 (5a449ad8)
Slots: `new1` = NEW3 fb9b87d8 (reference), `new2` = **NEW4** 5a449ad8. Both builds were made inside each container with
CI's musl RUSTFLAGS (`-D warnings -C target-feature=-crt-static`, dynamic musl as shipped). GitHub `ubuntu-24.04-arm`,
Docker 28.0.4 default seccomp, kernel 7.0.0-1020-azure, `node:24-alpine` / `node:22-alpine`. The smoke run was
49141498430 (e1-main) and the rest ran in 49142373839. The VM wasn't used. Data: `NEW4-arm-e1-main/`,
`NEW4-aarch64-e1-cases/`, `NEW4-aarch64-e1-bs/`. aarch64 musl is best effort: B8 is measured here, not gated.

### Steps 1–2

| check | result |
|---|---|
| step 1 debug `cargo test` fspy* at NEW4 | **189 / 9 / 22 ign**. NEW3 was 205/0/22, and 7 `altstack.rs` tests are gone. The 9 failures are KNOWN_B8 (list below) |
| step 1 release `cargo test -p fspy` | 47 / 0 / 22 ign (NEW3 54 − 7) |
| elf loader tests (debug, release) | 10/1/1 each: `initializes_static_runtime`, env (Alpine gcc static-pie), as at NEW1–NEW3 |
| `-- --ignored` (after pnpm install) | 21 / 1: `oxlint_type_aware` → KNOWN_B8 |
| debug `oxlint_type_aware` ×10, same runner | **NEW4 0/10**, NEW3 10/10. tsgolint, spawned by oxlint through musl `posix_spawn`, dies with SIGSEGV |
| B6 C repro (3 runs) | NEW3 ok 3/3; **NEW4 SIGSEGV 3/3 → KNOWN_B6** |
| A4 jest16 (Next 16.4.6, `swc-linux-arm64-musl` + SWC wasm plugin) | NEW3 rc 0, 8180 ×2; **NEW4 SIGSEGV 5/5 → KNOWN_B6**. NEW4 crashes the same way on x86 E1 and on glibc E3 (both arches), so this is B6, not B8 |
| B4 / PR_SET_MM_MAP, profile probe, TSYNC, own trap, selfexe, ELOOP, comm | NEW4 = NEW3 line for line (`PR_SET_NAME` + `PR_SET_MM_MAP` size 0x68 = 0) |
| vfork leak (500 posix_spawns, release) | flat: maps 30 from spawn 1 to 500 (NEW3 31). The release spawn path works |
| probes §4.1/§4.2/§4.4/§4.6 | 67 evaluated rows. NEW4 63 PASS, 2 KNOWN, 2 FAIL. NEW3 62 PASS, 3 D4, 2 KNOWN. Differences: `altstack-churn` and `altstack-race64` SIGSEGV every run (4/4, 8/8). Both are synthetic B6: they exit threads with an unmapped, still-registered alternate stack → KNOWN_B6, informational. `vfork-sigaltstack` and `nested-autodisarm` go from D4 to PASS. No probe hit B8 |

**KNOWN_B8 on aarch64 musl at NEW4: what it breaks.** Every case below is a tracked process that starts a child through musl
`posix_spawn` (Rust `std::process::Command`, or oxlint → tsgolint). In a debug build (CI's `cargo test` config), the child
dies with SIGSEGV before exec (or the tracked helper aborts with SIGABRT). None of these fail on x86-64 musl (E1 x86:
198/0/22, `oxlint_type_aware` 10/10) or on glibc.
- Tests, debug `cargo test` (`node:24-alpine`, CI musl RUSTFLAGS, `RUST_TEST_THREADS=1`):
  - `fspy --test exec_empty_path`: `exec_empty_path_fails_like_untraced`
  - `fspy --test nested`: `nested_spawn_returns_already_traced_and_plain_spawn_is_tracked_by_outer`
  - `fspy --test proc_identity`: `exe_links_name_programs_to_tracked_observers`, `proc_records_describe_the_program`,
    `tracked_processes_are_named_after_what_they_exec`
  - `fspy --test rust_std`: `read_in_subprocess`
  - `fspy --test rust_tokio`: `subprocess`
  - `fspy --test vfork_exec`: `spawns_leave_no_mappings_behind`, `spawns_through_exe_links_leave_no_memory_behind`
  - `fspy --test oxlint` (ignored set): `oxlint_type_aware` (0/10)
- Tests, release (`cargo test --release -p fspy`): none (47/0).
- Real cases (release fspy-cli): **none**. 26/26 + boardsesh PASS, below.
- Probes: none.

### Real cases (26 E1 aarch64 PASS cases plus boardsesh; modes untracked, NEW3, NEW4)
| case | soak class | untracked | new1 | new2 | classes (NEW4 / NEW3) | verdict |
|---|---|---|---|---|---|---|
| ueberdosis/tiptap c1-build | PASS|MISS_KIND|EXTRA | rc 0, 67 s | rc 0, 70 s, 20829 acc | rc 0, 71 s, 20829 acc | PASS / PASS | PASS |
| cloudflare/kumo c3-build-kumo | PASS|MISS_KIND|EXTRA | rc 0, 24 s | rc 0, 25 s, 31272 acc | rc 0, 25 s, 31272 acc | PASS / PASS | PASS |
| chenxin-yan/crust c6-check-types-task | PASS|MISS_KIND|EXTRA | rc 0, 22 s | rc 0, 23 s, 28993 acc | rc 0, 23 s, 28993 acc | PASS / PASS | PASS |
| usekaneo/kaneo c4-typecheck | PASS|MISS_KIND|EXTRA | rc 0, 30 s | rc 0, 30 s, 42073 acc | rc 0, 30 s, 42073 acc | PASS / PASS | PASS |
| xaviergonz/mobx-keystone c4-mobx-keystone-test | PASS|MISS_KIND|EXTRA | rc 0, 35 s | rc 0, 38 s, 7428 acc | rc 0, 39 s, 7428 acc | PASS / PASS | PASS |
| wobsoriano/vitest-canvas-mock c2-test-ci | PASS|EXTRA | rc 0, 32 s | rc 0, 37 s, 5287 acc | rc 0, 38 s, 5287 acc | PASS / PASS | PASS |
| langgenius/dify c4-lint-tss | PASS|MISS_KIND|EXTRA | rc 0, 45 s | rc 0, 18 s, 53379 acc | rc 0, 17 s, 53379 acc | PASS / PASS | PASS |
| dmmulroy/overseer c5-check | PASS|MISS_KIND|EXTRA | rc 0, 28 s | rc 0, 32 s, 25233 acc | rc 0, 32 s, 25233 acc | PASS / PASS | PASS |
| videojs/video.js c4-videojs-sandbox-setup | PASS|MISS_KIND|EXTRA | rc 0, 73 s | rc 0, 78 s, 59887 acc | rc 0, 80 s, 59893 acc | PASS / PASS | PASS |
| raylee-ai/lancer c1-ensure-electron | PASS|MISS_KIND|EXTRA | rc 0, 3 s | rc 0, 0 s, 1303 acc | rc 0, 0 s, 1303 acc | PASS / PASS | PASS |
| evcc-io/evcc c3-lint-tsc | PASS|EXTRA | rc 0, 21 s | rc 0, 21 s, 9966 acc | rc 0, 20 s, 9966 acc | PASS / PASS | PASS |
| WatsonC-hub/sensor_admin c5-devBuild | PASS|EXTRA | rc 0, 18 s | rc 0, 17 s, 20563 acc | rc 0, 15 s, 20563 acc | PASS / PASS | PASS |
| cloudflare/sandbox-sdk c4-examples-check-bundles | PASS|MISS_KIND|EXTRA | rc 0, 22 s | rc 0, 24 s, 3678 acc | rc 0, 24 s, 3678 acc | PASS / PASS | PASS |
| frontsail-ai/aspicio c1-test | PASS|MISS_KIND|EXTRA | rc 0, 13 s | rc 0, 12 s, 8087 acc | rc 0, 12 s, 8087 acc | PASS / PASS | PASS |
| cabinet-fe/ultra-ui c2-build | PASS|MISS_KIND|EXTRA | rc 0, 22 s | rc 0, 23 s, 47776 acc | rc 0, 23 s, 47772 acc | PASS / PASS | PASS |
| allure-framework/allure-js c1-build | PASS|MISS_KIND|EXTRA | rc 0, 52 s | rc 0, 5 s, 10314 acc | rc 0, 5 s, 10314 acc | PASS / PASS | PASS |
| Tencent/cherry-markdown c4-typecheck | PASS|MISS_KIND|EXTRA | rc 0, 19 s | rc 0, 19 s, 7978 acc | rc 0, 19 s, 7978 acc | PASS / PASS | PASS |
| Michael-Obele/svelte-motion c1-build | PASS|MISS_KIND|EXTRA | rc 0, 21 s | rc 0, 21 s, 19611 acc | rc 0, 21 s, 19611 acc | PASS / PASS | PASS; strace: 18256/18258 paths, 8 missing |
| release-drafter/release-drafter c1-ci | PASS|MAIN_FAIL | rc 0, 32 s | rc 0, 32 s, 20603 acc | rc 0, 32 s, 20607 acc | PASS / PASS | PASS |
| braintrustdata/braintrust-sdk-javascript c1-build | PASS|MISS_KIND|EXTRA | rc 0, 17 s | rc 0, 17 s, 12820 acc | rc 0, 17 s, 12818 acc | PASS / PASS | PASS |
| aletheics/zeno c1-test | PASS|MISS_KIND|EXTRA | rc 0, 44 s | rc 0, 53 s, 31306 acc | rc 0, 53 s, 31309 acc | PASS / PASS | PASS |
| phthalo-dev/typestyles c1-ci | PASS|MISS_KIND|EXTRA | rc 0, 68 s | rc 0, 73 s, 34079 acc | rc 0, 74 s, 34076 acc | PASS / PASS | PASS |
| discordkit/discordkit c1-build | PASS|EXTRA | rc 0, 27 s | rc 0, 28 s, 18752 acc | rc 0, 27 s, 18752 acc | PASS / PASS | PASS; strace: 14377/14378 paths, 16 missing |
| num-scope/pix c1-test | PASS|MISS_KIND|EXTRA | rc 0, 24 s | rc 0, 28 s, 21661 acc | rc 0, 28 s, 21678 acc | PASS / PASS | PASS |
| dineug/erd-editor c1-build | PASS|MISS_KIND|EXTRA | rc 0, 41 s | rc 0, 42 s, 42089 acc | rc 0, 43 s, 42089 acc | PASS / PASS | PASS |
| paperboytm/spool c3-build | PASS|MISS_KIND|EXTRA | rc 0, 7 s | rc 0, 7 s, 5527 acc | rc 0, 7 s, 5527 acc | PASS / PASS | PASS; strace: 4788/4788 paths, 0 missing |
| boardsesh/boardsesh c1-typecheck | PASS|MISS_KIND|EXTRA | rc 0, 147 s | rc 0, 109 s, 127358 acc | rc 0, 119 s, 127486 acc | PASS / PASS | PASS |

All 27 PASS with the same classes as NEW3, no NOISE class and no BREAK reruns. Unique counts are equal in 19/26. The other
7 differ by 0.008–0.08%: video.js +6, ultra-ui −4, release-drafter +4, braintrust −2, zeno +3, typestyles −3, pix +17.
boardsesh: NEW3 127358 / NEW4 127486 (0.10%), rc 0 in every mode, no B6 crash.
strace cross-checks (svelte-motion, discordkit, spool): 99.84 / 99.78 / 99.94% covered, and 0 paths that NEW3 saw are
missing from NEW4.

**E1 aarch64 on NEW4: PASS for real cases (27/27).** B8 is best effort and breaks 10 debug-build fspy tests (9 default +
`oxlint_type_aware`), but no release test, real case or probe. NEW4-only crashes outside B8 are KNOWN_B6 (C repro, A4
Jest+SWC wasm, synthetic altstack probes).
