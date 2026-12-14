# fspy Linux backend (seccomp SIGSYS) — real-world round

## Verdict

**Not ready to ship in `vp run`.** Criterion 1 fails. Three reproducible failures are caused by the new backend, and in
two of them main works:

- **B6** (CRASH_SIG): a thread that frees its alternate signal stack without disabling it dies at exit. Wasmtime does
  this, so `next build` (Next.js 16, Wasmtime inside @next/swc) segfaults. The C repro fails on both architectures.
- **B4** (BREAK): other processes see fspy's launcher as every traced program's `/proc/<pid>/exe` and `comm`, so
  finding processes by executable path or name fails.
- **B2** (BREAK): 32-bit executables get ENOEXEC. main kills them with SIGSYS, so this is not a regression against main.

One more BREAK is classed as a known incompatibility, not a blocker: **K1** (formerly B5), a Landlock ruleset that
restricts execution denies every exec under new. main runs the sandboxed program untracked and loses its accesses
silently; new fails instead. See Known incompatibilities.

Everything else holds up:
- every MISS is explained (40 cases, none a lost access);
- new records about 1.3× main's accesses;
- P4 shows no false cache hits or false misses;
- peak mappings and memory don't grow;
- overhead against main is a 1.6% geometric mean over 58 cases, with no case above 1.19.

| # | Criterion (§7) | Verdict | Numbers |
|---|---|---|---|
| 1 | No BREAK or CRASH_SIG caused by the new backend | **FAIL** | B2 (codespace), B4 (Actions), B6 (codespace; C repro on aarch64 and x86-64). K1 ×2 (Actions, Landlock exec) is a known incompatibility. The other 10 BREAK and 8 FLAKY cases are explained without the new backend: reproduced untracked or under main, load-dependent timing that passed on quiet reruns, cases that can't be repeated, or setuid under no_new_privs (S1, out of scope per §8). |
| 2 | Every MISS explained | PASS | 40 MISS cases (VM 10, codespace 6, Actions 24), all explained: G2–G14. MISS_KIND (1,494 cases) is G1, a false positive in main. |
| 3 | Overhead: geomean new/main ≤ 1.10, no case > 1.25 | PASS | 58 cases (VM): geomean new/main 1.016, p90 1.058, max 1.188 (BlockNote c2-lint). 0 cases above 1.25. Successful tasks only (50): 1.018, max 1.188. |
| 4 | No MAPS growth | PASS | 8 MAPS cases, all sampling or cold-run artefacts (M1–M5). Median peak-mapping increase over untracked: new +12 to +14, main +2 to +6. Tree RSS median ratio 1.00–1.01. |
| 5 | P4: no false hits, every false miss explained | PASS | 15 valid repos, 129 cacheable tasks: 0 false hits in run 3, 0 misses in run 4. |
| 6 | ≥ 30 passing repos on each of aarch64 and x86-64 | PASS | aarch64 160, x86-64 286 repos with a PASS case. |

## What was tested

- NEW: voidzero-dev/vite-task stack #1103, top PR #1105, `e6699521c2086da746873920fa4ae76314a8cd18`
  (freestanding launcher + seccomp filter trapping into a SIGSYS handler).
- BASE (main): `1e28c75721325705e335429105bed172d667b0cb` (LD_PRELOAD backend).
- Cases: JS repos from wan9chi/vite-task-usages, run as `vp run --no-cache <task>` (`vp` from each repo).
  Each case runs untracked, new1, main, new2 (in that order), all four under the same environment;
  a BREAK (untracked passes, new fails) triggers untracked_r + new_r reruns (BREAK or FLAKY).
- Access comparison: each mode's fspy-cli CSV, normalised ($REPO, $TMP, $TOOLS, $HOME, realpaths), compared
  path+kind. new1 Δ new2 is NOISE; main rows neither new run has are MISS candidates, bucketed (see MISS below).
- Environments:

| | VM `rwo` (lima) | Codespace | GitHub Actions |
|---|---|---|---|
| arch | aarch64 | x86_64 (AMD EPYC 7763) | x86_64 |
| kernel | 7.0.0-48-generic | 6.8.0-1070-azure | 7.0.0-1020-azure (from prep logs) |
| distro / glibc | Ubuntu 26.04.1 / 2.43 | Ubuntu 24.04.3 / 2.39 | Ubuntu 24.04 (image 20261129.29.1) / 2.39 |
| CPUs / RAM | 8 / 11 GB | 4 / 15 GB | 4 / 16 GB |
| lanes | 3 × 2 CPUs | 2 × 2 CPUs | 8 shards, 1 lane each |
| Node | 24 default (20, 22 per repo) | same | same |

- Soak: VM 2026-12-11 18:27Z → 02:58Z (8 h 31 min), codespace 18:30Z → 03:11Z (8 h 41 min),
  Actions wave 21:06Z → 02:55Z (cancelled at the soak deadline; shard 3 interrupted mid-repo).

## Coverage

cs = codespace and gha = GitHub Actions (both x86-64); vm = lima VM (aarch64). Unique repos with at least one PASS case: aarch64 160, x86-64 286 (codespace and Actions overlap), 290 overall, 156 on both architectures. 1,665 cases had tracked runs (2,097 cases in total; the rest were ENV_FAIL).

| machine | repos tried | repos done | repo setup failed | incomplete | cases | cases tracked | repos with a PASS case |
|---|---|---|---|---|---|---|---|
| cs | 64 | 61 | 3 | 0 | 276 | 215 | 57 |
| gha | 289 | 258 | 30 | 1 | 1071 | 858 | 244 |
| vm | 189 | 172 | 17 | 0 | 750 | 592 | 160 |

Repo setup failures: gha ENV_FAIL:install ×22, vm ENV_FAIL:install ×14, gha ENV_SKIP:no-cases ×4, cs ENV_FAIL:install ×3, vm ENV_SKIP:no-cases ×2, gha ENV_FAIL:clone ×2, vm ENV_FAIL:clone ×1, vm ENV_FAIL:no-vp ×1, vm ENV_SKIP:disk ×1, gha ENV_FAIL:checkout ×1, gha ENV_SKIP:no-cache-flag ×1

PASS cases by category: cs caching 211, gha caching 589, gha orchestration 259, vm caching 583

Done repos by package manager: cs bun 5, cs npm 8, cs pnpm 44, cs yarn-berry 4, gha bun 32, gha npm 9, gha pnpm 212, gha yarn-berry 4, gha yarn1 1, vm bun 17, vm npm 13, vm pnpm 136, vm yarn-berry 6

Done repos by Node major: cs v22 4, cs v24 57, gha v20 1, gha v22 14, gha v24 243, vm v22 11, vm v24 161

### Classes per machine (a case can have several)

| machine | PASS | BREAK | FLAKY | CRASH_SIG | MAIN_FAIL | MISS | MISS_KIND | EXTRA | NOISE | MAPS | SLOW | ENV_FAIL | ENV_SKIP | HARNESS_ERROR |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| cs | 211 | 2 | 2 | 1 | 3 | 6 | 181 | 210 | 0 | 0 | 0 | 61 | 0 | 0 |
| gha | 848 | 8 | 2 | 0 | 12 | 24 | 794 | 838 | 0 | 4 | 1 | 213 | 0 | 0 |
| vm | 583 | 4 | 5 | 0 | 18 | 10 | 519 | 569 | 0 | 4 | 0 | 158 | 0 | 0 |

Where each non-PASS class is explained: BREAK — VM 4 (B1, B3, S1 ×2), codespace 2 (B2, F6), Actions 8 (B4, K1 ×2, B3,
S1 ×3, F4); FLAKY — F1–F5 and the boardsesh CRASH_SIG run (B6); SLOW — K1; MAPS — M1–M5; MISS — G2–G14 (below);
MISS_KIND — G1; MAIN_FAIL — listed after the anomaly table.

## Blockers

**B2 — 32-bit executables fail to start under new (ENOEXEC).** Specy/asm-editor c5-asm-editor-runtime-test-nativ
(codespace, x86-64) builds and runs static i386 test binaries from node: untracked rc 0 ×2, new rc 2 ×3, main rc 1.
new rejects exec of any non-native ELF (`is_native_executable`: ELF64 of the host machine only) with ENOEXEC, at the root
exec (crates/fspy/src/linux/mod.rs:76-77) and inside traced processes (crates/fspy_preload_linux/src/exec.rs:124-125),
with no untracked fallback. libuv's execvp then runs the ELF as a `/bin/sh` script, which most likely created the file
named by ELF bytes that the test runner then fails to open.
Not a regression against main: main kills the same binaries with SIGSYS (exit 159 under sh).
Repro on any x86-64 Linux (findings/B2-mk-i386.py writes a static i386 ELF, no toolchain needed):
```
python3 -I B2-mk-i386.py a32 && chmod +x a32
./a32                                                 # "done", creates i386-out.txt
fspy-cli-new  -o new.csv  /bin/sh -c './a32; echo $?'  # Exec format error, 126
fspy-cli-main -o main.csv /bin/sh -c './a32; echo $?'  # Bad system call (core dumped), 159
```
Related, synthetic: a 64-bit process making i386-ABI syscalls with `int 0x80` is not traced under new (the filter returns
ALLOW for a non-native arch); main kills it. No real repo hit this. findings/B2-asm-editor-i386-enoexec.txt

**B4 — Other processes see fspy's launcher as a traced program's executable and name.** ItsWendell/palot c2-test
(Actions, x86-64): 3 tests of `scripts/linux-install-lifecycle.test.ts` fail in new1, new2, new_r (untracked 2/2, main
1/1 pass). The helper finds the app's processes by `readlink("/proc/<pid>/exe")`. Under new every program is loaded
in-process by the launcher, materialized as `/tmp/vp_run-<uid>/fspy_preload_<hash>`, so for other processes
`/proc/<pid>/exe` is that file and `/proc/<pid>/comm` is `fspy_preload_<h`; only the program's own `/proc/self/exe` is
fixed up (fix D). Anything that finds processes by executable path or name (pgrep -x, pidof, killall, singleton
checks) misses programs running under new.
```
fspy-cli-new  -o /dev/null /bin/sh -c 'sleep 3 & sleep 0.5; readlink /proc/$!/exe; cat /proc/$!/comm'
#   /tmp/vp_run-1000/fspy_preload_82b8d8dcd7bb6e185fe8630302616810, fspy_preload_82
fspy-cli-main -o /dev/null /bin/sh -c 'sleep 3 & sleep 0.5; readlink /proc/$!/exe; cat /proc/$!/comm'
#   /usr/bin/sleep, sleep (same untracked)
```
findings/B4-palot-proc-pid-exe.txt

