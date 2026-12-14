# E2: released `vp run` (main's backend) can't run static binaries in cached tasks on RHEL 8 / kernels before 5.0

Found by: envs-vm, 2026-12-12 ~19:45Z on E2 (Rocky 8.10, 4.18, aarch64). Status: seen in 2 real repos, untracked
mode (that is, the repo's own pinned vite-plus, with no fspy-cli around it), and confirmed with strace. Classification:
**not a NEW2 problem. It is the main-backend limitation that NEW2 removes**, and it affects released `vp run` today.

## What happens
In cached tasks, the shipped LD_PRELOAD backend hands static executables to a seccomp user-notification filter
(`SECCOMP_FILTER_FLAG_NEW_LISTENER`, Linux 5.0+). On 4.18 the kernel rejects that flag, so the exec fails with
EINVAL:

```
328595 prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0) = 0
328595 seccomp(SECCOMP_SET_MODE_FILTER, SECCOMP_FILTER_FLAG_NEW_LISTENER, {len=50, ...}) = -1 EINVAL (Invalid argument)
…/@tsc-rs/typescript/bin/tsc: line 2: …/@tsc-rs/linux-arm64/lib/tsc: Invalid argument
```
(`raw/E2-goat-untracked.strace`, made by `lane.py trace` with execve, seccomp and prctl only.) The preloaded `sh`
running the `tsc` shim is the process that tries to install the filter, just before it execs the static tsc-rs binary.

| repo (pinned vp) | task | untracked result on E2 |
|---|---|---|
| goat-si/goat (vite-plus 1.4.0) | c5-typecheck: 4× `tsc --noEmit` = @tsc-rs/linux-arm64 (static) | 0/4 tasks ok, "Invalid argument" |
| allure-framework/allure-js (vite-plus 1.7.0) | c1-build: allure-cypress `compile:esm-browser` runs esbuild (static Go) | `spawnSync …/@esbuild/linux-arm64/bin/esbuild EINVAL` (same signature; not straced) |

The same binaries run fine when started directly or under fspy-cli NEW2. The Gate B probes show the same thing in
isolation: main fails go-preempt, esbuild-bundle, tsgo-typecheck, ident-names-static, m-static and m-go-esbuild on
E2 with `os error 22`, and NEW2 passes them all. Every real case on E2 that runs esbuild or tsgo is MAIN_FAIL in step 4.

## Impact
On RHEL/Rocky/Alma 8 (the oldest systems Node 22/24 support), released `vp run` fails as soon as a cached task
execs a static binary (esbuild, tsgo/tsc-rs, Go tools, Bun-compiled CLIs). Shipping the new backend fixes this. The
round's E2 untracked baselines for these two repos are therefore unusable (they aren't fspy-free), and they were
replaced (`decisions-envs-vm.md`).
