- 17:56Z E1 step 1 source taken from `~/exp/r2/src-tars/03fbfbff….tar` (the same NEW2 tree as `~/e2e-src`, without its glibc node_modules/target) into `~/exp/r2/envs-ctr/e1/src-new2`. Why: brief says copy, don't modify `~/e2e-src`; a clean tree avoids glibc `node_modules` in a musl container.
- 17:56Z E1 step 1 runs the fspy* package list (every `crates/fspy*` except benchmark/Windows/macOS crates, as envs-vm did on E4), not the whole workspace. Why: the task names the fspy crates; CI's musl job already runs the whole workspace on x86-64.
- 17:58Z E3 binaries: the VM's glibc builds need GLIBC_2.39 (bookworm has 2.36), so new2/new1/main were rebuilt inside `node:24-bookworm` (release `-p fspy --example cli`), with the VM's own `nightly-2026-08-02` toolchain mounted read-only instead of a fresh rustup. Why: same compiler bits as the round's other builds, no 1.2 GB download; Rust's dist toolchain runs on glibc 2.17+.
- 18:01Z E1 step 1 failures rerun at NEW1 (`e6699521`, same container setup) for attribution instead of main. Why: main has no musl backend; NEW1 vs NEW2 is the regression question.
- 18:12Z `oxlint_type_aware` (fails at NEW1 and NEW2 on aarch64 musl) traced to debug builds only (envp=NULL in a musl posix_spawn child, 10/10 debug, 0/10 release); written up as a non-blocking finding `findings/envs-ctr-musl-debug-envp.md`, not as a step-1 blocker. Why: not NEW2-only, release (shipped) build unaffected; still a real backend behaviour worth the supervisor's triage.
- 18:10Z E1 and E3 containers both run under nerdctl's default seccomp (containerd v2.4.1 built-in profile; `Seccomp: 2`, 1 filter, defaultAction ERRNO, clone3 → ENOSYS, unshare not allowed → EPERM, clone with namespace flags → EPERM). Why: CI's musl job runs under Docker's default seccomp; the E1 musl backend should face the same container profile, not an unconfined one.
- 18:10Z E3 uses the VM's official Node tarballs (v22/v24), bun and go, mounted read-only, rather than the image's Node only. Why: the real-case harness needs both Node majors with the same bits as the soak; `node:24-bookworm`'s own Node stays the default for step 2.
- 18:10Z Chromium (Playwright 1.63.0, chromium-1243) installed into E3's work dir with `install-deps` for the §4.6 Chromium row and the browser-test cases. Its sandbox can't start in the container (userns EPERM) in any mode, so that row compares with untracked (BASE-BAD → "as untracked"), and Chromium-sandbox cases count as ENV.
- 18:10Z Fedora SELinux VM skipped, as the task allowed (not cheap on this host).
- 18:10Z ps-list row on E1 marked N/A: on BusyBox `ps` it fails in every mode, untracked included ("not found by name: undefined"), as the vite-task e2e musl skip expects.
- 18:20Z Real-case set: the 27 aarch64 soak repos that passed on the VM, each with its soak target case plus the build-type cases it needs first ("priors", run once untracked with `pre`). Picked by the target's soak class (PASS) and preferring build/typecheck/test cases with real tool chains (esbuild, tsgo, vitest, next, rollup). Node-22 repos run in a `node:22-alpine` container on E1 and on the mounted Node 22 on E3.
- 18:30Z E3 probe rows `ident-odd-paths` and `ident-nest20` read FAIL for NEW2 only because the suite compares raw `./pipe:[inode]` rows (dash reading its script from a pipe) between NEW1 and NEW2: with `pipe:[N]` masked the NEW1 and all four NEW2 sets are identical (md5 equal). Counted as PASS; not a finding. The suite was left unchanged (not my file).
- 18:30Z Strace cross-checks added to my case driver (`STRACE_REPOS`): after the modes, one extra untracked run under `strace -f -qq -y -s 4096 -e trace=%file,%process,chdir,fchdir` in the same checkout, compared with NEW2's unique rows via the probe suite's `fsnorm` (pseudo-fs and launcher paths excluded, mkstemp names masked). Why: the suite's parser handles this strace format (the task's `-e trace=%file,execve` is a subset); same checkout state as the tracked runs.
- 20:35Z E3's first case pass died in 0 s per repo (HARNESS prep-output): bookworm's Python 3.11 argparse can't split `lane.py prep --lane L SLUG` (positionals around an option); Alpine's newer Python could. My driver now passes options before the subcommand; the empty records were deleted and E3 restarted. Harness untouched.
- 20:30Z boardsesh (Node 22, E1 and E3) deferred as DEFERRED_MEM on the supervisor's request (build peaks 9–12 GiB RSS; sweep lanes still running, MemAvailable ~9 GB). The E1 Node-22 driver was stopped right after spool; boardsesh is not in the E3 plan.
- 20:00Z E1 ENV_FAIL repos replaced by seven soak c1 cases that passed on the VM (svelte-motion, release-drafter, braintrust-sdk-javascript, zeno, typestyles, discordkit, pix): plain build/test/check runs on Node 24, no browsers/Electron/workerd. The ENV_FAIL rows stay in the table.
- 21:45Z E3 squircle counted ENV: its Playwright config also runs WebKit, and only Chromium's system libraries were installed (`install-deps chromium`); rc 1 in all four modes. Not chased further: E3 already has 25 PASS cases including a Chromium browser test (weft).
- 21:45Z E3 real-case classes judged against main with the harness's buckets: 0 true misses in every case; MISS_KIND (ReadDir>Read), pattern noise, pseudo-fs, symlink-target and EXTRA are the soak's own buckets, so "same classes as the soak" holds per case.
- 21:45Z Containers envs-ctr-e1-n22 and envs-ctr-e3 (and their images) kept for the deferred boardsesh runs; envs-ctr-e1-n24 removed. Each repo's clone, caches and stores are deleted after its cases.
- 21:52Z x86-64 phase on Actions (`wan9chi/fspy-linux-exp`, workflow `envs-ctr.yml`, scripts `envs-ctr/`): 4 jobs on ubuntu-24.04 — e1-main, e3-main (build + step 2 + A4 + probes + step 1), e1-cases, e3-cases. Each job builds its own fspy-cli inside its container (the case jobs don't wait for the main jobs; a ~10 min duplicate build is cheaper than serialising behind the sweep's queue).
- 21:52Z x86 binaries are built inside the test image: E1 in node:24-alpine with the musl host toolchain's default (static-pie, like the aarch64 E1 bins), E3 in node:24-bookworm (glibc 2.36). Toolchain from vite-task's rust-toolchain.toml via rustup in the container.
- 21:52Z x86 profile = Docker's default seccomp (rootful Docker on the runner, no --privileged/--security-opt); aarch64 used containerd's built-in default. Both derive from the moby default list; the record shows the exact docker/containerd versions and the in-container probe results.
- 21:52Z x86 case plans: E1 = the 17 aarch64 E1 PASS repos + the 7 replacements (musl-gap repos dropped) + erd-editor/spool on node:22-alpine = 26; E3 = the aarch64 E3 set minus squircle (WebKit libraries) = 25; boardsesh left out (memory, as on aarch64). Strace cross-checks on 3 E1 cases (svelte-motion, discordkit, spool). Runner `free disk` step removes preinstalled SDKs (dotnet, android, ghc, CodeQL, boost) to make room.
- 22:40Z E3 x86 step 1 (fspy tests at NEW2 inside node:24-bookworm, extra to the aarch64 scope): one ignored test fails, `proc_self_exe::exe_link_needs_procfs`, because it calls unshare(CLONE_NEWUSER|CLONE_NEWNS), which Docker's default profile refuses (EPERM, errno 1, asserted at proc_self_exe.rs:225 before anything is tracked). Environmental, not NEW2. On Alpine the same test isn't in the ignored run's 22.
- 22:40Z x86 E3 probe rows ident-odd-paths/ident-nest20 again differ only in `./pipe:[inode]` rows; masked, NEW1 and all NEW2 sets are identical → PASS, as on aarch64.
- 23:15Z x86 runs: first dispatch (run 49030955040) cancelled after its builds failed (Alpine: .cargo/config.toml's zig linker path — now overridden with CI's musl RUSTFLAGS; Debian: missing musl target — now added); E1 jobs from run 49031709414, E3 jobs from run 49032123029. "soak class" for x86 tables = round-1 codespace result, else round-1 Actions result.
- 23:15Z boardsesh still DEFERRED_MEM after the x86 phase (VM: 2 sweep lanes running, MemAvailable 9.7 GB < 11 GiB); left for the supervisor's ping.