**B6 — A thread that frees its alternate signal stack without disabling it dies with SIGSEGV.** boardsesh/boardsesh
c1-typecheck (codespace, x86-64): `next build` (Next 16.4.6, Turbopack) crashes with "Segmentation fault (core dumped)"
in 4/4 new runs on the quiet codespace; untracked 3/3 and main 2/2 pass. @next/swc embeds Wasmtime 38.0.4, which gives
each thread that runs wasm a 256 KiB sigaltstack and frees it in a thread-local destructor with `munmap` only, no
`SS_DISABLE`. Natively no signal arrives afterwards. Under new, glibc's thread-exit `rt_sigprocmask` is trapped, so the
SIGSYS handler (installed with `SA_ONSTACK`) needs a frame on the freed stack. The kernel can't write it and forces
SIGSEGV (SI_KERNEL). lldb: stop in `tokio-rt-worker` right after the trapped `rt_sigprocmask` in start_thread's exit
path (rax still 14). strace: that thread installed the 256 KiB alt stack and never disabled it. Any embedder of
Wasmtime that lets such threads exit is affected, and so is any other library with the same teardown order.
The C repro fails the same way on aarch64 (VM, glibc 2.43) and x86-64 (codespace, glibc 2.39). boardsesh c1-typecheck
itself passed under new on the VM, in the soak and in P3. Why wasn't established: there `next build` collected page data with 1 worker (2-CPU lane) against 3 on the codespace, and the arm64 @next/swc 16.4.6 binary was gone before it could be inspected (an arm64 @next/swc 16.2.7 in another repo embeds no Wasmtime, against 142 `wasmtime-38.0.4` strings in the x86-64 16.4.6 binary).
```
gcc -O2 -pthread -o b6 findings/B6-freed-altstack.c
./b6                                # ok
fspy-cli-new  -o /dev/null ./b6     # status: signal: 11 (SIGSEGV) (core dumped)
fspy-cli-main -o /dev/null ./b6     # ok
```
findings/B6-boardsesh-wasmtime-altstack.txt

Every other BREAK, FLAKY and MAPS case was re-run and explained without the new backend (below).

## Known incompatibilities

These BREAKs are caused by the new backend but are not counted as blockers. In each, main doesn't track the affected
programs either, so new trades a silent tracking loss for a visible failure.

