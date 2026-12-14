# E4 (Ubuntu 22.04, GA kernel 5.15.0-203-generic, glibc 2.35, aarch64): per-environment steps 2–4 (phase 2)

Machine: lima VM `r2-u2204` (see `E4-env.md`; steps 1 and the B6/B4/`PR_SET_MM_MAP`/D6/K1 part of step 2 are in
`E4-step1-2.md`). Agent: envs-vm, 2026-12-12 ~17:50–20:00Z. Builds: NEW2 `03fbfbff`, NEW1 `e6699521`, main `1e28c757`
(fspy-cli built in the VM). Scripts: `scripts/`. Raw output: `raw/E4-*`.

## Step 2 — Gate B §4.1/§4.2 probes, A4, A9: PASS (one cosmetic finding)

### Probe suite (`round2/probes`, modes untracked,main,new1,new2, `--repeat-failing 3`, cpus 0-3)
`~/r2/probes-env.sh --modes untracked,main,new1,new2 --out ~/r2/gateB/full --cpus 0-3 --repeat-failing 3` → rc 0.
Tables: `raw/E4-gateB/summary-table.md` (driver's), `raw/E4-gateB/summary-60.md`, every run in
`raw/E4-gateB/results.jsonl`. Worst verdict per probe (`scripts/counts.py`):

| section | probes | main | NEW1 | NEW2 |
|---|---|---|---|---|
| §4.1 altstack (#1106) | 13 run, dotnet SKIP | 13 PASS | 10 PASS, 3 FAIL | 10 PASS, 3 D4 |
| §4.2 /proc identity | 16 | 15 PASS, 1 FAIL | 2 PASS, 14 FAIL | 13 PASS, 3 FAIL (below) |
| §4.4 signals (D5) | 12 | 12 PASS | 12 PASS | 12 PASS |
| §4.6 mechanism matrix | 29 run, m-i386 SKIP | 27 PASS, 2 FAIL | 26 PASS, 2 KNOWN, 1 FAIL | 26 PASS, 2 KNOWN, 1 FAIL (below) |

Same picture as the aarch64 reference on `rwo` (`round2/results/gateB/aarch64-vm/summary.md`):
- §4.1 NEW1 fails altstack-churn, altstack-race64, nested-autodisarm (the B6 class); NEW2's three D4s are the
  documented D4 behaviour (altstack-churn, nested-autodisarm, vfork-sigaltstack).
- §4.2 NEW1's 14 FAILs are the pre-#1111/#1112/#1113 identity gaps; main fails `ident-names-shebang` as on `rwo`.
- §4.6 KNOWN = m-k1-landlock (K1) and m-noexec-tmp; main's FAILs are m-chromium-sandbox and m-musl-dyn, as on `rwo`.

NEW2 FAILs, each reproduced 4/4 and triaged:
- **ident-names-fexecve: real, cosmetic, pre-6.14 kernels only** → `round2/findings/E2E4-fexecve-comm-pre614.md`.
  Untracked comm is `3` (the fd number, the kernel rule before 6.14); NEW2 sets `fexec-target` (the 6.14+ rule), so
  `pgrep -x fexec-target` finds it under NEW2 only. On `rwo` (7.0) the same probe passes under NEW2 and fails under
  main. Exit status and `exe` are right; no access is lost. Minimal repro `scripts/fexec-repro.sh` (`raw/fexec-repro.log`).
- ident-odd-paths, ident-nest20: probe artefact. The only set difference is `./pipe:[inode]` entries whose inode
  numbers change from run to run (unresolvable pseudo paths, ignored by design); NEW1 shows the same pattern.
- m-chromium-sandbox (NEW1 and main fail it too): probe artefact. The "missing" path is a write of
  `.org.chromium.Chromium.TransportSecurity.XXXXXX`. Under an outer strace, Chromium writes it and fspy records it (3/3
  NEW2, 3/3 NEW1). Without strace, an inotify watch shows Chromium never creates it, untracked or under NEW2 (3/3
  each): the write only happens when the process is slowed down.

### A4 — Jest workerThreads + next/jest + SWC Wasm plugin, `next build` (Next 16.4.6): PASS
`scripts/a4.sh` (adapted from vm-gateA `a4/`): `next@16.4.6`, `@swc/plugin-remove-console@18.0.4`, jest 30, Node 24.24.0,
SWC `@next/swc-linux-arm64-gnu`. Log `raw/E4-a4.log`, per-run logs in the VM `~/r2/a4/logs/`.

| | untracked | main | NEW1 | NEW2 |
|---|---|---|---|---|
| Jest (Next 16.4.6), plugin applied | ok 2/2 | ok 2/2 | **SIGSEGV 2/2** (B6) | **ok 10/10** |
| `next build` (SWC plugin + 12 s page) | ok, 3 pages, 14.2 s | ok, 14.1 s | **SIGSEGV** | **ok 3/3**, 14.1–14.3 s |

("plugin applied" = the `console.log` the plugin removes never appeared.)

### A9 — earlier fixes D, A + #1104, B: PASS
`scripts/a9-r2.sh` (adapted from vm-gateA `a9/a9.sh`), the whole script 3×, identical apart from pids and timings.
C repros rebuilt from source (`-D_GNU_SOURCE`, `scripts/compat.h`; owntrap needs `-DSYS_SECCOMP=1` on glibc < 2.36).
Browsers: Playwright 1.63.0 builds `chromium-1243`, `chromium_headless_shell-1243`, `firefox-1543`. Logs `raw/E4-a9-run{1,2,3}.log`.

| Row | untracked | NEW1 | NEW2 | main | vs `rwo` |
|---|---|---|---|---|---|
| owntrap (own `RET_TRAP` + SIGSYS handler) | handler ran, getppid 4242, openat trapped | same | same | same | same |
| Playwright Firefox (sandbox, TSYNC fallback) | CONTENT `js-ran` | same | same | same | same |
| headless Chromium sandbox on (`chrome`) | CONTENT; renderer own userns, 1 filter | CONTENT; renderers as `zygote` | CONTENT; renderer own userns, 2 filters, 3/3 | fails 3/3 (exit 1, crashpad errors, no content) | same |
| headless Chromium (`chrome-headless-shell`) | CONTENT | CONTENT | CONTENT 3/3 | fails 3/3 (exit 1) | same |
| TSYNC (#1104) | NULL probe EFAULT; TSYNC 0; plain 0 | EINVAL; EINVAL; 0 | EINVAL; EINVAL; 0 | as untracked | same |
| `/proc/self/exe` forms (selfexe, 14 lines) | reference | equal except `readlinkat(O_PATH\|O_NOFOLLOW fd, "")` = launcher | same as NEW1 | equal | same (known accepted form) |
| ELOOP for NOFOLLOW exec | symlink ELOOP; file runs (exit 7) | same | same | same | same |
| exec stack tunable (E, informational) | ok | ok | ok | ok | differs: on `rwo` (glibc 2.43) NEW1/NEW2 hit `cannot enable executable stack`; glibc 2.35 doesn't have the `glibc.rtld.execstack` tunable, so nothing to compare |
| comm (M) | `sleep`, pgrep found | `fspy_preload_d4`, missed | `sleep`, found | `sleep`, found | same |
| vfork leak, 500 posix_spawns (B) | maps 16 flat | 33→35, flat to 500 | 33→35, flat to 500 | 25→27, flat | same |

Not run: dotnet, PyInstaller and AppImage (aarch64 binaries that exist only in `rwo`'s `~/edge-research`; `selfexe`
covers the same `/proc/self/exe` forms).

## Step 3 — §4.6 mechanism matrix: PASS
Part of the probe suite above (29 probes run, m-i386 SKIP: no i386 multiarch on the aarch64 VM). NEW2: 26 PASS,
2 KNOWN (m-k1-landlock: K1 reproduces on Landlock ABI 1; m-noexec-tmp), 1 FAIL (m-chromium-sandbox, a probe
artefact, see above). Every fallback row is exercised natively on 5.15 (openat2, faccessat2, clone3, statx all present:
`E4-probe.txt`; `m-syscall-avail` untracked row: `clone3 present`).

## Step 4 — real cases (27 + boardsesh c1-typecheck): PASS
harness2 from the public repo (synced 4aabd6f + `overrides/`), `EXP=~/r2`, `machine.json` env E4, one lane
`python3 -I lane.py run --lane L1 --cpus 0-3` (prep + every case in modes untracked, main, NEW1, NEW2), queue built from
`ROUND-2.md` §6 with each soak `repo.json` commit and the soak `result.json` classes as reference
(`scripts/mkqueue.py`). Full per-case table: `raw/E4-step4-table.md` (`scripts/step4.py`); results in the VM `~/r2/results/`.

Final outcome per planned case (28):

| result | n | cases |
|---|---|---|
| same classes as the soak reference, NEW1 = PASS | 24 | tiptap, kumo, erd-editor, spool, crust, t3code c4-typecheck + c2-knip-check, kaneo, BlockNote, mobx-keystone, vitest-canvas-mock, squircle, weft, dify, overseer, lancer, evcc, sensor_admin, sandbox-sdk, aspicio, ultra-ui, yielded agent, allure-js, cherry-markdown |
| reference classes + MISS that is noise or not NEW2's | 3 | vinext (5 content-hashed chunk names), video.js (11 resolver probes only main made; NEW1 lacks them too), boardsesh (2 `$TMP/tsx-501/<pid>.pipe`) |
| ENV_FAIL (untracked fails), replaced | 1 | zod-compiler c1-ci → phthalo-dev/typestyles c1-ci: PASS, MISS_KIND, EXTRA = reference |

**No BREAK, CRASH_SIG, FLAKY, MAPS or SLOW anywhere; NEW1 = NEW2 (NEW1 classes PASS on every case).** Wall times
match across modes (table column "wall u/m/n1/n2"; the first untracked run of a repo is the cold one).

Environment problems met on the way (each fixed or rerun, details in `decisions-envs-vm.md`):
- memory: t3code c2-knip-check (oxc-parser raw-transfer ArrayBuffer) and kaneo c4-typecheck (tsc OOM, rc 137) failed
  untracked on 6 GiB without swap → 6 GiB swap added, both PASS on rerun; boardsesh's tsc needed more than 6+6 GiB →
  VM raised to 12 GiB (as `rwo`), PASS.
- `~variant` work dirs: squircle's Playwright (`spawn /bin/sh ENOENT`) failed untracked in `klink-ing__squircle~e4`
  and passed in a dir without `~` (stack traces in other repos show such paths as `%7Ee4` file URLs); later entries
  ran without a variant.
- sandbox-sdk c4 checks bundles that the soak's earlier c3-check-ts left in the work dir: run as c3 then c4, PASS.
- zod-compiler: one Vitest test ("disk-cache: misses when a dep's content changed") fails untracked on 5.15 and on
  4.18 (twice on E4), passes on 7.0 and 6.8: most likely coarse file timestamps before 6.13's multigrain timestamps.