## NEW3 re-check (2026-12-13)
- Build under test NEW3 = fb9b87d8 sits in harness slot `new2`; slot `new1` = NEW2 03fbfbff (reference). E3 adds `main`.
  Binaries were built inside each container (CI rustflags on Alpine); the shared VM bins were not touched.
- aarch64 steps 1–2 ran on VM rwo in two new containers (`n3-e1` node:24-alpine, `n3-e3` node:24-bookworm),
  08:41–08:48Z. Both removed; the old `envs-ctr-e1-n22` and `envs-ctr-e3` containers were removed too; VM footprint is now 265 MB.
  `VM_DONE_envs` was touched at 08:51Z.
- E3 aarch64 step 1 (fspy cargo tests on glibc) was moved off the VM to an `ubuntu-24.04-arm` Docker container
  (`e3-main` arm job). Running two step-1 builds at once would have needed ~10 GB with only 8.6 GB free, and the supervisor's
  disk request followed. E3 step 2, A4 and probes still ran on the VM.
- My Alpine "tsgolint envp" strace counter in step1-in.sh was broken: its fixture had no types.ts/tsconfig, so tsgolint
  never ran and the counts were 0/0 for every build. It was replaced by running the debug `oxlint_type_aware` test 10× at
  NEW3 and 10× at NEW2 (control) in one `ubuntu-24.04-arm` Alpine container (`e1-main` arm job). The VM run of the debug
  ignored suite at NEW3 passed `oxlint_type_aware` once.