**K1 (formerly B5) — A Landlock exec restriction denies every exec under new.** Lingwcy/eta c4-eta-bot-test, c5-eta-bot-verify-package
(Actions, x86-64): the bot's sandbox (Landlock ruleset handling FS_EXECUTE, allowed beneath the workspace and system
dirs, then `execv`) fails under new with "execv: Permission denied" (c4: 133 failed tests; c5: assertion), 3/3 new runs;
untracked and main pass. Landlock checks FS_EXECUTE on the file actually executed, which under new is the launcher in
/tmp. Under main the real program runs (its preload library can't be read inside the sandbox, so it runs untracked).
```
gcc -O2 -o landlock-exec findings/B5-landlock-exec.c
./landlock-exec /usr:/lib:/lib64:/etc -- /usr/bin/echo hello                          # hello
fspy-cli-new  -o /dev/null ./landlock-exec /usr:/lib:/lib64:/etc -- /usr/bin/echo hello  # execv: Permission denied
fspy-cli-main -o /dev/null ./landlock-exec /usr:/lib:/lib64:/etc -- /usr/bin/echo hello  # preload warning, hello
```
findings/B5-eta-landlock-exec.txt

Why it is not a blocker:
- **main doesn't track it.** Under main, ld.so can't read the preload library inside the sandbox, prints "cannot be
  preloaded: ignored" and runs the program untracked. Its file accesses are missing from the cache key, which can give
  false cache hits without any sign. new can't lose them silently; the exec fails instead.
- **It can't fall back.** fspy's seccomp filter survives exec, so new can't let the program run untracked as main does.

Why it still matters:
- The task stops working, and "execv: Permission denied" doesn't point at fspy or Landlock. Sandboxes that restrict
  exec with Landlock (agent sandboxes, for example) can't run under `vp run`.
- B4 and K1 share one design point: under new the kernel executes fspy's launcher file, not the program. The B4 fix
  design (parts 1–3) doesn't change that, so it doesn't affect K1.

Accepting it assumes fail-closed is the intended policy. Two follow-ups would make it acceptable to ship:
- an error that names the cause (fspy's launcher denied by a Landlock exec restriction);
- ideally a way to run such a task untracked or without caching.

A real fix is possible within the design (sketched in the B4 design note): trap `landlock_restrict_self` and add rules
for the launcher and the channel file to the target's ruleset. But the launcher must then check exec permission for
the program itself, because Landlock doesn't check `mmap(PROT_EXEC)`. Only `execveat(AT_EXECVE_CHECK)` (6.14+) gives
the kernel's answer; older kernels would have to refuse whenever the ruleset handles execution.

## Anomalies investigated

| id | case | class | verdict | evidence |
|---|---|---|---|---|
| B2 | Specy/asm-editor c5-asm-editor-runtime-test-nativ | BREAK | **blocker**: 32-bit executables get ENOEXEC | see Blockers. findings/B2-asm-editor-i386-enoexec.txt |
| B4 | ItsWendell/palot c2-test (Actions) | BREAK | **blocker**: /proc/<pid>/exe and comm name the launcher | see Blockers. findings/B4-palot-proc-pid-exe.txt |
| K1 | Lingwcy/eta c4, c5 (Actions) | BREAK (+SLOW) | known incompatibility (formerly B5): Landlock FS_EXECUTE denies the launcher | see Known incompatibilities. findings/B5-eta-landlock-exec.txt |
| B6 | boardsesh/boardsesh c1-typecheck (codespace) | CRASH_SIG | **blocker**: SIGSYS on a freed alt stack (Wasmtime) | see Blockers. findings/B6-boardsesh-wasmtime-altstack.txt |
| B1 | halo-dev/halo c4-app-test-unit | BREAK | nondeterministic test suite | Root vitest exits 1 on an unhandled "requestAnimationFrame is not defined" after jsdom teardown (all 373 tests pass). Same signature reproduced untracked (2 of 3 untracked triage runs failed; new 3 of 3 passed). findings/B1-halo-test-unit.txt |
| B3 | Moltenship/time c2-a11y (VM, Actions) | BREAK | test-order dependency | 4 hover tests in overlap-layout.a11y.tsx fail when the file runs after the long parity files in the same Chromium page. Vitest orders files by the previous run (failed first, then longest first); in the soak every new run followed a passing run. Triage: untracked and main after a passing run fail the same 4 tests; new after a failing run passes. findings/B3-moltenship-test-order.txt |
| F1 | zyyyyynnn/Prelude c3-test-smoke | FLAKY | timing under load | One Playwright toBeVisible 5 s timeout in new1; the other 5 new runs and all untracked runs pass. findings/F1-prelude-playwright.txt |
| F2 | kenn-io/forge c1-check (codespace) | FLAKY | program exits 130 under load | new2's last step (@effect/language-service `cli.js diagnostics`) printed nothing and exited 130 (Effect runMain: main fiber interrupted); the other 5 runs passed. Reproduced untracked: the step run alone without fspy exited 130 with no output. findings/F2-forge-effect-130.txt |
| F3 | AndersCan/mantaq c1-ready; chlbri/new-package c6-rm (VM, Actions) | FLAKY | case not repeatable | The first (untracked) run passed and generated 17 `.d.ts` files in source dirs; every later run (new1, main, new2, untracked_r, new_r) failed `vp check` on those files after 1.3 s. chlbri c6-rm is `pnpm clean`, which deletes node_modules (vp too), so every run after the first cannot start (untracked_r rc 127). No backend comparison. findings/F3-mantaq-generated-dts.txt |
| F4 | tobynguyen-works/oxim c5-build; All-Of-Us-Mods/Moondark c2-build (Actions) | FLAKY (+MAIN_FAIL); BREAK | build race | `vp run -r build`: a consumer reads a workspace package's dist/ while it is re-packed. main (`@oxim/core/dist/index.mjs` not found) and new2 (`@oxim/astro` entry unresolved) fail; the other 4 runs pass. Moondark (Actions BREAK): two concurrent apps/dashboard builds race on .svelte-kit/output; a VM untracked run failed on the same file. findings/F4-oxim-dist-race.txt |
| F5 | dimaggi-ai/d4research c3-test-ui-regressions | FLAKY | timing under load | One Playwright `locator.waitFor` 10 s timeout in new1; new2, new_r and all untracked/main runs pass. findings/F5-d4research-playwright-timeout.txt |
| F6 | shenghaoc/localcut c1-check (codespace) | BREAK | wall-clock assertion under load | `completes under 100ms` (pure JS, no syscalls in the timed region) measured 122–140 ms in the 3 new runs while the codespace ran at load ≈ 10 on 4 CPUs. On the quiet codespace: 2 rounds × 4 modes all pass (new 4/4); VM passed all modes. findings/F6-localcut-timing-assertion.txt |
| S1 | Koutaro-Hanabusa/myslides c5-setup-browser, SegaraRai/fetchlet c6-setup-browser (VM, Actions); zintljs/zintl c2-browsers (Actions) | BREAK | known out of scope (setuid, §8) | `playwright install --with-deps chromium` runs `sudo apt-get`; under new, sudo exits: "The \"no new privileges\" flag is set, which prevents sudo from running as root" (the seccomp filter requires PR_SET_NO_NEW_PRIVS). untracked and main install fine. Not counted against criterion 1. |
| M1 | wobsoriano/trpc-nuxt c1-build-lib | MAPS | bimodal build | ~1950 or ~3100 peak maps in every mode incl. untracked (3166) on reruns. findings/M1-trpc-nuxt-maps.txt |
| M2 | areal-project/AReaL-Harness c5-verify-ci-suite | MAPS | sampling noise | 4 reruns: untracked 328–850, new 332–909, main 331–856. findings/M2-areal-maps-sampling.txt |
| M3 | alexgaudon/tallyo c2-check-types; Thisisjuke/skills-benchmark c4-instructions | MAPS | sampling noise | tallyo, 3 reruns: untracked 196–684, new 207–544, main 266–472 (3 s case). skills-benchmark: a 0.25 s run with 2 samples; untracked's and main's samples ended before vp's node started (42/44 maps), new's landed on node (273). findings/M3-tallyo-maps-sampling.txt |
| M4 | everton-dgn/boilerplate_solidjs c6-build, ted-too/relayit c3-build (Actions) | MAPS | sampling artefact | Actions untracked peaks 408/705 (MainThread) vs main 1128/1341 and new 1134–1354 (bun.native). Codespace reruns: when untracked's samples catch `bun.native` it peaks at 1118/1332 vs main 1122/1342 and new 1132–1136/1354. findings/M4-bun-native-sampling.txt |
| M5 | liangmiQwQ/vue-oxlint-toolkit c1, ueberBrot/monque c3 (Actions) | MAPS | cold run / single outlier | liangmi: Actions untracked was a cold 47 s run (289); a warm untracked rerun peaks at 1001 vs main 1023, new 945–1021. monque: only Actions new2 was high (9026; new1 6117, main 5912); codespace reruns agree within 4% in every mode. findings/M5-liangmi-monque-maps.txt |
| G1 | many | MISS_KIND ReadDir>Read | false positive in main | main reports ReadDir at opendir/O_DIRECTORY open; new on getdents. strace: those dirs are opened, never listed. findings/G1-readdir-kind.txt |
| G2 | videojs/video.js c5, c6 | MISS | nondeterminism | Race between tsdown's parallel dev/default builds decides which TS probes run; new recorded every outcome; strace matched new's CSV path for path; rerun MISS 0. findings/G2-videojs-ts-probes.txt |
| G3 | soybeanjs/vean-ui c1-build-ui (VM; codespace c1, c2); wobsoriano/trpc-nuxt c3-test (codespace); stefvw93/weft c5-build-static (Actions) | MISS | nondeterminism | TypeScript JS-extension fallback probes under @types/node; some runs skip 6 module names — reproduced untracked under strace and under main; new recorded all 39 in 7/7 triage runs. findings/G3-vean-ui-types-node-probes.txt |
| G4 | telemetry-dev/telemetry c1-build | MISS → spelling | spelling only | Each package process execs `./node_modules/.bin/vp`; all three runs record `packages/<pkg>/./node_modules/.bin/vp`, main also the normalized spelling. Spelling bucket extended to `/./`. findings/G4-telemetry-bin-vp.txt |
| G5 | onmax/comark-ui c1-packages-build | MISS | nondeterminism | tsdown probes `/home/chwan/<pkg>/package.json` (a home path the program cut short, all ENOENT) in some runs only: 3 triage rounds, untracked strace 0/5/0, main 0/0/0, new 0/0/0. findings/G5-comark-ui-home-probes.txt |
| G6 | agritheory/stonecrop c5-lint; webrune-tim/The-Autonomy-Protocol c6-build-storybook (VM, Actions) | MISS | nondeterminism | The lint resolver probes `<component>.vue/package.json` for a different subset of components in every run (main-only 1, new1-only 1, new2-only 2; new1 Δ new2 4). findings/G6-stonecrop-vue-package-probes.txt |
| G7 | theogmiguel/houston c3-build; discordkit/discordkit c2-typegen (Actions) | MISS | nondeterminism | Root `postcss.config.*` probes happen in some runs only: reruns new1 6/6/0, main 0/6/6, new2 6/6/6. findings/G7-houston-postcss-probes.txt |
| G8 | chenxin-yan/crust c4, c1 (codespace) | MISS | c4 nondeterminism; c1 harness artefact | c4: TMPDIR-itself opens happen in some runs only (untracked 0/2, main 2/3, new 0/8 on the codespace; all modes on the VM); new records such opens like main. c1: a prune deleted the Bun cache right before main, so only main re-downloaded. findings/G8-crust-tmpdir-and-prune.txt |
| G9 | samebase/samebase c6-ci-workspace; vite-hub/vitehub c4-build (Actions) | MISS | nondeterminism | A missing optional peer's `package.json` is read in some runs only: reruns untracked 0/0, new1 0/1, main 0/0, new2 0/0. The related Vite optional-peer probes occur untracked too (1 of 2) and in every new run; main never recorded them. findings/G9-samebase-optional-peer.txt |
| G10 | cabinet-fe/ultra-ui c1-build | MISS | nondeterminism | Three `src/*/node_modules` probes happen in some runs only (timing-dependent). 8 runs of new inside strace: the probes strace saw equal new's CSV in every run (3 with, 5 without). findings/G10-ultra-ui-node-modules-probes.txt |
| G11 | JPSAUD501/j3-bots c5-scripted (Actions) | MISS | exec through a symlink (§8) | The test mirrors /usr/bin as symlinks in a temp dir put first on PATH, runs the bot, then deletes the dir. main also reports each program's resolved /usr/bin target; new reports the path as spelled. Checked with `ln -s /usr/bin/hostname`: main records both, new the symlink. The symlink-target bucket can't match because the links are gone at analysis time. findings/G11-j3-bots-exec-through-symlink.txt |
| G12 | eliesgalvira/celda c4, c5 (Actions) | MISS | artefact of main | The missing read is main's own LD_PRELOAD library (`$TMP/vp_run-<uid>/fspy_preload_<hash>.dylib`); new has no preload library. findings/G12-celda-main-preload.txt |
| G13 | 17 Actions cases (justus, stillwind, unduo.me, threadlines, d4research ×2, policystack, marimohub, jazz, ccui, unworklet, palot c6, bitlatch, pluxel, b2b-saas-starter, nuxt-layerscope, zintl c1) | MISS | per-run random names | mkdtemp suffixes, Rust `.tmpXXXXXX.temp-archive`, git `tmp_objdir-incoming-*`/`bulk_fsync_*`, electron-builder `st<random>`, pid/timestamp logs, content hashes the normalizer doesn't fold. Each mode recorded the same number of such paths under its own names (e.g. 589/589/589, 36/36/36, 179/179/179), or the same shape once random tokens are folded (miss-shape.py). findings/G13-per-run-random-names.txt |
| G14 | nkzw-tech/fate c2-build-docs | MISS | symlink alias (checked by hand) | main also opened shiki's `json.mjs` through the pnpm symlink `.pnpm/shiki@4.6.0/node_modules/@shikijs/langs`; new1, new2 and main all recorded the real path `.pnpm/@shikijs+langs@4.6.0/.../dist/json.mjs`, so the file is tracked. The checkout was gone before the symlink-alias bucket existed, so the analyzer can't apply it. |
| E1 | all | EXTRA | main misses accesses | EXTRA is mostly statx/readlinkat from multithreaded processes: main recorded 24–43% of the paths those processes touched, new 98–100%; 72–79% are failed lookups. findings/E1-extra-attribution.txt |

MAIN_FAIL (main failed, untracked and both new runs passed; main-backend issues, listed for context):
- "Failed to spawn process: Invalid argument (os error 22)" from main's `vp run` before the task starts: halo-dev/halo (all 5 cases with a tracked run), kyu-rong/webview-ts (c1–c4; also on Actions), alexgaudon/tallyo c1-build (also on Actions).
- marimo-team/marimohub c3-test: one UI test (`findByRole('heading', …)`) timed out under main only; 2915 of 2916 tests passed.
- chenxin-yan/crust c3-build-task: main rc 135 (SIGBUS).
- release-drafter/release-drafter c1-ci (VM and codespace): workspaces.test.ts fails under main only.
- Actions: qntx/nostr c3-test and wildflowerhealthio/Wildflower c2-test (a compiled test binary the suite builds fails under main), vuejs-ai/vue-tui c1-check (render tests fail under main), kchobantonov/jsonforms-react-renderers c1-build, joeblew999/remy-auth c1-new-app (main's run got ERR_PNPM_FETCH_401 from GitHub Packages mid-task).

## MISS

Buckets (in order; a row lands in the first that applies):
- pseudo-fs: /dev, /proc, /sys — dropped by new by design (fspy_preload_linux report.rs `send`).
- kind-only: the path is in new with another kind (G1: ReadDir>Read).
- spelling: new recorded the same file through `.` or `..` components (new reports exec/open paths as the program spelled them, e.g. `packages/<pkg>/./node_modules/.bin/vp` after `execve("./node_modules/.bin/vp")`; G4).
- pattern noise: per-run names — temp/mkdtemp suffixes (incl. /tmp), UUIDs, timestamps, pids, bundle/chunk hashes
  (incl. all-lowercase hashes in chunks/assets), long ids, nanoids, git object fan-out dirs and temp objects,
  atomic temp files, file names encoding the per-lane TMPDIR.
- symlink target: main's path is the target of a symlink new recorded (e.g. the realpath of `node_modules/.bin/node`).
- cache state: inside a tool cache dir (node_modules/.vite, .cache, _cacache, node-compile-cache, .next/cache, …)
  whose state differs between runs.
- symlink alias: main reached a file through a symlinked directory that new recorded by its resolved path.
- MISS: everything else.

Rows over all tracked cases (path+kind rows; `miss` = rows left after the buckets):

| machine | cases | n_new1 | n_main | noise | miss | miss_kind_only | miss_pattern_noise | miss_spelling | miss_symlink_alias | miss_symlink_target | miss_cache_state | miss_pseudo_fs | extra |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| cs | 210 | 4023577 | 3105682 | 54444 | 57 | 14656 | 20006 | 3 | 1 | 137 | 6485 | 441 | 932406 |
| gha | 838 | 14547087 | 11509154 | 592903 | 977 | 56368 | 181913 | 26 | 4 | 509 | 1973 | 1679 | 2983427 |
| vm | 569 | 10905393 | 8332064 | 341463 | 72 | 44088 | 107277 | 26 | 4 | 1326 | 717 | 1303 | 2544711 |

MISS cases: VM 10, codespace 6, Actions 24, 40 in total. Every one is explained (groups G2–G14 in the anomaly table, explained.json): nondeterministic probes that new also records in other runs (G2, G3, G5–G10), harness artefacts and per-run random names the normalizer doesn't fold (G8 c1, G13), main recording a second spelling of a file new records (G4, G11 exec through a symlink, G14 symlink alias), and main's own preload library (G12). None is a lost access.

## EXTRA

EXTRA = rows both new runs recorded and main didn't. new records about 1.3× main's rows (VM: 10.9 M new1 rows vs
8.3 M main rows over 569 compared cases; codespace 4.0 M vs 3.1 M; Actions 14.5 M vs 11.5 M). Almost all of it is Read
(VM 2.42 M of 2.43 M EXTRA rows; Actions 2.82 M of 2.83 M). By root, about 97% is inside the repo (two thirds under
node_modules, one third elsewhere in the repo), then /usr, the tool dirs, $HOME and $TMP.

What it is made of (E1 and the top EXTRA groups):
- Accesses from heavily multithreaded processes (native TypeScript checkers, linter workers): main records 24–43% of the
  paths they touch, new 98–100%. 72–79% are failed lookups (module-resolution and config probes), the rest existence
  checks (statx). findings/E1-extra-attribution.txt
- glibc-internal opens that an LD_PRELOAD interposer can't see: the dynamic loader's `/etc/ld.so.preload`,
  `/etc/ld.so.cache` and shared libraries (≈1,600 cases each), `setlocale`'s `/usr/lib/locale` and `locale.alias`,
  `/etc/localtime`, `/etc/selinux/config`. new traces from the first instruction of the program, so it sees these.
- readlink/readlinkat, which main doesn't intercept (e.g. `node_modules/.pnpm` symlink resolution).
- `node_modules/.vite` (1,614 cases) and `node_modules/node_modules` probes: Vite's dep-cache lookups and resolver
  probes, mostly failed statx from worker threads.

No EXTRA group points at a wrong path from new.

## Overhead (P3)

VM only (aarch64, 8 CPUs), after the soak, nothing else running. 59 cases picked from soak PASS cases (untracked ≥ 5 s in
the soak, same rc under main; several run much faster warm), spread over duration buckets and package managers, at most 3 per repo. Each case: one
untracked warm-up, then 5 rounds (3 when the warm-up took over 60 s) of untracked/new/main in rotating order, two lanes
pinned to CPUs 0-1 and 2-3, fspy-cli writing to /dev/null. Medians per case over usable rounds (no killed run, same task
exit status in all three modes, at least 3 rounds).

| machine | cases | new/untracked geomean / p90 / max | main/untracked | new/main | cases new/main > 1.25 |
|---|---|---|---|---|---|
| vm | 58 | 1.051 / 1.084 / 1.438 | 1.034 / 1.065 / 1.211 | 1.016 / 1.058 / 1.188 | 0 |

Slowest new/main on vm:

| repo | case | untracked s | new s | main s | new/main | new/untracked |
|---|---|---|---|---|---|---|
| TypeCellOS/BlockNote | c2-lint | 4.7 | 6.8 | 5.7 | 1.188 | 1.438 |
| pingdotgg/t3code | c4-typecheck | 0.7 | 0.9 | 0.8 | 1.084 | 1.302 |
| danieljvdm/effect-cf | c1-bundle-setup | 0.3 | 0.3 | 0.3 | 1.083 | 0.987 |
| kenn-io/forge | c1-check | 103.3 | 111.9 | 104.5 | 1.070 | 1.084 |
| ueberdosis/tiptap | c5-test-unit | 65.3 | 72.3 | 68.0 | 1.064 | 1.108 |
| halo-dev/halo | c1-api-client-gen | 2.1 | 2.2 | 2.0 | 1.058 | 1.053 |
| langgenius/dify | c5-knip | 4.8 | 5.1 | 4.9 | 1.055 | 1.079 |
| raylee-ai/lancer | c4-typecheck | 0.7 | 0.8 | 0.8 | 1.050 | 1.200 |

- 58 of 59 cases are in the table. usekaneo/kaneo c2-test has 2 usable rounds of 3 (new/main 1.031 and 1.035). In round 0
  one of its 26 tasks failed under new with Vitest's "Unhandled Errors: ReferenceError: window is not defined" from
  React's scheduler after jsdom teardown, the same teardown race as B1. Its soak runs passed in every mode.
- 8 cases fail the same way in every mode in the timing lanes (status 1 or 2). Timing lanes run only the picked case,
  while the soak ran a repo's cases in order, so some miss earlier outputs (e.g. kumo c6: a generated `ai/schemas` module). They are in the table; without them (50 cases) new/main is geomean 1.018, max 1.188.
- By duration (successful tasks): under 5 s geomean 1.062 (9 cases), 5–30 s 1.007 (27), 30 s and over 1.012 (14).
  The largest ratios are short runs: BlockNote c2-lint (+1.1 s over main on 5.7 s), t3code c4-typecheck (0.1 s).
- Pass 1 of P3 was partly invalid: both lanes used the same run tags, and the harness's cleanup SIGKILLs every process
  with the run's tag, so each lane killed the other's runs (rc -9). Rounds with a killed run were dropped, and the 21
  cases left with no usable round were rerun in pass 2 with per-lane tags (08:56–10:51Z). A store prune (10:22–10:23Z)
  overlapped one round of dify c4-lint-tss and the last run of tiptap c1-build.
- cloudflare/sandbox-sdk c4 (a 0.2 s failing run) measured new/main 1.34 in pass 1, with new's runs spread 0.22–0.49 s.
  A rerun on the quiet VM gave 0.995 (new 0.201 s, main 0.202 s); the table uses the rerun. Pass-1 data is in
  ~/exp/timing/runs-outlier-first.

## Peak mappings and memory

| machine | cases | new−untracked maps median | max | main−untracked maps median | max | new/untracked tree RSS median | main/untracked |
|---|---|---|---|---|---|---|---|
| cs | 215 | 14 | 920 | 6 | 547 | 1.00 | 1.00 |
| gha | 857 | 12 | 3312 | 6 | 3498 | 1.01 | 1.02 |
| vm | 591 | 13 | 2083 | 2 | 2172 | 1.00 | 1.00 |

MAPS = new's peak mappings > untracked × 1.5 + 200. Eight MAPS cases, all explained (M1, M2, M3 ×2, M4 ×2, M5 ×2): every rerun shows untracked reaching the same peak or main matching new, so none is mapping growth from new. The medians show new adds about a dozen peak mappings per case against 2–6 for main, and tree RSS is unchanged (median ratio 1.00–1.01).

## Cache end to end (P4)

Preview build: vite-plus `0.0.0-commit.0f3dcd277e88d2c5254a39062a56ebf2341e02f5` (voidzero-dev/vite-plus PR 3113 head,
every vite-task crate pinned to e6699521), from the registry bridge (`@voidzero-dev/vite-plus-test` not published there,
so repos depending on it kept their own version). VM (aarch64), 2026-12-11 19:13Z–20:20Z.

- 33 caching repos tried, 15 valid (a run-1 cacheable task succeeded): 129 cacheable tasks.
- Run 2: every task hit.
- Run 3 (comment appended to a source file a run-1 task read): every reader missed — 0 false hits, 0 suspects.
- Run 4 (new file in an unrelated directory; 13 repos had one): 0 misses — 0 false misses.
- 18 invalid: caching disabled in the task config, or tasks failing with the preview (it needs TypeScript ≥ 7.1 beta for
  `vp pack`'s tsgo, or no longer resolves `vite` for some configs), 3 install failures. Preview/repo mismatches, not fspy.
H hit, M miss, N not cached, one letter per task.

| machine | repo | case | impl | run1 | run2 | run3 (edit) | run4 (new file) | edited file | false hits | run4 misses | run2 not hit |
|---|---|---|---|---|---|---|---|---|---|---|---|
| vm | langgenius/dify | c6-e2e-web-build | new | N |  |  |  | – | none | 0 | 0 |
| vm | evcc-io/evcc | c1-lint-format | new | MM | HH | MH | HH | assets/css/app.css | none | 0 | 0 |
| vm | Tencent/cherry-markdown | c4-typecheck | new | NNNNNN |  |  |  | – | none | 0 | 0 |
| vm | pdfme/pdfme | c1-lint | new | NNNNNNNNN |  |  |  | – | none | 0 | 0 |
| vm | videojs/video.js | c2-videojs-spf-build | new | ? |  |  |  | – | none | 0 | 0 |
| vm | release-drafter/release-drafter | c3-test-package-readiness | new | MMNN | HHNN | MHNN | HHNN | packages/cli/src/index.ts | none | 0 | 0 |
| vm | ueberdosis/tiptap | c1-build | new | ??? |  |  |  | – | none | 0 | 0 |
| vm | cloudflare/sandbox-sdk | c4-examples-check-bundles | new | ? |  |  |  | – | none | 0 | 0 |
| vm | pingdotgg/t3code | c2-knip-check | new | NNN |  |  |  | – | none | 0 | 0 |
| vm | ocaml/setup-ocaml | c1-build | new | MMMMM | HHHHH | HHHHM | HHHHH | lint-opam/dist/index.mjs | none | 0 | 0 |
| vm | cloudflare/cloudflare-os | c2-build-app | new | NM | NH | NM |  | packages/error-reporting/src/index.ts | none | 0 | 0 |
| vm | braintree/braintree-web | c2-cdn-build | new |  |  |  |  | – | none | 0 | 0 |
| vm | TypeCellOS/BlockNote | c5-build-site | new | MNM? | HNH? | MNH? | HNH? | examples/01-basic/01-minimal/README.md | none | 0 | 0 |
| vm | zyyyyynnn/Prelude | c2-build | new | M | H | M | H | index.html | none | 0 | 0 |
| vm | usekaneo/kaneo | c1-build | new | MMMHMMHMHHHHMMHHMN | HHHHHHHHHHHHHHHHHN | HHHHHHHMHHHHHHHHMN | HHHHHHHHHHHHHHHHHN | packages/importers/src/http.ts | none | 0 | 0 |
| vm | WatsonC-hub/sensor_admin | c2-check | new | ? |  |  |  | – | none | 0 | 0 |
| vm | cloudflare/vinext | c1-build | new | NNNN |  |  |  | – | none | 0 | 0 |
| vm | cloudflare/kumo | c1-build-docs | – | error: preview-install |  |  |  |  |  |  |  |
| vm | dineug/erd-editor | c4-build | new | MMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMM | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHH | MMMMMMMMMMMMMMMMMMMMMMMMMMMMHHHH | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHH | build-target.ts | none | 0 | 0 |
| vm | nkzw-tech/fate | c2-build-docs | new | ? |  |  |  | – | none | 0 | 0 |
| vm | gajus/zod-compiler | c4-startup-unplugin | new |  |  |  |  | – | none | 0 | 0 |
| vm | wobsoriano/trpc-nuxt | c1-build-lib | new | M | H | M | H | src/client/create-trpc-nuxt-client.ts | none | 0 | 0 |
| vm | xaviergonz/mobx-keystone | c2-mobx-keystone-build-docs | new | NNNNNMN? | NNNNNHN? | NNNNNMN? | NNNNNHN? | packages/lib/src/action/CallKind.ts | none | 0 | 0 |
| vm | paperboytm/spool | c5-build | new |  |  |  |  | – | none | 0 | 0 |
| vm | sigle/sigle | c3-test | – | error: preview-install |  |  |  |  |  |  |  |
| vm | hehehai/x-hiring | c1-build-all | new |  |  |  |  | – | none | 0 | 0 |
| vm | chenxin-yan/crust | c3-build-task | new | MMMMMMMMMMMMMMMMMMMMMMN | HHHHHHHHHHHHHHHHHHHHHHN | HHHHHHMHHHHHHHHHHHHHHHN | HHHHHHHHHHHHHHHHHHHHHHN | packages/style/README.md | none | 0 | 0 |
| vm | Specy/asm-editor | c1-asm-editor-monorepo-build-exam | new | MM | HH | MM | HH | packages/examples/README.md | none | 0 | 0 |
| vm | rjdellecese/confect | c3-typecheck-inexact | – | error: preview-install |  |  |  |  |  |  |  |
| vm | raylee-ai/lancer | c4-typecheck | new | MMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMM? | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHH? | HHHHHHHHHHHHMHHHHHHHHHHHHHHHHHHHHHHHHH? | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHH? | oxlint-plugin-lancer/index.ts | none | 0 | 0 |
| vm | wobsoriano/lexical-vue | c1-ready | new | MM? | HH? | MM? | HH? | packages/lexical-vue/src/LexicalAutoEmbedPlugin.tsx | none | 0 | 0 |
| vm | wobsoriano/vitest-canvas-mock | c3-test-compat | new |  |  |  |  | – | none | 0 | 0 |
| vm | Ngineer101/turbodiff | c1-build-app | new | M | H | M |  | .agents/skills/high-value-tests/SKILL.md | none | 0 | 0 |

## ENV_FAIL reasons

A case is ENV_FAIL when its untracked run fails, so no backend comparison is possible. A repo is ENV_FAIL when setup
fails. Reasons are guessed from the output (public/harness/envfail.py).

| | VM | Codespace | Actions |
|---|---|---|---|
| repo setup failures | install 15, no vp 2, clone 1 (+ skipped: no cases 2, disk 1) | install 3 | install 22, clone 2, checkout 1 (+ skipped: no cases 4, no --no-cache 1) |
| missing secret / env (API keys, DB URLs, .env) | 42 | 22 | 44 |
| test failures (untracked) | 18 | 4 | 23 |
| missing build output (task needs an earlier task's output) | 21 | 12 | 13 |
| rust / cargo toolchain | 20 | 2 | 21 |
| Playwright / browser | 14 | 6 | 15 |
| timeout | 8 | 3 | 11 |
| typecheck / lint errors, task not found, java, OOM, network, docker | 16 | 1 | 10 |
| other / unclassified | 38 | 11 | 76 |

The top reasons are the same everywhere: missing secrets, a task that depends on a step the harness doesn't run, and
real test failures in the repo. None depend on the backend, since only the untracked run decides ENV_FAIL.

## Coverage gaps

- Kernels: only 7.0.0-48-generic (VM, aarch64), 6.8.0-1070-azure (codespace) and 7.0.0-1020-azure (Actions). No 4.18
  (RHEL 8, Node's minimum), 5.x or 6.1 LTS kernels, so older seccomp/Landlock/clone3 behaviour is untested.
- Distros: Ubuntu only (26.04 on the VM, 24.04 on x86-64). No Debian/Fedora/Arch/RHEL.
- musl/Alpine: not tested in this round.
- Workloads: JS repos only; Chromium-sandbox tests ENV_FAIL where userns is restricted; repos needing services,
  credentials or Android/Docker were dropped or reduced to CI-equivalent cases by overrides.
- Disk incidents skipped some cases (requeued; vize stayed skipped: 17 GB clone).
- 32-bit code: on x86-64 only the B2 i386 exec and a synthetic 64-bit `int 0x80` test were run (not tracked by
  new, killed by main); compat-mode syscalls from real workloads were not seen. AArch32 on aarch64 is untested
  (the VM's CPU has no AArch32 EL0).
- Cancellation, signals sent to the task tree, and long-running watch/dev servers are out of scope for this round.
- Overhead was measured on aarch64 only (P3 runs on the VM by plan); x86-64 overhead is unmeasured.

## Repos and commits

Commits are the ones checked out for the run (the same commit on every machine). 335 repos; cells are PASS cases / cases, or the setup failure.

| repo | commit | VM | CS | GHA |
|---|---|---|---|---|
| 0xethen/bogey | 0777129977b3ec110ba171365020cb927cd221b5 |  |  | 3/4 |
| 10xdev4u-alt/openbuff | 8411e346ab97407ef899a809cbd3f6bddc8f0a72 |  |  | 4/6 |
| 2234839/silkpulse | 442284843f51b3550d0bec21802bbe3ec5974ff4 | 1/1 | 1/1 |  |
| 851-labs/tokenmaxxing | e4355b91f0c06c3a60563849d9d690e40a5b7998 | 1/1 | 1/1 | 1/1 |
| Absterrg0/Kurambit | 0d3a170c3d3b5fe95703493e39bc3de840f389ac |  |  | 3/6 |
| actions-marketplace-validations/ocaml_setup-ocaml | 2a5f4425298856783b16b6425e0dbfb08da07e3c |  |  | 2/2 |
| adihex/agentx | bcac21d384c4b2a640f94da604d4c6c79884cb0e | 2/2 |  | 2/2 |
| agritheory/stonecrop | 2b4de1f55684f6d33f110913ece516c9f357ebaa | 6/6 |  | 6/6 |
| aidenybai/cnfast | 06263fb062aa755959ee06d9fb1b8d021d8052b8 |  |  | 6/6 |
| aidenybai/tailwind-stylex | 47aa279959ab539ff837384d6cafa41e86296cb5 |  |  | 3/3 |
| akshat-OwO/flaggy | ee4a68ca06ae2e568835cd38a6acf94bcb8be9ed |  |  | 1/2 |
| aletheics/zeno | 2acb419f099b683aa1544d352419b4277174b6d7 | 4/6 | 3/6 | 4/6 |
| alexgaudon/tallyo | e957a1a497c842485b94baabfb0bf9f33b0f0e44 | 6/6 |  | 6/6 |
| All-Of-Us-Mods/Moondark | d2542351567fd32d08203feda92f6d5d8225964a | 1/2 |  | 1/2 |
| allure-framework/allure-js | f540754593009169a48c934c5e5b1698c5972440 | 5/6 | 5/6 |  |
| allure-framework/allure3 | 9b1c39b818f60686f027eaa4511f1f08a18f5278 | 1/1 | 1/1 |  |
| AndersCan/justus | c5c22b35ba6a6b8cd39d0337c759c4c60de8590d |  |  | incomplete |
| AndersCan/mantaq | c6feb3b4559a9cfe7a9a2ce5dccc6c7630e90597 | 5/6 |  | 5/6 |
| AndrewIngram/tupl | 516b4b17dd92150581e650c65f0807757ba089ae | 6/6 |  | 6/6 |
| AnnaSuSu/Cadro | 78bce193c8285984f97f58ddcf74a9593bb8cf3e | 1/6 |  | 1/6 |
| antdv-next/vue-vapor-component | 460e80d80cb0c7423750a6d9b9fe2bb116f61f10 | 1/1 |  | 1/1 |
| antdv-next/x | 6fa5fccc121939adefd7d47310242ba212c98ed2 |  |  | 6/6 |
| AnthonyFangqing/agentic-ctf-solver-public | 22b5f2cf13e49272601771923cc4e9440f9d824e |  |  | checkout |
| areal-project/AReaL-Harness | d857ab2c0cfe3b951be82cc4eb5ddb11330ab25d | 6/6 | 6/6 |  |
| ArturSharapov/spve | 728757c12ea698e1d4a65dedc608bcd88787e671 |  |  | install |
| audreyt/ethercalc | 2b81bbcc2106458aeed476723615e2de09f10d50 |  |  | 5/6 |
| awaiden/dialex | 1963abce0cef1998cda2e9ff43d8fc12c62e1d67 | 2/3 |  | 2/3 |
| aybinv7/capubridge | c07410707b4677a4e3f6c1c9abefcdb41508fc1a | 5/6 |  | 5/6 |
| aybinv7/capuchoo | a26c97410cc47cbc2a6a4611d86dab3f61738fa9 | 5/5 |  | 5/5 |
| aybinv7/cladd-vue | 772ad900f071bb6eca30b7c19934c32f51cf9159 |  |  | 3/3 |
| baxyz/folioscope | 912d45d6c1e7270c5c509cf42f421f1c2703cf27 |  |  | 2/2 |
| bdbch/inksane | 4d27b97e537dd0413e60a14ee825074969e52cbc | 3/3 |  | 3/3 |
| besscroft/etf | aa5266114b3de30164b7874673443a264348d581 | 3/3 |  | 3/3 |
| beyland-dev/sprue | 27dea2d4533e6c75c46fffee9c25c78c8eb2b10b |  |  | 1/2 |
| binbianlong/vibe-coding-game | 591c2cc8602ad87b85ae7132901d700647aa8ef1 |  |  | 2/2 |
| boardsesh/boardsesh | d78d5dd4e26f9abd2be5637c997a6796c8f857da | 6/6 | 5/6 |  |
| boburning/portcove | 63bd33011b15d23e3be8229de2bbe579118c0638 | install |  | install |
| boringContributor/inb.sh | 877766a48560a93d83a946acc8b4f38e958a791b | 2/2 |  | 2/2 |
| borrowdev/borrow | 34f29f23eb7b63536f2dd9b79957977dc070c07f |  |  | 1/4 |
| botiverse/raft-design | a01ba4a28b40a0185f51adc158de5a3ad4481d84 | 6/6 | 6/6 | 6/6 |
| braintree/braintree-web | 9672fcf9dcd6100b74ca863e8691bb7bfc019dc6 | 3/3 | 3/3 |  |
| braintrustdata/agentbehavior | 1866cffb530c93412719b7d3e243612a11bedf97 |  |  | 2/2 |
| braintrustdata/braintrust-sdk-javascript | 3dce425ca2c6f4325f073abe38e42d759d62b3da | 3/6 |  | 3/6 |
| brandhaug/b2b-saas-starter | f9053a4022a4c4b70527552015107bd6cb83e8e8 | 5/6 | 5/6 | 6/6 |
| brenoepics/routeflux | 804a0fa23e3eb73fb31fca5f9509c01e6f820a01 |  |  | 5/6 |
| buildlucid/lucid-client | accfff3888b0ae10b993a055f0c382f4bceae224 | 2/3 |  | 2/3 |
| builtbystef/better-screenshots | a947021842b1cf39e1693e6d7dd3fb88af55b3da |  |  | 1/1 |
| bulebrainbrand/bloxdjs | b353f0151e7058b356d3e62ee4aadfdf32ed957f | ENV_SKIP:no-cases |  | ENV_SKIP:no-cases |
| cabinet-fe/ultra-ui | e3da186b66e9f79a70dd9d2a5019cab74b047be1 | 3/3 |  | 3/3 |
| campdotdev/bones | 812e3e67d9817f3dd9be11f3b73e75e086f57621 |  |  | 6/6 |
| cascivo/cascivo | 85337616e58afa86b0a64dda0484432d7bd834b6 | 6/6 |  | 6/6 |
| chenxin-yan/crust | eee5648ebd33769c091dad20813ce51a05495b6a | 6/6 | 6/6 |  |
| ches3/anideck | 497b30fa21af590c3b2a07255705cccb08dac387 |  |  | 1/1 |
| Chia1104/solyx | 6266ecb057a4c518ff1442fc8027daf25b565091 | 4/5 |  | 4/5 |
| chlbri/app | 9c1e8e872f90ea966194f53ecedaf51f63028f59 | install |  | install |
| chlbri/new-package | 1ad6e15f1444926c3b8c6dc5339578dd2ea090cc | 5/6 |  | 5/6 |
| cloudflare/cf | c4f8a9df0ba9fb95de58839d5a1dfdcd2c1373dd |  |  | 6/6 |
| cloudflare/cloudflare-os | d1c2c5b94b0985a22250a68f1049d28b028ef7e0 | 6/6 | 6/6 |  |
| cloudflare/cloudflare-os-workshop | 7478a241b84c054d1aadb39493a9944f8752c05f | 2/2 |  | 2/2 |
| cloudflare/kumo | 2217abe5963665947dcdb4836148bee6a7d6f4d8 | 5/6 | 5/6 |  |
| cloudflare/sandbox-sdk | 61cac81b53334b314e4a4daf04486b9cee9b65c2 | 3/6 | 3/6 |  |
| cloudflare/vinext | eb205cb37567659050200a8f3822e7b0aac72c19 | 6/6 | 6/6 |  |
| clowder-run/clowder | 82966a65b1ebdea72ff9214ed91ea035f5ff86e2 |  |  | install |
| CoKoii/agent-forge | 2e7a480b8e4de0a9e8a4e08c43dc635b98412439 | 0/3 |  | 0/3 |
| CoKoii/vite-plus-monorepo | 670393f484415952b89a5a364116589f7db4f89e |  |  | 1/2 |
| commerce-klaus/commerce-klaus | 55b529590bb278ad2ece69f93250eea9a0381a7b | install |  | install |
| conao3/cloudflare-agents-sample | 0c865054f2cae71567742bea7c4e057bf326ffc8 |  |  | 2/3 |
| CorrectRoadH/OpenTickly | 2321cbf644bb2171a1ba465165e3759548a45f38 |  |  | 5/6 |
| csslit/csslit | 331369ee677bc8e9434bbf0302d088e907649926 | install |  | install |
| damianpoole/Loadstone | a8639cc82eada25e650f567016e624a6d51d48c8 |  |  | 2/2 |
| danestves/outlayr | ef23ed1b80d6215129654e0e134ba8a3f1bd1461 | install | install | install |
| danieljvdm/effect-cf | 28f1ee52feaba49cfdf220730eb73b5aaca4d265 | 5/6 | 4/6 | 6/6 |
| deathemperor/infinitus | 4a03ab116ec28b9cd30911967fda5704a7043778 | 4/6 |  | 4/6 |
| deconz-community/ddf-tools | 114970dd43202b7c5008e6985d28d8d06daa2ac1 |  |  | 1/1 |
| deltabox-studio/toolchain | c6068a3053b5835501acc060219a9a61ceb95ded | 6/6 |  | 6/6 |
| diegoavalon/pulse | f2565cc7dc0262646aa5b2e04bc6a46f35cd8516 |  |  | 4/5 |
| dillionverma/bitlatch | b7973aa4f789b1358550c43fd96abd5d9c28659a |  |  | 5/6 |
| dimaggi-ai/d4research | 779a2d6e8ecb3433cc47e713778fd8bc9e641b02 | 5/6 |  | 6/6 |
| dineug/erd-editor | 5ac4bef4c0348cef46ca424637a234aedd33a412 | 5/6 | 5/6 |  |
| discordkit/discordkit | b688d63acfb240a71e94986cdd41a52bfc95bc56 | 5/6 |  | 6/6 |
| djensenius/Telephone-Booth-Operator | a26f2069b05a33f73881387fe59a19b5717929a9 |  |  | 0/4 |
| djobbo/timeline | 157c342f03420a3bf8930f9d4c66eecd1ad9c3bc |  |  | install |
| dmmulroy/cf-twitch | 453f60615aed59462979cf0d8ad342a1b75e4fa0 | 1/1 |  | 1/1 |
| dmmulroy/cf-workflow-pool | 73e0f2f5d3b72d85a17384638716c4b0490e16aa | 1/5 | 1/5 | 1/5 |
| dmmulroy/overseer | 9810d13bb930144ba92a00bc99401fcb886cb8e7 | 1/6 | 1/6 |  |
| dmmulroy/shaledb | fc9b7bbd06c188eec5aaef24386ab1184e414517 | 0/2 |  | 0/2 |
| dr1tch/grove | 467abca37cb0763e6da4d3d629788bafd0f19eea | 3/3 |  | 3/3 |
| Dunqing/source-map-viewer | 69f504e9f44c9c0ac0d632eb4a7332480019862f |  |  | 1/1 |
| eersnington/sideffect | 24d2e93d11d6b8de07c5a15823017850ade82896 | 3/3 |  | 3/3 |
| Effect-TS/slopcop | 48090864b18272182004b44b89ba4a003ffe3281 | 1/3 |  | 1/3 |
| Effect-TS/website | 1427eeb4824c52903227b4f3265ccab4e494bfad | 1/1 | 1/1 | 1/1 |
| elecdeer/tsuke | b04ab50db0ae2a909b484237060c2b550a42c571 |  |  | 4/4 |
| eliesgalvira/celda | 4efc9ba32d73454917922499634bbb2b6e966f38 |  |  | 5/5 |
| Eric-Song-Nop/codemirror-treesitter | a0d9d2dcf09649cadd75229c43a81311bab4e686 | install |  | 4/6 |
| EskiMojo14/history-adapter | 7e2859ff556ce79c5c6deceef3be09fa722c681f |  |  | install |
| ETH-IVIA-Lab/VACP | 371f0bd47166c1ca6accd3e54aa0cf77c3bce6f8 |  |  | 1/3 |
| evcc-io/evcc | e206e7201863beb95ef9886fedcece8a5388ac70 | 4/4 | 4/4 |  |
| everton-dgn/boilerplate_solidjs | f8690f0886ea0b22e5627a6c9886b9a7d54bc4c8 |  |  | 6/6 |
| Fausto95/lucent | 2fac459d52b3f9193464a79aadf06604afe2e27f | 1/2 |  | 1/2 |
| FDFZers/ffhub-frontend-monorepo | 776c6ee2e97444fc9e1028853db1b47b3c710c10 |  |  | 3/3 |
| ferntheplant/baseline | 495e6d7b966fa90b7a7c8feacd1bde4e09fe5d79 |  |  | 2/2 |
| ferntheplant/fjorndotdev | f02bf811686177a6c10ab49164fa03f36f0b9ed0 |  |  | 2/2 |
| fguitton/vscode-gedcom | 5244259d2d4f2610137fa08f0d532dc5e54e74cf | 3/3 |  | 3/3 |
| FliPPeDround/minix | 75d7b6cd4ee610870889fe5ca26f70fc259f7340 | 0/2 |  | 0/2 |
| fossamagna/react-router-amplify | 8458a5aa5a7f1901ed761004c5b7ecf141189cbd | 1/2 |  | 1/2 |
| freecorps/freecorpsNFE | fc3a2a4cea927773b4b3297e2243245f8e1d466a |  |  | 3/4 |
| frontsail-ai/aspicio | e99fd6dc8ef5ffa963fee2b47f6e2a1ecc98b515 | 2/3 |  | 2/3 |
| gabrielAHN/gtfs-viz | a382a28865bf2d5aa98890b9d1a8ce12462ee6d0 |  |  | 6/6 |
| gabrielhamel/event-flow | c9e4c16fac54cc693f43efda1b3367a02a8e2b1e | 0/1 |  | 0/1 |
| gajus/zod-compiler | 523bad3bae98ded8cd84fe89022769f4ee0b968f | 4/4 | 4/4 |  |
| gannonh/kata-code | 9dc3b496ae70e8376ac0e282c72b5d6809797e8f |  |  | 4/6 |
| garden-co/jazz | b894d4f7092f39649d7c4cdc8622ddd64b78622d |  |  | 5/6 |
| gerejedetu/apollon-scrobbler | 3b44ea023ffe8874de35b5399d273ed406d22714 | install |  | install |
| gitify-app/gitify | b1d3b7629fb4e32a5e1ad65188dd795e4cf54a69 |  |  | 5/6 |
| gjermundgaraba/clankersuite | c5072d868a1d5bc600d47e3b87ada52646551a0b |  |  | 3/3 |
| go-to-k/cdkd | 8b72de38dae2b185912452d93781153d03dc2e28 |  |  | 5/6 |
| goat-si/goat | ef346cef7d764a57c9ad35b2e408eb655c809fda | 5/6 | 5/6 | 5/6 |
| halo-dev/halo | ea3de627753c61b1bc2d2a98384438372bae5ce2 | 5/6 | 0/6 |  |
| hamedniroomand/nuxt-layerscope | 7f94b68f0d016cf61dadec1a31df38a5473c074b | 6/6 |  | 6/6 |
| han9088/matchtable | b60467fc31845e17741041a55708033615cbd8f8 |  |  | 0/4 |
| hehehai/x-hiring | 26b22ecf9d4c487008c0a677773bbafa7db60a78 | 3/3 | 3/3 |  |
| heyq02/heyq02 | 94c718f2076f786361f3ebf94d110673b77b7cc3 |  |  | 5/6 |
| howmanysmall/web-template | 3ee7ff72df257279d4b0ee5892bf047fada7bc9d | 4/6 |  | 4/6 |
| hvnxdr/food-deliveries | 3b22aa5a387f6b734fce72a089cd75bbf9b1ada3 |  |  | 2/2 |
| hwkd/neditor | 53be4a4a6c1443164fd98c867f2063dc106aef98 |  |  | 2/2 |
| hyfdev/rsvite | 3ab9f509af97ee43a53f604e58d6b25b9d8ad332 | 0/1 |  | 0/1 |
| hyfdev/taffyjs | 6642ad75ece7d75ac6a9c2c87570f466e5daea25 |  |  | 4/6 |
| hypervel/components | 736b4eb92f777192674e727554ff8e23f2f71732 |  |  | 4/6 |
| ian-pascoe/pi-extensions | b6b0d71b287a4cc10a09b5c4a4eafe75665c4100 | 4/6 |  | 4/6 |
| intlify/intlify | 1ace060407261d670fa955bb6ad0b525f8b74927 |  |  | 1/6 |
| is3a-org/site | f8c0e2c528b95eaa76bc98cf97405a53b01c2753 | 5/6 |  | 5/6 |
| ItsWendell/palot | d716301b816b2cf550e5e5085101aedf1e0664e3 |  |  | 5/6 |
| itzdrli/Pluxum | 82173998a2c65494a0a7e933624114efaf52c942 |  |  | install |
| jacobragsdale/basis-ui | aaa5977c08efeb9d2765e77b5091b475e25d02d6 |  |  | 2/6 |
| jamiedavenport/policystack | d650133722bb03afb8ce001f3358083407423530 |  |  | 4/4 |
| jamiedavenport/stet | 206d0b912aa8ed4ceeff65a584f0e3f643f2ff6e | 6/6 |  | 6/6 |
| jamiedavenport/tanstack | b57de0404dcb2a60792dcb8b085d1b67609bc35b |  |  | 2/2 |
| jamiewilson/aero | c5818434bec5f4d1f2865a18757f3943eca424e6 |  |  | install |
| jeffnyman/quendor | 1a53a4d08046d0e3b37ea35827c4e39f4d21d57a | 3/3 |  | 3/3 |
| JinJieBeWater/toolkit | 074e14e8bcefb405ed4e58be9412d201f2ad7b8a |  |  | 2/2 |
| joeblew999/remy-auth | e5d3e79306fa2dd61310b03f6ec8d60380711e1b |  |  | 5/6 |
| joelbqz/writer-computer | 79b744c17b31422523d725cee3bd26db9b266588 |  |  | 0/2 |
| JPSAUD501/j3-bots | ea309153467dd99bd8540020655fb6e2a838f9a8 |  |  | 5/6 |
| jsnanigans/blac | 3801f7017c11a0b59020107b30e59e2b5330060d | 6/6 |  | 6/6 |
| jswny/trajan | 9c4f764fa8953626730807807225ef67292ce9fa |  |  | 2/4 |
| JunaYa/ddu | d90f04257b109bb25e1d475503edbb13c7cd88a6 | 6/6 |  | 6/6 |
| junyudev/nodex | ee17249cef149243f6cb9178dabf1c3b9c226fbb | 4/6 | 4/6 | 4/6 |
| K-Mistele/stegosaurus | ccb20c85d70cf4029752276dd1b996ab91a11433 | 6/6 |  | 6/6 |
| k0chiii/Refine-demo | 9c4abc27de252eabed14b1e2f5587bb5187b5d6c |  |  | 4/4 |
| kaitencloud/sdk-js | ded993a2b3bb697d6614ffbb02e5b2a554088b65 |  |  | 6/6 |
| kchobantonov/jsonforms-react-renderers | 38400d98453a840e3f1f5f0a730fd9b83d21e178 | 4/6 |  | 4/6 |
| kenn-io/forge | c5d336c859205325985b2e4bae861aaa7d30bdf4 | 1/1 | 0/1 |  |
| kirill-konshin/next-electron-rsc | e7f18a8d340a374d3a60d66443c919a4b32ec522 |  |  | 2/2 |
| klapacz/manotes | 62fc055b001e967d8ab713a163b47cfd972b915c | ENV_SKIP:no-cases |  | ENV_SKIP:no-cases |
| klink-ing/squircle | fb7b23f1828ebe6f3caf4e4db271e912b7cb1d2c | 5/5 |  | 5/5 |
| KOU050223/animeishi | b182dd63b5a6d347a9c23eba52e2d254e4558260 |  |  | 6/6 |
| Koutaro-Hanabusa/myslides | 4afff2d4b536315d8a4bcabe8e4eaa94a60815b2 | 5/6 |  | 5/6 |
| ktsn/visle | 6d456c3a1c3e515eaf27b2c1f180e388933faf02 |  |  | 4/4 |
| kyu-rong/webview-ts | b9a1e769bc49832ed1980d456d6487bd37a8ceee | 6/6 |  | 6/6 |
| langgenius/dify | b2cfc31292a179801a02e89d97397d610da62e35 | 6/6 | 5/6 |  |
| langgenius/mosoo | cccbb0d026ea93165845380d328a2cd6aef3dc7f |  |  | install |
| lcweden/loudness-worklet | 887c0dd60503a357d766f7db5837c6937d19e3db | 4/4 |  | 4/4 |
| liangmiQwQ/vue-oxlint-toolkit | fab027ae7dadf79468828de964e6beac9afd3e86 |  |  | 1/1 |
| libondev/pxd | 3d9281d211db62c5746f9fbc5ecd021359a38d54 | 1/2 |  | 1/2 |
| lilian1315/create-element | 3a1b7289d306acf7af46453429e1d07808006ce0 | 2/2 |  | 2/2 |
| Lingwcy/eta | df04cf0b6135551d91fe5f3736783064785bb963 |  |  | 4/6 |
| lmarkmann/proofbox | 15583f637472c5947c9f11397b5917fc0a11d17e | 3/3 |  | 3/3 |
| load-game/gamedev | a4b84bcbdea42751840927efcdc0b821f5350119 | 6/6 |  | 6/6 |
| ltruchot/seed-pixi-typescript | 6af3599d7ee18f628370271d43325d31daa6e230 |  |  | 2/2 |
| lyufan610610-cpu/dify-showcase | 9bb6a476697c046cb3dfd3dfe25f3f08d68e5846 |  |  | 5/6 |
| mangowm/mangowm.github.io | fa710d40c780a81ed6ee6d2f4230d14a08f97066 | 4/4 |  | 4/4 |
| marimo-team/marimo-lens | ea55290262d5db50ec457e74c3ac5a7ef8ac35f8 | 3/5 |  | 3/5 |
| marimo-team/marimohub | ef5e0dd133e3f4fce8eb494de4050432a3cccf0e | 4/6 | 3/5 | 4/4 |
| marimo-team/mdx-marimo | 18498807f001670da02f3537bb7a4d2baa733ced | 5/5 |  | 5/5 |
| markdown-confluence/markdown-confluence | 39192f0a294039b263aa98d20a35a115ae706570 |  |  | 4/6 |
| MatesEngineer/fastqr | ed0966deebd0a3401131bd63289553a675be8280 |  |  | 3/4 |
| Matt-and-Ari/quackity | 8d2714fc1f3879d18a660aef978155580874a045 |  |  | 2/2 |
| Michael-Obele/svelte-motion | 0bacc28edfeab0662b0ceb50ad4b2fb9af5b3787 | 4/6 |  | 4/6 |
| MiguelsPizza/optical-adjust | 370420461423be19a9d1872e869127e3522215a1 |  |  | 1/1 |
| mikesandoval10creator/Guardian-Praeventio | a9542dcb58937409c05a4c9aa6a53876202ec8ee |  |  | 1/1 |
| Moltenship/time | 716049050d57aa7ac007a2e50864a756a57781e5 | 1/4 |  | 1/4 |
| Mr-Dark-debug/Moonfold | 5f076301e420630638ce37977e4ec04cad498d59 | 3/6 |  | 3/6 |
| MrHacker26/viteplus-playground | fff8210c6569375186346b72ba4ae857d66d3748 |  |  | 2/2 |
| mrpiotr-dev/shortcutter | 48ba381fdbec3409cddf88e848572ef2c2472648 | 3/3 |  | 3/3 |
| mst-mkt/serenity-emoji | 7c3cbbd19b8c83c18549349c22f40f5724ab73b2 | 1/1 |  | 1/1 |
| Muatasim-Aswad/job-tracker | 295e6eaf523c01eefb6f12271e9fd04de67c64f2 | 5/6 |  | 5/6 |
| mubeda/BibCode | b85871770bf3c80db310fc3a3701d1db10107ee3 |  |  | 2/6 |
| Ngineer101/turbodiff | 668bded1bdee7c153355a77a4b98ccfea2c01fde | 1/1 | 1/1 |  |
| nightire/ainotation | 2c5c7aa311781be257ed431959640107aa086afc | 5/6 |  | 6/6 |
| nkzw-tech/codiff | 26649b2c4f5bdb846c05b2e3f564cb08503da27b | 5/5 | install |  |
| nkzw-tech/fate | 2e7cacabb82eda2335fef74c7b4ea15c97be0c31 | 4/5 | 4/5 |  |
| Nowely/marked-input | 29e2af8424288b0453bf4d54c1de3b681a9eaa82 |  |  | 6/6 |
| noxaur/finite | 1995b1a4433991519c21d055d3ed6b47888c5ddb |  |  | 5/6 |
| nulab/bee | d0d6bf18c23c0f45eb2032ddfeffb9bebe40a7d4 |  |  | 4/4 |
| num-scope/pix | da01b3e12d2ed17705e1909c4f80a5daae80ddc3 | 4/6 | 4/6 | 4/6 |
| ocaml/setup-ocaml | 0544365e46965d3633fc34d62ffa89932aaba0ad | 4/4 | 4/4 |  |
| ohbug-org/ohbug | 261f2807cfe94475bc5094a75a5a2e874dafa715 | 1/1 | install |  |
| onmax/comark-ui | 5d5382cdb6fbbc108e9331657b294031212e6247 | 1/1 |  | 1/1 |
| open-element/openelement | f0eb2b3640ded99b79dda13a70477b14402a6a7c |  |  | 6/6 |
| openstatusHQ/health | dd98e237d9336b5f603fd60e7c07c1c19e74d65d |  |  | 6/6 |
| OrbisK/vue-use-barcode-detection | c15c4874409982d614d11db44eb9ca9446749f78 |  |  | 4/4 |
| orval-labs/orval | 9d483e7066e2fc222f1595350f74127451d33977 |  |  | install |
| ottertrail/ottertrail | f2c97ad8809541adff53a4d90dcb84bf8aff4761 |  |  | clone |
| ouzhou/react-canvas | 3977607af96b848979d673f421ffe45793ff291e |  |  | 1/2 |
| owocc/OpenScene | bd22d8b55175fcec0f45bb4b269f2d62871515ae |  |  | 0/3 |
| paperboytm/spool | 4c94d68d9ba00b01053250393fd0eb2e1342f50d | 5/6 | 5/6 |  |
| patryksztuczka/boberstack | 37fc3b3db632fe190e8e5311ecb1a1de37fa3bee | 0/3 |  | 2/3 |
| pdfme/pdfme | edb3663dbe075321551772627735e729d6d46d72 | 2/4 | 2/4 |  |
| peter-gy/anywidget-mcp | c1e08a1536f9302076728bafafa0892106075b97 | 4/4 |  | 4/4 |
| peter-gy/pyobservablejs | bd4ef0f9e5913c06c40842c2ea15168ddd5074dc | 2/2 |  | 2/2 |
| Phauks/magna-carta | 59a37e901ce9c3e9b194dbdc2235c78b73f07a23 |  |  | 1/2 |
| Phoenixmatrix/timelines | 1cb2c6fb659af593c528bef639bb479018314c37 | 0/1 |  | 0/1 |
| phthalo-dev/typestyles | b314900deb6f2874fa3901a5044744d5a4be10fd | 5/5 |  | 5/5 |
| pingdotgg/t3code | 7d13649477b8700a1842f553dd275f12e57017c2 | 4/6 | 4/6 |  |
| pitlane-tools/templates | dc54fa81877a71f08039e0d916935a0d60b1210a |  |  | ENV_SKIP:no-cases |
| pkc918/mpc-plus | db91f9f058ddb926caff393807679f71f386835a | 4/4 |  | 4/4 |
| pkishorez/monorepo | 1df7ac7f301367fb5887494e095a18c870ea18f2 |  |  | 1/3 |
| PluxelJS/pluxel | bca0610a58e290cfc985028f515f3047a3828578 | 3/6 |  | 3/6 |
| pondorasti/pondorasti | 08e4578dab444a62d5aa602d89eee161246f352c | 2/2 | 2/2 | 2/2 |
| pradel/esbuild-node-externals | 11df4dc1d20531e9640ce5cfb076309117162cad | 4/4 | 4/4 | 4/4 |
| pradel/stackspulse | b5f36229ddf8d310d946cece5aaefdecbb431f9e | 2/3 |  | 2/3 |
| qntx/nostr | bd794e21bf8e4ea6b7e8bee5063c9dc71690b362 | 3/3 |  | 3/3 |
| qntx/wallet | f9f6a00fda6f612c2edf1aa5603c55583d2c92f4 |  |  | 6/6 |
| Quackzoer/nix-homelab-tui-manager | e502e8f93335b8572a3b05c69e1855b74625718a |  |  | 2/2 |
| QuarticCat/detypify | 983a887e553b42725d2555695b7bbfac982117dc |  |  | install |
| raisiqueira/taipa | 21253afd7bd99d0ad0edf4a10d00bdef4a510973 | 4/4 |  | 4/4 |
| raylee-ai/lancer | 78307bfdaf80d776ebf17d32509fd63c18c730ba | 3/6 | 3/6 |  |
| rectangular-labs/vite-plus-monorepo-template | 55cf58c1042bc48b80c3d2a91e18019446f06c7b | install |  | install |
| release-drafter/release-drafter | 1a3ec26e193d4fcaaeb9f8c9e689574ccfbfe9bf | 6/6 | 6/6 |  |
| remoodle/heresy | f99b950a4738b448cccc5531b3b0d977c88f3dd5 |  |  | 6/6 |
| ren-yamanashi/awscdk-lint | 3009a597300b0c49596f29ed4c124a132ca04439 |  |  | 4/4 |
| retronew/ui-kit | 89c8e4d24448a36c5b088a3e6e69427a07924dd6 |  |  | 5/5 |
| rjdellecese/confect | a801a0676a03ae8c228820b8ddd0ee9ac87c5355 | 3/3 | 3/3 |  |
| robertf224/party-stack | 45791f6544288f97dd4662701d16d20a4ca8a73a | 0/1 |  | 1/1 |
| rycont/dalbit-yaksok | 0672c3f7167ecf4dc009dc834b644c68bfa9d99a | 0/1 |  | 0/1 |
| Rykuno/holy-stack | ce4310c93215d8dfe97a76d7f5eee61e1d9caa0c |  |  | 0/2 |
| ryoppippi/nix-vite-plus | 5f825cf351c6b55760de73dacf1ecc5baaf6e9b0 |  |  | ENV_SKIP:no-cases |
| rzzf/imgfmt | 5ec6b089001808e440123d2159adf7e7c01670ec |  |  | 3/3 |
| sakura-flutter/tampermonkey-scripts | fea2535f3f0b3ce1f3c1a250bab181d5ef9f7a51 |  |  | 1/1 |
| samebase/samebase | 8c8b75aa5ec816179c9a3ea05d17f370a7fc1ff3 | 4/6 |  | 4/6 |
| saminnet/flarewatch | b746a858ae96c137ae72ffd80413321b6b6383e7 | 4/4 |  | 4/4 |
| scatool/cli | 75844321de5b2fe84ff1e3d3cfb7be3f4f21c0eb |  |  | 4/4 |
| scatool/exscalibur | c596ff2afa26524dda7fb24e1222d673a9faa5f7 |  |  | 2/3 |
| ScobarDen/family-hub | 816c1d708d07c46a7ae27647a5612dcbd5a64e2e |  |  | 4/4 |
| ScoreSaber/encore | 8d052e2a4ae697a357aa8b31b8580af1d7cb7ef6 | 3/3 |  | 3/3 |
| Sdju/projector | 2507350f236ca677718311496b6862a952caf3b2 | install |  | 2/6 |
| SegaraRai/fetchlet | 9fd8cbd6c4c78955b889a05b369d890727fa14d9 | 4/6 |  | 5/6 |
| SegaraRai/fraci | 8da612783259cab8f13f3a6330d91a8621f620a4 | 6/6 |  | 6/6 |
| SegaraRai/lingui-for | 5b0c94f241435f5879999190eb9f508b5e723b94 | 3/6 |  | 5/6 |
| SegaraRai/stillwind | e41ecf72e614d49115ced1c1cc325458d6c06728 | 2/6 |  | 2/6 |
| Self-Engine/self-engine | 109fceea47510c6c0bd45a08b843e574d477ff2f | clone |  | clone |
| sergiodxa/monorepo | a02e72f0baabdf2cda53d1a3f32ef2449a59650d | 0/1 |  | 0/1 |
| shenghaoc/localcut | 7d70721c693a79407fa1f12329715a3d744808af | 5/6 | 4/6 | 5/6 |
| shiguredo/media-processors | 79c87cd5c066a0a9abea979044c38c69603a85e8 |  |  | 6/6 |
| sigle/sigle | 94b5f2ffc81fd998ac806c4ae87d8c38c1533b87 | 1/3 | 1/3 |  |
| silen-z/fiveway | 9b7e016ac2cff589e2b9a1779f161ae1c14682b7 | 2/2 |  | 2/2 |
| simoncrypta/rwgql | ad8f671283fb699e0b301129853e50d72728c4fc |  |  | 1/2 |
| skygenesisenterprise/astron-collection | a603b78ad4a85520479a2c5ee2723ba05ae389c6 |  |  | install |
| soybeanjs/vean-ui | f941f528efb1a4e58440f1c66854d6a63fc77c2a | 2/2 | 2/2 |  |
| Specy/asm-editor | 8c8f649b9157736673487cf551aae9a507bcbb9b | 1/6 | 1/6 |  |
| spinualexandru/sourceshot | 0b57263fd1b25986ffcdede0cb143e1435abc06b |  |  | 3/4 |
| stefvw93/weft | fc65dde27c37034dc10299e7ea5c0f32ed15edfc | 5/5 |  | 5/5 |
| stefvw93/wych | 2dce577f5b11df736f765cc22a3bb2795bb83e06 |  |  | 2/3 |
| supabitapp/supaterm | caa5789b33c24074ab2e365e31a2b8322313d38c | install |  | install |
| svar-widgets/calendar | a16a9becd1c89bf8d1cfe12f7a51c840b5ebc0f1 |  |  | 5/6 |
| svar-widgets/comments | ee32874515d92d3a6eee01a79df2970db87e5d90 |  |  | 1/3 |
| svar-widgets/filter | ec1cf306babdff53ddaa367b637599e8bcd50c17 |  |  | 3/5 |
| svar-widgets/grid | 838e99cbde1c733b47e7444a0390e85960afc66a |  |  | 4/6 |
| svar-widgets/tasklist | e27d713593af4c47787697f4074b2e46747aec82 |  |  | 1/3 |
| svar-widgets/toolbar | f64eaa9719038a04cc91ce59066c41f5692f4c28 |  |  | 1/3 |
| svar-widgets/uploader | c7ecc27e711bd980624055c7536a41cd15584a00 |  |  | 1/3 |
| syumai/void-docs-ja-unofficial | 39812a3849b88898a460474e6490e6e27faccccb |  |  | 6/6 |
| taskylizard/kanikou | 1508039d57b1be1bd87ddf0526ec06dba54fee9a | 2/3 |  | 2/3 |
| tdeaks/stopcock | eccc22529636b420929726b0bca6eeeca28ea864 |  |  | 3/4 |
| ted-too/relayit | cd49daf1221604aa19a9bce4a482c9f343d87024 |  |  | 6/6 |
| tedix-hq/tedix | 5d0695945d1e8d426f818df9c09e0dbcb8c9c0b9 | 1/3 |  | 1/3 |
| telemetry-dev/telemetry | 248a3a82b8e6be984749e7bc957a3fcec9884d5a | 1/2 |  | 1/2 |
| Tencent/cherry-markdown | 4155c2a00e9033e5904bce2c081274de935fffd9 | 3/6 | 6/6 |  |
| Terminal49/API | 5b11386820aaddcd0ad97172d258bca4c22f90e5 |  |  | 5/5 |
| TheAlexLichter/wiktapi.dev | 886100d7fbddb1af4e50f5df414ed04f6522c7e7 |  |  | ENV_SKIP:no-cache-flag |
| thedannywahl/cssdoc | 97edb216e43ae22eb799a6756ccd77b74b803086 | 6/6 |  | 6/6 |
| theogmiguel/houston | 028fea51efc6aa458d815fbe37472e7cd7f39751 | 3/6 |  | 3/6 |
| ThinkEx-OSS/thinkex | 14150c28ca83832e43588f190481032bd6bd2740 | 4/4 | 4/4 | 4/4 |
| Thisisjuke/skills-benchmark | 4bc771b2b817c59934e3ecfb6ff78c15129a06d6 | 6/6 |  | 6/6 |
| thomasfosterau/effect-connect | e19be7e6154bb66fa576e83af9f0b1ef154c1175 |  |  | 2/2 |
| Threadlines/threadlines | 45d293bf356e746e0bc59f3343fcf00a7b99ad4f | 4/6 |  | 6/6 |
| tinas/formtree | a7c551ff9e215c9e1cd298468f95ea97f68a3756 | 4/4 |  | 4/4 |
| TituxMetal/FORK-ardoise | 59d82a7358db17b4c86d84194095e5ce7c3dd877 |  |  | 3/4 |
| tobimori/dyad | 06afa84996bab1d5ab6d71143fb2dd3e01bbc2cf |  |  | 2/2 |
| tobynguyen-works/oxim | 06e231f03ab7016accadcfbed39bb995c3f92e63 | 4/5 |  | 5/5 |
| tonyblu331/gerstner | c3e94d9eed250fb3c1bc4ab11e175e8460820555 | install |  | install |
| torusresearch/torus-cli | 251b5ada7a41f113e0f5668d51a47882f708108e |  |  | 1/1 |
| trident-rm/herkules | 41193dac2498e3b56c12c9f5829befa02094b160 |  |  | 3/6 |
| tyler-mitchell/type-atlas | 9c06f9f8c3753f9b66134a05adf3b6528c9bfdf9 | 5/6 |  | 5/6 |
| TypeCellOS/BlockNote | 8b3c94ec557ee8997348481cfb38082d334ff14f | 6/6 | 6/6 |  |
| ubugeeei-prod/ox-content | f89c1062844f611bf0e0c5dc7edb6d4cd2f37119 | 3/6 | 3/6 |  |
| ubugeeei-prod/oxlint-plugins | c0f2a1f192cd818f6910ac347847c44b8be431c5 | 3/6 |  | 6/6 |
| ubugeeei-prod/vize | 55aac8bc813ec55804b7ec0cefee35cb1ac67688 | ENV_SKIP:disk | 3/6 |  |
| ueberBrot/monque | adb2d2ae67d21a061536ecfd4bf74bbc96d4487e | 5/6 |  | 5/6 |
| ueberdosis/tiptap | 018ab5478ccc7f3120486d0f94f3268732f5311b | 6/6 | 6/6 |  |
| uinaf/design | 6550e770b5997b96c27e29652c1d2f6b2250e189 |  |  | 1/2 |
| UnDuoMe/unduo.me | 2cab345f5f56ed3b22adb8852128f3189dd2e567 |  |  | 5/6 |
| unplugin/unplugin-turbo-console | 35f094c5203c7ae25e1843401790d1e1d03b8395 |  |  | 1/2 |
| usekaneo/kaneo | e46680d28a00be1173922ad065ca69243e30ab31 | 4/5 | 4/5 |  |
| uwu/flora | daf77dacf1c077859ad286b032057a32d000f0c9 | 0/2 |  | 0/2 |
| Vaalley/pokemouille | 03acad4af170b5006cbbfc4724ad99d9f4d7cadc | 1/3 |  | 1/3 |
| vadimvalov/zhongwen | 56e51ef898b88c03a567bfd63c380b89ff2ebfd9 |  |  | 2/2 |
| vaebe/ccui | 22ad5442b959905996975d2bfcf6fbb4fcea5415 |  |  | 4/6 |
| vemonet/typodown | 7e96232cb3e21fc90790c06943c70d4835472de3 | install |  | install |
| videojs/video.js | c41f3e58ec1110ccb9405cc3de90ea259083210f | 6/6 | 6/6 |  |
| vite-hub/vitehub | abddfce45b3a78974142128ca34d7b9e6efb9c99 | 3/6 |  | 3/6 |
| vuejs-ai/vue-tui | 1fa714f054be67eb42243769dbf988686169f550 |  |  | 3/3 |
| Vulcio/Oneverse | 86113b2e267e053b8555a0adcb0c0205760c6b30 | 5/5 |  | 5/5 |
| VV01T3K/vitask | 15e379c99fdd3a92935fe768ac1accf3309b5eb8 |  |  | 4/6 |
| wangfire/cdss | cd40093b270f47ccb362a824e712d669b4143dbd | 0/1 | 0/1 | 0/1 |
| WatsonC-hub/sensor_admin | 43cf0d1fa5d272984e249820916a0cf95c0ad343 | 4/6 | 4/6 |  |
| webrune-tim/The-Autonomy-Protocol | f1522979a36dbfae1c35dc02228ac0e505bcdbae | 2/6 |  | 3/6 |
| wildflowerhealthio/Wildflower | 4f8e1c0052271255ab065dde557ff93cb5987b7d |  |  | 5/6 |
| wobsoriano/lexical-vue | 11fcd28054b5ad09f5b7f6254c5ea6b0e7fc0609 | 1/1 | 1/1 |  |
| wobsoriano/trpc-nuxt | 6b2b2ba86e6b15adb7d5c88a785adba1f050cac5 | 2/3 | 3/3 |  |
| wobsoriano/vitest-canvas-mock | 8fb49f8dd6f84ac031c3b2e39da539b445273b86 | 3/3 | 3/3 |  |
| x-ryoppippi/nishiki | 2e64065565034176c920fa9c9d0386acab92d449 |  |  | 4/4 |
| xaviergonz/mobx-keystone | df94614d0adcd39b9d77a66e91f0fcea28fa9dbe | 6/6 | 6/6 |  |
| xcvzmoon/pdfcn-vue | 7f843cfe0f1db36cedfd80721dbf48d3232c1725 | 6/6 |  | 6/6 |
| xmlking/chakra | a8a5b438e7a5bb1ae71e579bbfeea65b1f24a728 | install |  | install |
| yangshun/tilery | 5407bea5938b3d19b33ed4715568d887cd03b0d0 |  |  | 2/2 |
| yielded-dev/agent | 925ab0c1e57a4c7747ba390caa1344445291bdf4 | 4/6 | 0/0 | 4/6 |
| yielded-dev/sync | 69ee4c3214e1bc2da9fd007bda2f72c4e0b1c093 | 3/6 |  | 3/6 |
| yldm-tech/forma | 47e6567fdc5d6b03393f5a4eeedf0b163ea5fc92 |  |  | 5/6 |
| yssf-c/glui | 7ed03706079d846875ab9fbd5502f9f972f6a5fa |  |  | install |
| yuichkun/unworklet | eaaa0b2db3b97d5de604203ff5eed8d923d61937 | 5/6 |  | 6/6 |
| ZelinZhu-Richard/z9code | 36529fffddb6a9a056f3089d985428de3a77773d |  |  | 3/6 |
| Zhangdroid/drever | 502eff05d9b629370b51ee03cafceb571562e3c2 | 4/6 |  | 4/6 |
| zintljs/zintl | ee046d6b1fc8637fe0d7b0f49c2f31ff7f04e273 |  |  | 4/6 |
| zyyyyynnn/Prelude | 2aa623a7090421cdc7f1b43fbd54bb17ecc61557 | 3/4 | 4/4 |  |

## Method notes and decisions
- P3 timing lanes, unlike soak lanes, do not clean TMPDIR per repo. For some repos (deltabox-studio/toolchain c5, discordkit c1) every tracked run, new and main alike, left a `vite-task-fspy-*.shm` file there; untracked runs never did. fspy-cli alone and short `vp run`s leave nothing. This is not a difference between the backends, and the files were removed during P3 to keep disk free.

- P5 harness fixes (public/harness/timing.py): the report skips the per-repo `done` marker; run tags are unique per lane
  process; new/main runs record the task's own exit status from fspy-cli's summary line (fspy-cli itself exits 0); the
  report keeps only rounds with no killed run and the same task status in all three modes. The analyzer and classes
  were unchanged; VM, codespace and Actions results were reclassified with the final analyzer before aggregation.

DECISIONS.md lists every judgement call (analyzer rules, overrides, disk guards, Actions use).
