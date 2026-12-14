# E3 — stock containerd default seccomp, glibc, aarch64 (envs-ctr)

Run 2026-12-12 17:58–21:45Z on VM `rwo` (aarch64, kernel 7.0.0-48-generic), rootless nerdctl. Builds rebuilt inside the image (the VM's builds need GLIBC_2.39; bookworm has 2.36), release `-p fspy --example cli` with the VM's `nightly-2026-08-02` toolchain mounted read-only: NEW2 `03fbfbff` (d13138180256c64a), NEW1 `e6699521` (cc902bf067675fd2), main `1e28c757` (e06b1501f36a14c8); all need only GLIBC_2.34.

## Environment

| item | value |
|---|---|
| image | `node:24-bookworm` = node@sha256:2eff7bfe375e165896a9398f15ec98647a1882909c9fb31fca16dd3e1dfe3624 |
| distro / libc | Debian 12.15, glibc 2.36-9+deb12u15 |
| Node | image v24.24.0 for step 2; official tarballs v24.24.0 / v22.24.0 (VM's, mounted read-only) for real cases; bun and go also the VM's |
| runtime | nerdctl v2.4.1, containerd v2.4.1, runc 1.5.2, rootlesskit 3.2.0, cgroup v2; `--cpus 2 --cpuset-cpus 4-7 --memory 5g`; not privileged |
| seccomp | **containerd's built-in default profile** (the nerdctl/containerd stock default; Docker's default profile is derived from the same moby list). `Seccomp: 2`, `Seccomp_filters: 1`, defaultAction SCMP_ACT_ERRNO, archs ARM+AARCH64, 14 rules / 383 syscall names |
| what the profile does | **clone3 → ENOSYS** (explicit errnoRet 38; glibc/Rust/Node fall back to clone); **unshare not allowed at all → EPERM** (so unshare(CLONE_NEWUSER) and unshare(CLONE_NEWNS) EPERM); clone allowed only without namespace flags (masked-eq rule) → clone(CLONE_NEWUSER) EPERM; prctl, seccomp, ptrace allowed; personality only for 5 values |
| caps / NNP | default 14 caps (CapEff a80425fb), NoNewPrivs 0 |
| PR_SET_MM_MAP | **works**: `PR_SET_MM_MAP_SIZE` = 104, NEW2's launcher `PR_SET_MM, PR_SET_MM_MAP … = 0` (strace) |
| other | strace 6.1, gdb, psmisc, procps; Playwright 1.63.0 Chromium (chromium-1243) with `install-deps chromium` |

Not run: Fedora SELinux VM (not cheap on this host; skipped as allowed). Step 1 (fspy tests) isn't part of E3.

## Step 2 — B6, B4, A9, §4.1/§4.2/§4.4, A4

Container profile probe (same untracked, main, NEW1, NEW2): clone3 ENOSYS, unshare(NEWUSER) EPERM, unshare(NEWNS) EPERM, clone(NEWUSER) EPERM, PR_SET_MM_MAP_SIZE ok, PR_SET_NAME ok.

| check | untracked | main | NEW1 | NEW2 | verdict |
|---|---|---|---|---|---|
| B6 C repro ×3 | ok 3/3 | ok 3/3 | SIGSEGV 3/3 | ok 3/3 | PASS (fixed) |
| A4 jest + Next 16.4.6 SWC plugin (`@next/swc-linux-arm64-gnu`), workerThreads | ok 2/2 | ok 2/2 | SIGSEGV 2/2 | ok 5/5 | PASS (fixed) |
| B4 traced observer (exe/comm/cmdline, pgrep/pidof/killall, process.title, FSPY_LAUNCH, sibling exe exec) | reference | = untracked | launcher identity | = untracked on every row | PASS |
| ps-list (pm2-style) | found | found | not found | found | PASS |
| B4 untracked observer under NEW2 | – | – | – | exe = launcher (D1), comm csleep, pgrep found, pidof/killall by path miss | D1 (accepted) |
| PR_SET_MM_MAP | – | – | – | = 0 | works |
| TSYNC | reference | = untracked | EINVAL | EINVAL | KNOWN (rejected by design) |
| selfexe | reference | – | only the known `readlinkat(O_PATH\|O_NOFOLLOW fd, "")` = launcher row | same | PASS (known row) |
| ELOOP, own seccomp (owntrap), comm after exec | reference | same | same (comm = launcher) | same (comm sleep) | PASS |
| spawnloop 500 maps | flat | 26→27, flat | 32→34, flat | 32→34, flat | PASS |

Probe suite (modes untracked,main,new1,new2, `--repeat-failing 3`, 4 min; `E3-aarch64-probes/`):

| section | NEW2 PASS | D4 / KNOWN | SKIP | NEW2 FAIL |
|---|---|---|---|---|
| §4.1 (14) | rust-overflow-main/thread, go-preempt, esbuild, tsgo, asan-clean, asan-overflow, altstack-race64, fork500, boehm-gc | D4: altstack-churn, vfork-sigaltstack, nested-autodisarm | dotnet | 0 (NEW1 FAILs churn, race64, autodisarm) |
| §4.2 (16) | all 16 | – | – | 0 (see note) |
| §4.4 (12) | all 12 (0 leftovers) | – | – | 0 |

Note: the suite printed FAIL for NEW2 on `ident-odd-paths` and `ident-nest20` only because it compares raw `./pipe:[inode]` rows (dash reading a script from a pipe) between NEW1 and NEW2. With `pipe:[N]` masked, NEW1's set and all four NEW2 sets are identical (equal md5), and the program output equals untracked. Counted PASS (decision log). main FAILs ident-names-shebang/fexecve (comm), NEW1 FAILs 14 rows; both are the pre-#1111/#1112 identity, as on E2/E4.

## Step 3 — §4.6 mechanism matrix

| group | rows | NEW2 |
|---|---|---|
| binaries | dyn-pie, dyn-nopie, static, static-pie, shebang, relexec, execveat, fexecve, symlink-interp | PASS; m-musl-* SKIP (no musl-gcc) |
| process creation | posix_spawn, vfork, fork+exec, raw clone3 (profile ENOSYS → fallback), Rust Command, Node child_process + workers | PASS |
| runtimes | Go/esbuild, Bun, Python | PASS |
| nested seccomp | own filter ± TSYNC: PASS. Chromium with sandbox: untracked BASE-BAD (exit 1: the sandbox needs userns/clone flags the profile denies), NEW2 = untracked | PASS (as untracked); counts as ENV for the sandbox itself |
| heavy fs | git status, git clone, pnpm install, yarn install | PASS |
| ENOSYS paths | clone3 ENOSYS by profile; openat2, faccessat2, statx OK | PASS |
| known gaps | K1 Landlock, noexec TMPDIR | KNOWN; i386 SKIP (aarch64) |

## Step 4 — real cases (modes untracked,main,new1,new2)

Same driver and repo set as E1 (round-1 VM soak cases, target + setup priors), Node 24 and Node 22; with main present the harness buckets every NEW2-vs-main difference. Clone and caches deleted after each repo.

| case | soak class | untracked | main | new1 | new2 | classes (NEW2 / NEW1) | verdict |
|---|---|---|---|---|---|---|---|
| ueberdosis/tiptap c1-build | PASS|MISS_KIND|EXTRA | rc 0, 59 s | rc 0, 59 s, 19109 acc | rc 0, 62 s, 21176 acc | rc 0, 63 s, 21177 acc | PASS|MISS_KIND|EXTRA / PASS | PASS |
| cloudflare/kumo c3-build-kumo | PASS|MISS_KIND|EXTRA | rc 0, 14 s | rc 0, 15 s, 29330 acc | rc 0, 15 s, 31349 acc | rc 0, 15 s, 31349 acc | PASS|MISS_KIND|EXTRA / PASS | PASS |
| chenxin-yan/crust c6-check-types-task | PASS|MISS_KIND|EXTRA | rc 0, 20 s | rc 0, 22 s, 28584 acc | rc 0, 23 s, 29209 acc | rc 0, 22 s, 29209 acc | PASS|MISS_KIND|EXTRA / PASS | PASS |
| pingdotgg/t3code c4-typecheck | PASS|MISS_KIND|EXTRA | rc 0, 59 s | rc 0, 1 s, 31560 acc | rc 0, 1 s, 31596 acc | rc 0, 1 s, 31596 acc | PASS|MISS_KIND|EXTRA / PASS | PASS |
| usekaneo/kaneo c4-typecheck | PASS|MISS_KIND|EXTRA | rc 0, 31 s | rc 0, 39 s, 41781 acc | rc 0, 31 s, 42186 acc | rc 0, 32 s, 42186 acc | PASS|MISS_KIND|EXTRA / PASS | PASS |
| TypeCellOS/BlockNote c3-test | PASS|MISS_KIND|EXTRA | rc 0, 28 s | rc 0, 20 s, 28008 acc | rc 0, 20 s, 33013 acc | rc 0, 20 s, 33013 acc | PASS|MISS_KIND|EXTRA / PASS | PASS |
| xaviergonz/mobx-keystone c4-mobx-keystone-test | PASS|MISS_KIND|EXTRA | rc 0, 35 s | rc 0, 33 s, 4111 acc | rc 0, 34 s, 7508 acc | rc 0, 34 s, 7508 acc | PASS|MISS_KIND|EXTRA / PASS | PASS |
| wobsoriano/vitest-canvas-mock c2-test-ci | PASS|EXTRA | rc 0, 31 s | rc 0, 31 s, 4267 acc | rc 0, 33 s, 5331 acc | rc 0, 33 s, 5331 acc | PASS|EXTRA / PASS | PASS |
| cloudflare/vinext c5-vinext-cloudflare-test | PASS|MISS_KIND|EXTRA | rc 0, 94 s | rc 0, 92 s, 32296 acc | rc 0, 91 s, 40132 acc | rc 0, 91 s, 40145 acc | PASS|MISS_KIND|EXTRA / PASS | PASS |
| klink-ing/squircle c2-klinking-squircle-test-browse | PASS|MISS_KIND|EXTRA | rc 1, 40 s | rc 1, 42 s, 6841 acc | rc 1, 41 s, 8736 acc | rc 1, 41 s, 8736 acc | ENV_FAIL / ? | ENV |
| stefvw93/weft c4-test-browser | PASS|MISS_KIND|EXTRA | rc 0, 25 s | rc 0, 24 s, 9187 acc | rc 0, 24 s, 13478 acc | rc 0, 24 s, 13444 acc | PASS|MISS_KIND|EXTRA / PASS | PASS |
| langgenius/dify c4-lint-tss | PASS|MISS_KIND|EXTRA | rc 0, 24 s | rc 0, 9 s, 53228 acc | rc 0, 8 s, 53387 acc | rc 0, 8 s, 53387 acc | PASS|MISS_KIND|EXTRA / PASS | PASS |
| dmmulroy/overseer c5-check | PASS|MISS_KIND|EXTRA | rc 0, 23 s | rc 0, 22 s, 22262 acc | rc 0, 23 s, 27708 acc | rc 0, 22 s, 27708 acc | PASS|MISS_KIND|EXTRA / PASS | PASS |
| gajus/zod-compiler c1-ci | PASS|MISS_KIND|EXTRA | rc 0, 63 s | rc 0, 63 s, 31733 acc | rc 0, 66 s, 37909 acc | rc 0, 65 s, 37910 acc | PASS|MISS_KIND|EXTRA / PASS | PASS |
| videojs/video.js c4-videojs-sandbox-setup | PASS|MISS_KIND|EXTRA | rc 0, 34 s | rc 0, 35 s, 56566 acc | rc 0, 36 s, 60122 acc | rc 0, 37 s, 60122 acc | PASS|MISS_KIND|EXTRA / PASS | PASS |
| raylee-ai/lancer c1-ensure-electron | PASS|MISS_KIND|EXTRA | rc 0, 6 s | rc 0, 0 s, 1256 acc | rc 0, 0 s, 1352 acc | rc 0, 0 s, 1352 acc | PASS|MISS_KIND|EXTRA / PASS | PASS |
| evcc-io/evcc c3-lint-tsc | PASS|EXTRA | rc 0, 10 s | rc 0, 9 s, 9954 acc | rc 0, 10 s, 10001 acc | rc 0, 10 s, 10001 acc | PASS|EXTRA / PASS | PASS |
| WatsonC-hub/sensor_admin c5-devBuild | PASS|EXTRA | rc 0, 12 s | rc 0, 12 s, 17784 acc | rc 0, 12 s, 20599 acc | rc 0, 12 s, 20599 acc | PASS|EXTRA / PASS | PASS |
| cloudflare/sandbox-sdk c4-examples-check-bundles | PASS|MISS_KIND|EXTRA | rc 0, 9 s | rc 0, 9 s, 3666 acc | rc 0, 10 s, 3772 acc | rc 0, 9 s, 3772 acc | PASS|MISS_KIND|EXTRA / PASS | PASS |
| frontsail-ai/aspicio c1-test | PASS|MISS_KIND|EXTRA | rc 0, 13 s | rc 0, 10 s, 7458 acc | rc 0, 10 s, 8377 acc | rc 0, 10 s, 8377 acc | PASS|MISS_KIND|EXTRA / PASS | PASS |
| cabinet-fe/ultra-ui c2-build | PASS|MISS_KIND|EXTRA | rc 0, 15 s | rc 0, 14 s, 33477 acc | rc 0, 15 s, 47940 acc | rc 0, 14 s, 47951 acc | PASS|MISS_KIND|EXTRA / PASS | PASS |
| yielded-dev/agent c6-typecheck | PASS|MISS_KIND|EXTRA | rc 0, 18 s | rc 0, 17 s, 9076 acc | rc 0, 17 s, 32863 acc | rc 0, 17 s, 32863 acc | PASS|MISS_KIND|EXTRA / PASS | PASS |
| allure-framework/allure-js c1-build | PASS|MISS_KIND|EXTRA | rc 0, 34 s | rc 0, 3 s, 10318 acc | rc 0, 3 s, 10361 acc | rc 0, 3 s, 10361 acc | PASS|MISS_KIND|EXTRA / PASS | PASS |
| Tencent/cherry-markdown c4-typecheck | PASS|MISS_KIND|EXTRA | rc 0, 9 s | rc 0, 8 s, 7973 acc | rc 0, 8 s, 8010 acc | rc 0, 8 s, 8010 acc | PASS|MISS_KIND|EXTRA / PASS | PASS |
| dineug/erd-editor c1-build | PASS|MISS_KIND|EXTRA | rc 0, 31 s | rc 0, 31 s, 26664 acc | rc 0, 29 s, 42188 acc | rc 0, 32 s, 42188 acc | PASS|MISS_KIND|EXTRA / PASS | PASS |
| paperboytm/spool c3-build | PASS|MISS_KIND|EXTRA | rc 0, 6 s | rc 0, 6 s, 4983 acc | rc 0, 6 s, 5412 acc | rc 0, 6 s, 5412 acc | PASS|MISS_KIND|EXTRA / PASS | PASS |

Totals: **26 cases (24 Node 24, 2 Node 22): 25 PASS, 1 ENV, 0 BREAK, 0 CRASH_SIG, 0 FLAKY, 0 timeouts**; boardsesh deferred (DEFERRED_MEM, supervisor). Every PASS case has the same class set as the soak. NEW2 vs main: **true `miss` = 0 in all 25**. The MISS_KIND rows are all `ReadDir>Read` (main recorded a directory read that NEW2 reports as a read: kind-only), plus pattern noise (random temp names), pseudo-fs and one symlink-target per case, the same buckets as the soak. EXTRA = NEW2 sees more than main (expected for the new backend). NEW1 = NEW2 unique-access counts in 20 of 25; the other 5 differ by 0.003–0.25% (weft 13478 vs 13444, the largest).

ENV: klink-ing/squircle (its Playwright run also launches WebKit, whose system libraries weren't installed, only Chromium's; rc 1 in all four modes). The E1 musl-only ENV repos (t3code, yielded-dev, BlockNote, vinext, weft, zod-compiler) all PASS here, so E1's ENV rows are musl gaps, not tracking.

Chromium: weft's vitest browser test runs Playwright Chromium in the container (no sandbox available, so the browser runs as Playwright launches it; PASS in all modes). The Chromium sandbox itself can't start under this profile in any mode → ENV.

## Verdict

E3 aarch64: **PASS.** No BREAK/CRASH_SIG from NEW2; NEW1 = NEW2 up to noise; classes equal the soak with 0 true misses vs main; PR_SET_MM_MAP works under the stock profile; clone3 ENOSYS and the unshare/clone-namespace EPERMs are handled (fallbacks taken, same in every mode). Open: boardsesh DEFERRED_MEM (resume: `nerdctl exec -e N=22 -e ONLY=boardsesh/boardsesh envs-ctr-e3 sh /scripts/e3-cases-in.sh` once no sweep lanes run and MemAvailable ≥ 11 GiB).

Files: `raw/E3-step2.log`, `raw/E3-a4.log`, `E3-aarch64-probes/`, `E3-aarch64-cases/`; scripts in `round2/envs-ctr/`.

## NEW3 (fb9b87d8)
Slots: `main` = 1e28c757, `new1` = NEW2 03fbfbff, `new2` = **NEW3**.

Machines:
- VM rwo: nerdctl `node:24-bookworm`, step 2, A4 and probes. Data: `NEW3-aarch64-vm/e3-out/`.
- GitHub `ubuntu-24.04-arm` Docker containers: step 1 (`e3-main`) and 10 real cases. Data: `NEW3-arm-e3-main/`,
  `NEW3-aarch64-e3-cases/`.

### Steps 1–2

| check | result |
|---|---|
| B6 C repro | main/NEW2/NEW3 ok (3/3 each) |
| A4 jest16 | rc 0; main 7674, NEW2 8190 ×2, NEW3 8214 ×5 (24-access alternation as on x86 E1) |
| B4 | untracked observer: exe = launcher, comm and pgrep right (NEW2 = NEW3); ps-list finds node in all modes; PR_SET_MM_MAP = 0 |
| TSYNC, own trap, selfexe, ELOOP, comm, vfork leak | NEW3 = NEW2 line for line |
| probes | 63 rows: NEW3 60 PASS + 3 D4 except `ident-odd-paths` / `ident-nest20`, which are FAIL against NEW2 only on `./pipe:[inode]` rows (equal set sizes 16/16, 10/10) → noise, PASS |

### Real cases (10, GitHub `ubuntu-24.04-arm` Docker, modes untracked, main, NEW2, NEW3)
| case | soak class | untracked | main | new1 | new2 | classes (NEW3 / NEW2) | verdict |
|---|---|---|---|---|---|---|---|
| ueberdosis/tiptap c1-build | PASS|MISS_KIND|EXTRA | rc 0, 38 s | rc 0, 38 s, 19103 acc | rc 0, 39 s, 21170 acc | rc 0, 39 s, 21170 acc | PASS|MISS_KIND|EXTRA / PASS | PASS |
| cloudflare/kumo c3-build-kumo | PASS|MISS_KIND|EXTRA | rc 0, 16 s | rc 0, 17 s, 29326 acc | rc 0, 17 s, 31345 acc | rc 0, 17 s, 31345 acc | PASS|MISS_KIND|EXTRA / PASS | PASS |
| pingdotgg/t3code c4-typecheck | PASS|MISS_KIND|EXTRA | rc 0, 34 s | rc 0, 1 s, 31557 acc | rc 0, 1 s, 31594 acc | rc 0, 1 s, 31594 acc | PASS|MISS_KIND|EXTRA / PASS | PASS |
| TypeCellOS/BlockNote c3-test | PASS|MISS_KIND|EXTRA | rc 0, 22 s | rc 0, 17 s, 28006 acc | rc 0, 17 s, 33011 acc | rc 0, 17 s, 33011 acc | PASS|MISS_KIND|EXTRA / PASS | PASS |
| wobsoriano/vitest-canvas-mock c2-test-ci | PASS|EXTRA | rc 0, 15 s | rc 0, 17 s, 4265 acc | rc 0, 17 s, 5329 acc | rc 0, 17 s, 5329 acc | PASS|EXTRA / PASS | PASS |
| stefvw93/weft c4-test-browser | PASS|MISS_KIND|EXTRA | rc 0, 13 s | rc 0, 13 s, 9260 acc | rc 0, 13 s, 13714 acc | rc 0, 13 s, 13667 acc | PASS|MISS_KIND|EXTRA / PASS | PASS |
| langgenius/dify c4-lint-tss | PASS|MISS_KIND|EXTRA | rc 0, 25 s | rc 0, 9 s, 53226 acc | rc 0, 9 s, 53385 acc | rc 0, 9 s, 53385 acc | PASS|MISS_KIND|EXTRA / PASS | PASS |
| gajus/zod-compiler c1-ci | PASS|MISS_KIND|EXTRA | rc 0, 37 s | rc 0, 38 s, 31732 acc | rc 0, 39 s, 37909 acc | rc 0, 39 s, 37909 acc | PASS|MISS|MISS_KIND|EXTRA / PASS | PASS |
| videojs/video.js c4-videojs-sandbox-setup | PASS|MISS_KIND|EXTRA | rc 0, 41 s | rc 0, 41 s, 56550 acc | rc 0, 41 s, 60122 acc | rc 0, 41 s, 60110 acc | PASS|MISS_KIND|EXTRA / PASS | PASS |
| dineug/erd-editor c1-build | PASS|MISS_KIND|EXTRA | rc 0, 25 s | rc 0, 25 s, 26662 acc | rc 0, 25 s, 42186 acc | rc 0, 25 s, 42186 acc | PASS|MISS_KIND|EXTRA / PASS | PASS |

All 10 PASS. No NOISE class between NEW2 and NEW3. Unique counts are equal in 8/10; weft differs by 0.3% and video.js
by 0.02%. zod-compiler's extra `MISS` against the soak is 13 rows under one random temp fixture dir
(`tests/fixtures/.emitter-names-ZORDUB`) created only in main's run. It is random-name noise, not a lost access, and is
the same for NEW2 and NEW3.

### Step 1 (GitHub `ubuntu-24.04-arm`, `node:24-bookworm`, at NEW3; data `NEW3-arm-e3-main/`)

| check | result |
|---|---|
| debug fspy* | 231 / 0 / 33 ign (incl. `altstack.rs` 7/7) |
| release `cargo test -p fspy` | 69 / 0 / 32 ign |
| elf loader tests debug / release | 11/0/1 each |
| `-- --ignored` | 32 / 1 (`exe_link_needs_procfs`, needs unshare → env) |
| A4 jest16 | rc 0; NEW2 8212 ×2, NEW3 8212 ×4 and 8188 ×1 |
| probes (arm runner) | 70 rows: NEW3 = NEW2 except pipe noise and **`boehm-gc-altstack` SIGSEGV in 1 of 4 NEW3 runs** (NEW2 1/1 ok, main ok). This is the same symptom as on x86 E3 → repro below |

### Repro (`e3-repro` on `ubuntu-24.04-arm`, run 49094902808; data `NEW3-aarch64-e3-repro/`)
- `boehm-gc-altstack` SIGSEGV over 300 direct runs: untracked 0, main 0, NEW2 13, NEW3 23. Probe loops: NEW2 3/30, NEW3 0/30.
  Both arches combined: NEW2 31/660 vs NEW3 36/660, p = 0.62. This predates NEW3 (B9,
  `findings/envs-ctr-boehm-gc-runtime-altstack.md`).
- `sig-pipe-int`: 30/30 PASS in every mode.

### boardsesh (deferred in phase 1; GitHub `ubuntu-24.04-arm`, `node:24-bookworm` + Node 22)
| boardsesh/boardsesh c1-typecheck | PASS|MISS_KIND|EXTRA | rc 0, 157 s | rc 0, 139 s, 125511 acc | rc 0, 127 s, 128007 acc | rc 0, 127 s, 127825 acc | PASS|MISS|MISS_KIND|EXTRA / PASS | PASS |

PASS. NEW3's extra `MISS` against main is 11 rows: 8 hashed `.next` chunk names, 2 `tsx-0/<pid>.pipe` and one
`packages/web/node_modules/pg` read. All of these appear only in main's run, and NEW2 lacks them too. The NEW2/NEW3 NOISE
of 1310 rows shows this typecheck/build varies a lot between runs. Counts: NEW2 128007, NEW3 127825 (0.14%).

**E3 aarch64 on NEW3: PASS** for NEW3 vs NEW2. Classes are identical, there are no true misses, and step 1 passes. The
`boehm-gc-altstack` crash (B9) predates NEW3: NEW2 31/660 vs NEW3 36/660.

## NEW4 (5a449ad8)
Slots: `main` = 1e28c757, `new1` = NEW3 fb9b87d8, `new2` = **NEW4** 5a449ad8. GitHub `ubuntu-24.04-arm`, Docker 28.0.4
default seccomp, kernel 7.0.0-1020-azure, `node:24-bookworm`, envs-ctr run 49142373839. The VM wasn't used. Data:
`NEW4-arm-e3-main/`, `NEW4-aarch64-e3-cases/`, `NEW4-aarch64-e3-bs/`.

### Steps 1–2

| check | result |
|---|---|
| step 1 debug fspy* at NEW4 | 224 / 0 / 33 ign (NEW3 231 − 7 removed `altstack.rs` tests) |
| release `cargo test -p fspy` | 62 / 0 / 32 ign |
| elf loader tests debug / release | 11/0/1 each |
| `-- --ignored` | 32 / 1 (`exe_link_needs_procfs`, needs unshare → env, as at NEW3) |
| B6 C repro | main/NEW3 ok 3/3; **NEW4 SIGSEGV 3/3 → KNOWN_B6** |
| A4 jest16 | NEW3 8212 ×2 rc 0; **NEW4 SIGSEGV 5/5 → KNOWN_B6** |
| B4, TSYNC, own trap, selfexe, ELOOP, comm | NEW4 = NEW3 line for line |
| vfork leak | flat: maps 32 from spawn 1 to 500 (NEW3 33) |
| probes (arm runner) | 70 evaluated rows. NEW4 64 PASS, 2 KNOWN, 4 FAIL. NEW3 65 PASS, 3 D4, 2 KNOWN. Differences: `altstack-churn` / `altstack-race64` SIGSEGV every run = synthetic B6 → KNOWN_B6, informational. `ident-odd-paths` / `ident-nest20` are `./pipe:[inode]` noise. `vfork-sigaltstack` / `nested-autodisarm` D4 → PASS. `boehm-gc-altstack` PASS (B9 gone) |

### Real cases (10 + boardsesh, modes untracked, main, NEW3, NEW4)
| case | soak class | untracked | main | new1 | new2 | classes (NEW4 / NEW3) | verdict |
|---|---|---|---|---|---|---|---|
| ueberdosis/tiptap c1-build | PASS|MISS_KIND|EXTRA | rc 0, 55 s | rc 0, 55 s, 19103 acc | rc 0, 58 s, 21170 acc | rc 0, 58 s, 21170 acc | PASS|MISS_KIND|EXTRA / PASS | PASS |
| cloudflare/kumo c3-build-kumo | PASS|MISS_KIND|EXTRA | rc 0, 22 s | rc 0, 22 s, 29325 acc | rc 0, 23 s, 31344 acc | rc 0, 23 s, 31344 acc | PASS|MISS_KIND|EXTRA / PASS | PASS |
| pingdotgg/t3code c4-typecheck | PASS|MISS_KIND|EXTRA | rc 0, 50 s | rc 0, 1 s, 31557 acc | rc 0, 1 s, 31590 acc | rc 0, 1 s, 31590 acc | PASS|MISS_KIND|EXTRA / PASS | PASS |
| TypeCellOS/BlockNote c3-test | PASS|MISS_KIND|EXTRA | rc 0, 31 s | rc 0, 25 s, 28006 acc | rc 0, 26 s, 33011 acc | rc 0, 26 s, 33011 acc | PASS|MISS_KIND|EXTRA / PASS | PASS |
| wobsoriano/vitest-canvas-mock c2-test-ci | PASS|EXTRA | rc 0, 25 s | rc 0, 27 s, 4265 acc | rc 0, 30 s, 5329 acc | rc 0, 30 s, 5329 acc | PASS|EXTRA / PASS | PASS |
| stefvw93/weft c4-test-browser | PASS|MISS_KIND|EXTRA | rc 0, 17 s | rc 0, 17 s, 9270 acc | rc 0, 17 s, 13768 acc | rc 0, 17 s, 13767 acc | PASS|MISS_KIND|EXTRA / PASS | PASS |
| langgenius/dify c4-lint-tss | PASS|MISS_KIND|EXTRA | rc 0, 42 s | rc 0, 15 s, 53226 acc | rc 0, 16 s, 53385 acc | rc 0, 16 s, 53385 acc | PASS|MISS_KIND|EXTRA / PASS | PASS |
| gajus/zod-compiler c1-ci | PASS|MISS_KIND|EXTRA | rc 0, 57 s | rc 0, 60 s, 31732 acc | rc 0, 63 s, 37909 acc | rc 0, 62 s, 37909 acc | PASS|MISS_KIND|EXTRA / PASS | PASS |
| videojs/video.js c4-videojs-sandbox-setup | PASS|MISS_KIND|EXTRA | rc 0, 63 s | rc 0, 63 s, 56543 acc | rc 0, 68 s, 60110 acc | rc 0, 67 s, 60117 acc | PASS|MISS_KIND|EXTRA / PASS | PASS |
| dineug/erd-editor c1-build | PASS|MISS_KIND|EXTRA | rc 0, 36 s | rc 0, 37 s, 26662 acc | rc 0, 38 s, 42186 acc | rc 0, 38 s, 42186 acc | PASS|MISS_KIND|EXTRA / PASS | PASS |
| boardsesh/boardsesh c1-typecheck | PASS|MISS_KIND|EXTRA | rc 0, 101 s | rc 0, 81 s, 125518 acc | rc 0, 72 s, 128008 acc | rc 0, 71 s, 127819 acc | PASS|MISS|MISS_KIND|EXTRA / PASS | PASS |

All 11 PASS with the same classes as NEW3, and no NOISE class. Unique counts are equal in 8/10; weft −1, video.js +7.
boardsesh's 10 `MISS` rows against main are main-only random names (8 hashed `.next` chunks, 2 `tsx-0/<pid>.pipe`), as at
NEW3. NEW3 128008 / NEW4 127819 (0.15%), NOISE 1305.

**E3 aarch64 on NEW4: PASS.** No BREAK or CRASH_SIG from NEW4 in real cases. NEW4-only failures are KNOWN_B6 only:
the C repro, A4, and the synthetic altstack probes.