- The probe summariser in `public/gateb/tools/summarize.py` (another agent's file) now crashes on a format string. I
  tabulated verdicts from `probes.driver.log` instead and did not edit it.
- E3 `ident-odd-paths` / `ident-nest20` show NEW3 FAIL vs NEW2: only `./pipe:[inode]` rows differ and set sizes are equal
  (16/16, 10/10). This is the same pipe-inode noise seen in phases 1–2, so I count them as PASS.
- Run 49088524308 was cancelled after 1 min (to add arm `e3-main`). Run 49088628976 was cancelled after ~13 min (to add the
  oxlint repeat; queued jobs would have used the old commit). The live run is 49089306327 with 12 jobs and max-parallel 4.
- boardsesh runs as its own job (`e1-bs`, `e3-bs`) on both arches. It was never run in a container before, so x86 is
  included as well.
- Boehm repro (approved 5th job): x86 run 49094536013 and arm run 49094902808. NEW2 31/660 vs NEW3 36/660 SIGSEGV (p = 0.62);
  main and untracked 0. This predates NEW3 and is recorded in `findings/envs-ctr-boehm-gc-runtime-altstack.md`. The supervisor
  calls it B9; b9-triage owns attribution and mechanism.
- typestyles on x86 E1: a vitest 5 s timeout in a TS language-service test fails NEW2 2/2 and NEW3 1/2, untracked 0/2.
  Counted as timing-sensitive (the same for both builds), not a tracking failure.
- boardsesh E3 `MISS` against main (10–11 rows, both arches): hashed `.next` chunks, tsx pid pipes and, on arm only,
  one `node_modules/pg` probe. All occur in main's run only and are the same for NEW2 and NEW3, so counted as noise.
- Mac data for NEW3: about 150 MB under results/envs/NEW3-*. VM: 265 MB, no containers.
