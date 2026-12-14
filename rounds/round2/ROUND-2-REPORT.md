# fspy Linux backend, round 2: ship readiness (report)

Updated 2026-12-13 ~23:45Z for the **NEW4 re-check**, with all NEW4 data in (R6 final 23:36Z), by the report subagent (report-new4), from the round's records.
The rules are `../ROUND-2.md` as amended for NEW4 (its "NEW4 amendments" block and §10's preamble). The NEW3 and NEW2
reports are kept below under "History". All paths in this file are relative to `round2/`. Times are UTC, 2026-12-13.
Judgement calls for this update are in `decisions-new4-report.md`.

Builds:
- **NEW4** `5a449ad8` (head of stack #1121, #1118 `16b-launcher-etxtbsy`): **the build under test.** It is #1118
  `0f5b5292` without #1106's code. #1117 is gone too. `sigaltstack` is no longer trapped. Each SIGSYS frame goes on the
  program's own alternate stack if it registered one, otherwise on the current stack. No thread gets a runtime stack.
  In harness files the slot `new1` is NEW3 and `new2` is NEW4.
- **NEW3** `fb9b87d8`: the reference. **NEW2** `03fbfbff`, **NEW1** `e6699521`, **main/BASE** `1e28c757` (LD_PRELOAD).
- Previews: NEW4 `vite-plus@0.0.0-commit.c2045d237c147f6c7165fb377edbe42f866923f0` (vite-plus PR 3113 head `c2045d23`,
  `results/preview/NEW4.md`); NEW3 `0.0.0-commit.92f0572a…`; NEW2 `0.0.0-commit.30d9196d…`.

## Verdict on NEW4

**READY TO SHIP** under the ship rule as amended for NEW4 (`../ROUND-2.md`, "NEW4 amendments" and §10). All twelve
§10 criteria pass; criterion 6 is informational under the user's blocker rule. The verdict is conditional on these
user decisions, and it ships with two known incompatibilities:
- **B6 crashes real projects and real tools.**
  - The A4 real-tool rows crash every time on both arches: Jest + `next/jest` + an SWC plugin, Next 16 and Next 15,
    20/20 each; `next build` + plugin 3/3.
  - boardsesh's `next build` on glibc crashed both first builds of a job (2/2) and none of 8 later builds (A3 runs 2–3,
    R6, E3): 2 of 10 runs. A cold cache is the agents' hypothesis for why only first builds crash; it wasn't tested.
  - On Alpine x86 boardsesh failed 6/6, whatever the order.
  - It ships as a documented limit because the user ruled B6 a program bug, whatever the runtime: Wasmtime < 48
    (Next 16) and Wasmer 6.1 (Next 15), in Next.js through 16.5.1.
- **B8 on aarch64 musl crashes every child** that a tracked program starts with `popen` or `posix_spawn(…, NULL
  attr)`. It ships because aarch64 musl is best effort.

Two coverage gaps on supported targets also condition the verdict. Neither fails a criterion under the blocker rule,
since neither has a real-project trigger:
- **No real cases on old kernels at NEW4.** E2/E4 (4.18, 5.15) ran on aarch64 only, with probes, Boehm and A4 Jest.
  Under the plan's carry-over rule, NEW3's threaded real cases don't count for NEW4. No x86 old kernel has run a real
  case at any build (§8 item 1).
- **x86-64 musl with AMX was never measured.** A process granted AMX state has a ~12 KiB signal frame, which would
  overflow musl's spawn child on x86-64 too. B8 still counts on that supported target. NEW3's loan covered this case;
  NEW4 doesn't (§7 item 5).

The README and changelog lines that document both are drafted (§7 item 4) but not applied. The R6 differential
(`results/new4/diff/DIFF.md`, final 23:36Z):
- 213 selected cases in 125 repos, 411 compared;
- no NEW4-only BREAK or CRASH_SIG, 0 FIX_REGRESSION, 0 `KNOWN_B6` in 77 Next.js/SWC cases;
- no unexplained access-set loss: nuxt-layerscope's 29 rows are nondeterministic in isolated reruns, where main
  recorded them in only 2 of 4 runs;
- every MISS joint and explained;
- no maps growth (NEW4/NEW3 median 0.994).

What NEW4 changes against NEW3:
- **B9 and B10 are removed with #1106 and #1117.** Boehm `orig`, `sp` and `noalt`: NEW4 0/300 in every environment,
  with handlers placed exactly as untracked; the NEW3 controls in the same jobs 4–21/300.
- **D4's rows behave as untracked.** `vfork-sigaltstack` and `nested-autodisarm` pass, and maps drop to near main's.
- **B6 is back, as a documented limit** (`KNOWN_B6`). Measured reach:
  - A4 real-tool rows 100% (Jest 20/20 for Next 16 and Next 15, `next build` 3/3, both arches);
  - boardsesh's `next build`: 2 of 26 repo-machine pairs in R2. On glibc it crashed 2/2 first builds and 0/8 later
    builds;
  - E1 x86 (Alpine): 6/6 failed;
  - not observed on glibc 2.28: one real trigger (Jest + Next 15.5.29, 5 runs) on one aarch64 Rocky 8 VM.
- **B8 on aarch64 musl is back, as a documented limit** (`KNOWN_B8`): 300/300 against NEW3's 0/300, now from the main
  thread too. It breaks 9 debug fspy tests plus `oxlint_type_aware`, and no release test, real case or P4 repo.
- **B7 stays fixed and B4 is unchanged.**

The other probe-only items (`execstack`, F3, the two §4.5 items) are documented limits under the blocker rule
(`../ROUND-2.md` §10). Every other check gives the same result as NEW3. Overhead is the same as NEW3's (NEW4/NEW3
0.994 on aarch64, 1.007 on x86-64).

## 1. §10 release criteria on NEW4

| # | Criterion (amended) | Verdict | Numbers (NEW4; NEW3 where it differs) | Source |
|---|---|---|---|---|
| 1 | Gate A on both architectures (B6's reach measured) | **PASS** | **A13:** 26 checks at `5a449ad8`, 25 success plus Cursor Bugbot neutral, Test (linux-gnu) and **Test (musl)** included. This closes NEW3's INDETERMINATE. **A2:** Actions arm64 (N2) fspy 257/0 (NEW3 264 minus 7 removed `altstack.rs` tests), release ELF 12/0, vt_bin e2e with ignored tests 317/0 (NEW3 318 minus the removed Jest SWC fixture). x86-64 glibc and musl are covered by CI. **A1/A3/A4/A5** measure reach (§2). **A6:** VM table: every traced-observer row as untracked; the untracked observer sees the launcher (D1). `ident-*` 16/16 on x86 (Xeon 6975P-C), Actions arm64 and the VM. **A7:** carried over from NEW3 (3/3), because #1111–#1113 are unchanged (NEW4-PLAN §2). **A8, A11, A12** byte-identical to NEW3. **A9:** every row = NEW3; 500-spawn maps 32 → 34 (VM), flat. **A10:** miss → hit on x64 gnu, arm64 gnu and x64 musl (integ), and 60 valid P4 repos on arm64 musl | `results/new4/gate/gateA.md`, `results/new4/gate/a13-checks.tsv`, `results/new4/integ.md`, `results/new4/repros/b6-reach.md`, `results/p4/summary.md` "NEW4 re-check" |
| 2 | No BREAK/CRASH_SIG caused by the build (except K1, 32-bit, noexec, setuid/NNP, `KNOWN_B6`, aarch64-musl `KNOWN_B8`) | **PASS** | R6: 411 compared cases; 8 NEW4 BREAK/CRASH_SIG cases, each with the same class under NEW3 in the same run: S1 ×5, K1 ×2, D3 ×1. No NEW4-only BREAK/CRASH_SIG, and no SIGSEGV in any NEW4 run. Outside R6, no failure falls outside the exceptions. E1/E3 real cases have 0 BREAK; the only NEW4 crash among them is boardsesh on E1 x86 (`KNOWN_B6`). All 108 of R2's NEW4 crash records name a non-initial thread; the 16 cores analysed with gdb have the full B6 signature. B7 0/300 on both arches. x86-64 musl B8 0/300 in all four cells. B9/B10 0/300. P4's 952 logs have no segfault, SIGSYS, `Text file busy` or tracking-incomplete. In the integration checks, timing runs and Gate A, NEW4 output equals NEW3's or every run exited 0. `execstack` exits 127 as under NEW3, a documented limit now (blocker rule; 0 real triggers). The musl launcher panic on a missing glibc interpreter (workerd) predates NEW4, and the task fails the same way untracked (§6). Not compared: Moltenship c2-a11y (x86, round 2's B3), because untracked failed in the sweep run and the triage lane lacked the browser | `results/new4/diff/DIFF.md` §2, `results/envs/E1-*.md`, `results/envs/E3-*.md`, `results/new4/repros/*.md`, `results/p4/summary.md` |
| 3 | No round-1 PASS that fails under the build and passes under the reference | **PASS** | 0 cases pass under NEW3 and fail under NEW4 in the same run. The 3 same-run class differences are all on the NEW3 side: kaneo c1 MAPS, Prelude c3 FLAKY, halo c3 MAPS+SLOW (nested-cache slot effect). Two cases weren't compared because untracked failed in the sweep run. marimohub c2-test (arm) then passed in every mode in 3 isolated reps, with no NEW4 difference. Moltenship c2-a11y (x86, B3) wasn't compared, as in round 2 | `results/new4/diff/DIFF.md` §1, §2 |
| 4 | Access sets identical on the sample, apart from #1113 paths | **PASS** | All 398 cases where untracked, NEW3 and NEW4 exit 0, a superset of the plan's sample. One-pass normalisation: 49 exact, 351 after round-1 same-build noise; 47 residual cases, 2,620 rows, uncapped, all per-run names, STATE, nondeterministic probes or halo's nested-cache run state. 56 rows in 11 cases were recorded by NEW3 and main but not NEW4. Eight cases have a case-specific explanation. Three are explained only by their `tmp` category tag, not by a rerun: Threadlines c6 arm (7 rows, `$TMP` rows in both directions), marimohub c2 x86 (2) and samebase c6 x86 (2). The two largest groups are nondeterministic in isolated reruns, not losses: nuxt-layerscope c6 (arm) NEW4 24/24/24/23 of 24 over 4 reps, main 1/24/24/1; BlockNote c5 Next segment writes, NEW4 complete 6/6, NEW3 and main each skipped one. A write-kind screen finds nothing else NEW4 drops. E1/E3: unique counts within 0.15%, and 0 paths NEW3 saw are missing from NEW4 under strace | `results/new4/diff/DIFF.md` §3, `results/envs/E1-*.md` |
| 5 | Every MISS explained | **PASS** | R6: 14 cases with MISS, all joint (main recorded, neither NEW3 nor NEW4), so none comes from NEW4. 11 carry over from the NEW3 differential or round 2's groups. The 3 new ones are turbopack dev-cache STATE (discordkit c3) and nondeterministic resolver probes (trpc-nuxt c1, boardsesh c1 arm). E3: main-only random names. P4: 0 unexplained false misses | `results/new4/diff/DIFF.md` §4 |
| 6 | Informational: §4 probes run, failures triaged, a probe failure counts only through a real project | **PASS** (informational) | Every probe failure was triaged and checked for a real trigger. **altstack-churn and altstack-race64** SIGSEGV on glibc ≥ 2.34 and musl. The variants where every thread disables its stack first pass 3/3, and the real trigger is B6 itself (`KNOWN_B6`, excluded). **smallalt:** +3.2–3.6 KiB (x86) and +4.7–4.9 KiB (arm64) per trapped call from a handler on a program altstack. No real trigger: Rust std's overflow handler fits at its real sizes, every runtime in R3 behaves as untracked, and NEW1 has the same cost across round 2's 2,779 sweep cases. **F3, `execstack`, §4.5 nested tracker and long root:** documented limits, unchanged. Otherwise §4.1 = untracked; the D4 rows pass. §4.2 16/16 on 7.0, = NEW3 on 4.18 and 5.15; §4.4 12/12 on 3 machines; E1/E3 §4.6 only KNOWN rows and pipe-inode artefacts. R6 has no NEW4 SIGSEGV in any case, so no real project shows the smallalt cost | `results/new4/gate/gateB.md`, `results/new4/oldk.md`, `results/envs/E1-*.md`, `results/envs/E3-*.md` |
| 7 | No corpus repo depends on D1's residual | **PASS** | Carried over (NEW4-PLAN §2): scan 332/335 repos, `depends_on_d1_residual` empty; NEW2 sweep 78 flagged repos, no failure tied to a lookup. #1111–#1113 are the same code in NEW4 | `results/scans/proc-scan.md`, `results/sweep/SWEEP.md` §5 |
| 8 | E1–E5: no BREAK/CRASH_SIG (except `KNOWN_B6`, aarch64-musl `KNOWN_B8`); `PR_SET_MM_MAP` works or degrades cleanly | **PASS** | **E1 x86:** 26/26 corpus cases, classes = NEW3; boardsesh `next build` failed 6/6, 4 × rc 139 and 2 × rc 1 (NEW3 and untracked 0/6). The 2 cores, from the third job, show a next-swc `tokio-rt-worker` dying in musl `__pthread_exit → __block_app_sigs`, with no siginfo: `KNOWN_B6`. Step 1: 198/0/22; B8 absent (`oxlint_type_aware` 10/10). **E1 arm64:** 27/27; step 1 debug 189/9/22, the 9 being `KNOWN_B8`; release 47/0. **E3:** 11/11 on each arch; `boehm-gc-altstack` passes (B9 gone). **E2/E4** (aarch64 lima, 4.18/glibc 2.28 and 5.15/glibc 2.35): identity = NEW3 field for field. §4.1 = untracked on 4.18. On 5.15, churn/race64 crash (`KNOWN_B6`); A4 Jest + Next 15 crashes 5/5 on 5.15 (`KNOWN_B6`) and passes 5/5 on 4.18. Boehm 0/600. **E5** (N2/V3 runners): Gate B, A2 and the repros as on x86 apart from aarch64-musl B8. **`PR_SET_MM_MAP`:** 0 in E1 (size 0x68); = NEW3 in E3, E2 and E4, where NEW3 had 0. Gaps: E2/E4 at NEW4 ran no fspy suites, no §4.6 matrix and no real cases, and no x86 old kernel ran (§8) | `results/envs/E1-*.md`, `results/envs/E3-*.md`, `results/new4/oldk.md`, `results/new4/gate/gateB.md` |
| 9 | Overhead: geomean ≤ 1.10, no case > 1.25, each arch | **PASS** | The 15 costliest cases, rerun on each arch. **aarch64** (VM `rwo`): NEW4/main 1.054 lanes, max 1.217 (BlockNote c2-lint; solo 1.206); full-set estimate ≈ 1.011; NEW4/NEW3 0.994. **x86-64** (codespace, EPYC 7763): NEW4/main 1.065, max 1.194 (BlockNote c2-lint); full-set estimate ≈ 1.033; NEW4/NEW3 1.007. No case is above 1.25 even in the lanes, so the verdict doesn't depend on a solo rerun (NEW3's did). Every run exited 0 and none crashed (dify c6 is a Next.js build) | `results/timing/aarch64/new4.md`, `results/timing/x86-64/new4.md` |
| 10 | No MAPS growth, incl. churn and fork probes | **PASS** | Probe side: bound = untracked × 1.5 + 200. churn-alldisable peak 33–39 (bounds 228–240; NEW3 39–49); race-alldisable 36–45 (NEW3 196–220); fork500 74–118 (bounds ≥ 299); blocksig 64/512 within bounds; 500 spawns flat on the VM, x86, E1 and E3. The original altstack-churn crashes (`KNOWN_B6`), so its maps come from the all-disable variant. **Sweep side (R6):** peak maps NEW4/NEW3 median 0.994, p90 1.078 (≥ 1,000 maps: 1.000 / 1.087); thread-heavy cases median −4 maps against NEW3, NEW4 − untracked +1 (NEW3 +6). Over the bound: NEW4 in 3 cases (TituxMetal sampling, boilerplate_solidjs and relayit M4), all over it under NEW3 in the same run too. Cases with NEW4 > 1.15× NEW3 pass the generator's sampling test, NEW4 peak maps ≤ max(untracked, main) × 1.15 + 50 (maps only), or are known bimodal sampling. NEW4 is above the untracked/main range in some of them (cascivo c4 4,581 against 4,442; void-docs 8,107 against 7,026; mangowm 2,492 against 2,265), and tree RSS isn't tested (samebase c4 3,925 MB against 3,206). All are under the MAPS bound, so this passes | `results/new4/gate/gateB.md` "Maps", `results/new4/diff/DIFF.md` §5 |
| 11 | P4 on every Linux target (arm64-musl best effort) | **PASS** | 60/60 valid repos on arm64-gnu, x64-gnu, x64-musl and arm64-musl; 0 false hits, 0 unexplained misses, 0 tracking incomplete, 0 `KNOWN_B6`/`KNOWN_B8`. Each arch has 60 ≥ 40. 39 of 240 (target, repo) pairs differ from NEW3, each explained (35 are the run-3 probe picking another file) | `results/p4/summary.md` "NEW4 re-check" |
| 12 | ≥ 30 passing repos per arch in the sweep | **PASS** | NEW2 sweep: aarch64 163, x86-64 289, carried over (NEW4-PLAN §2). R6 ran 125 repos (x86 75, arm 50), all to completion | `results/sweep/SWEEP.md` §6, `decisions-new4-diff.md` 21:57Z |

## 2. Blockers and documented limits

### Removed with #1106 and #1117: B9, B10

| # | What | NEW4 evidence |
|---|---|---|
| B9 | (#1106) Program `SA_ONSTACK` handlers ran on fspy's runtime stack; Boehm GC with `GC_register_altstack` crashed | `orig` 0/300 on the VM, bare x86, bare arm, bookworm containers x86 and arm (NEW3 7, 6, 11, 15, 21/300 in the same jobs); `sp` handlers on the registered stack 9,600/9,600, as untracked (NEW3 ≈ 9,300 elsewhere); R4 containers 0/300 (NEW3 12 and 17/300); old kernels 0/600 |
| B10 | (#1117) The lent stack stayed registered after `raise()`/`pthread_create` | `noalt` 0/300 everywhere, handlers on the thread stack 10,800/10,800 (NEW3 x86 ≈ 9,100 elsewhere, 1–4/300 SIGSEGV); `noaltq` 100/100 |

Sources: `results/new4/gate/gateB.md` "Boehm GC", `results/new4/repros/crash-matrix.md` "B9 / B10",
`results/new4/oldk.md`.

### Still fixed

| # | What | Fixed by | NEW4 evidence |
|---|---|---|---|
| B4 | Other processes see fspy's launcher as a traced program's `exe` and `comm` | #1111–#1113, D1 residual accepted | A6 VM table as untracked; `ident-*` 16/16 on 3 machines; E1/E3 B4 rows = NEW3; E2/E4 identity = NEW3; `PR_SET_MM_MAP` = 0 (E1) |
| B7 | ETXTBSY on the first traced spawn while other threads spawn | #1118 | `etxtbsy spawn 4`: 0/300 on Xeon 8370C and on N2 (NEW2 control 30/300 and 33/300); vp level 0/4,500; cold-start race 0/7,200 |

### Documented limit: B6 (`KNOWN_B6`), measured reach

A program unmaps its own alternate stack while it is still registered. Any runtime that does this triggers it. In this
round: Wasmtime < 48 (Next 16's SWC plugin runner) and Wasmer 6.1 (Next 15's), which Next.js ships through 16.5.1 in
SWC Wasm plugins (`experimental.swcPlugins`, `next/jest` worker threads). Under NEW4 the SIGSYS frame
of the next trapped call goes on the unmapped stack, and the thread dies.
- **Signature:** SIGSEGV, `si_code` 128 (SI_KERNEL), `si_addr` 0, in a non-initial thread on its exit path.
  - R2 has 108 NEW4 crash records: 20 C repro, 80 Jest, 6 `next build`, 2 boardsesh.
  - Only 16 cores (C repro and A4) were analysed with gdb, and all 16 show the full signature.
  - The other 92 records give only the comm, the tid and "not the initial thread". That includes both A3 boardsesh
    crashes, which have core-meta only (`tokio-rt-worker`, SIGSEGV, not the main thread): no `si_code`, `si_addr` or
    exit-path frame.
  - E1 x86's boardsesh cores have the exit-path frame but no siginfo (below).

  So both real-project B6 classifications rest on partial signatures.
- **Observed on glibc ≥ 2.34 and musl; not observed on glibc 2.28.** The trapped call is the block-all
  `rt_sigprocmask` at thread exit (glibc ≥ 2.34; musl `__block_app_sigs`), and glibc 2.28's exit path makes no such
  call. The glibc 2.28 side is one observation: one real trigger, on one aarch64 Rocky 8 VM. `next build`, Next 16 and
  x86 weren't run on glibc 2.28.
  - Jest + Next 15.5.29 + SWC plugin under NEW4: Rocky 8 (glibc 2.28) 5/5 ok; Ubuntu 22.04 (glibc 2.35) 5/5 SIGSEGV;
  - churn/race64 pass on 2.28 and crash on 2.35.

  Source: `results/new4/oldk.md`.
- **Repros** (measured, not gated; untracked, main and NEW3 pass every one):
  - A1 C repro SIGSEGV 10/10 per arch;
  - A4 Jest Next 16.4.6 and 15.5.29 20/20 each per arch;
  - `next build` + plugin 3/3 per arch;
  - E1/E3 A4 5/5 in all four containers.
- **Real projects:**
  - **R2:** 2 of 26 runnable repo-machine pairs: boardsesh c1-typecheck (its `next build`) on x86 (EPYC 9V74) and on
    arm (N2). Each crashed only on the job's first build, 1/3 per arch. R6's run and E3's run per arch passed, so on
    glibc it was 2/2 first builds and 0/8 later builds. "Cold" is a hypothesis. A5: 32/32
    cases rc 0 in every mode.
  - **E1 x86** (Alpine): boardsesh failed 6/6 under NEW4 over 3 jobs: 4 × rc 139, 2 × rc 1. NEW3 and untracked 0/6.
    Only the third job's 2 runs left cores. They show a next-swc `tokio-rt-worker` in musl `__pthread_exit →
    __block_app_sigs`, with no siginfo. That run's rc-1 run ended "62/64 successful", and its second failed task isn't
    identified.
  - E1 arm64, E3 x86 and E3 arm64: boardsesh passed its NEW4 run. The case runs `next build` with `swcPlugins` (E1
    x86's log shows it). `results/envs/E3-x86_64.md` says this case "does not run SWC wasm plugins", but that's wrong:
    it ran the plugins and simply didn't crash there.
  - Timing (dify c6 `next build`) and P4: no crash.
  - Round 1 (NEW1): 1 of 30 pairs (boardsesh, codespace, 4/4).
- Sources: `results/new4/repros/b6-reach.md`, `results/envs/E1-x86_64.md`, `results/new4/oldk.md`.

### Documented limit: B8 on aarch64 musl (`KNOWN_B8`), measured reach

musl runs a `posix_spawn`/`popen` child on a 5,120-byte stack. On aarch64 a trapped call needs 4,768 bytes below
`sp`, so the child overflows before exec. Under NEW4 no thread has a runtime stack, so this now happens from the main
thread too.
- **Repro** (Alpine 3.25, musl 1.2.6, release fspy-cli with CI's musl flags, N=300 spawns per cell):
  - aarch64 (N2): NEW4 300/300 in each of popen/`posix_spawn(&fa, NULL)` × main thread/thread, against NEW3, main and
    untracked 0/300;
  - x86-64 musl (EPYC 9V74): 0/300 in every cell (frame 3,136 bytes, margin about 1.5 KiB).

  Source: `results/new4/repros/crash-matrix.md`.
- **What it breaks on aarch64 musl:** 9 debug-build fspy tests (Rust `Command` → `/bin/sh` and similar) and debug
  `oxlint_type_aware` (0/10, NEW3 10/10).
- **What it doesn't break:**
  - release `cargo test -p fspy` 47/0;
  - E1 arm64 real cases 27/27;
  - P4 arm64-musl 60/60 valid with 0 `KNOWN_B8`;
  - no probe.

  The release repro itself crashes 300/300, so an aarch64-musl program that calls `popen` or `posix_spawn` with a NULL
  attr crashes its child. With a non-NULL attr (Rust `Command`), round 2 measured the overrun 224 bytes short of `envp`
  in release.
- Sources: `results/envs/E1-aarch64.md`, `results/musl-stack/summary.md`.

### Other documented limits (blocker rule; no real trigger)

- **`execstack`:** with `GLIBC_TUNABLES=glibc.rtld.execstack=2`, a traced `/usr/bin/true` exits 127 on glibc 2.43, and
  ELFs with an executable stack get fspy's `executable stacks are unsupported` panic (exit 101). Unchanged from NEW3;
  0 real triggers in round 1's scan of about 300 ELFs (`results/new4/gate/gateA.md` "execstack").
- **F3:** fexecve `comm` before 6.14 is the file name, not the fd number. `ident-names-fexecve` fails 4/4 on 4.18 and
  5.15, identical to NEW3 (`findings/E2E4-fexecve-comm-pre614.md`, `results/new4/oldk.md`).
- **§4.5 nested tracker:** fspy-cli inside a traced task is refused by design (`already tracked by an outer fspy
  session`, rc 1). vp-in-vp in 3 combinations and `--dry-run` pass on 3 targets (`results/new4/integ.md`).
- **§4.5 long repo root:** a ~1,000-byte root can't open the cache DB. This is a vp limit shared with main and
  released vp; it wasn't rerun at NEW4, since the code is unchanged (`results/new3/integ.md`).

Unchanged and accepted: B2 (32-bit exec, D3) and K1 (Landlock, D2).

## 3. Gate A and Gate B on NEW4

**Gate A** (NEW4 and NEW3 in the same job or VM session):

| Item | aarch64 | x86-64 | Verdict |
|---|---|---|---|
| A1 | `KNOWN_B6`: SIGSEGV 10/10 on N2 (NEW3, main, untracked ok); E1/E3 arm 3/3 | SIGSEGV 10/10 (x86 runner); E1/E3 x86 3/3 | reach measured |
| A2 | Actions N2: fspy 257/0, ELF 12/0, vt_bin e2e 317/0 | stack CI Test (linux-gnu) and Test (musl) green | PASS |
| A3 | N2: rc 139 1/3 (first build), runs 2–3 rc 0; NEW3 3/3 | EPYC 9V74: rc 139 1/3 (first build); NEW3 3/3 | reach measured |
| A4 | N2: Jest 16 and 15 SIGSEGV 20/20 each, `next build` 3/3 | same | reach measured |
| A5 | R6 arm: A5 cases rc 0 in every mode | R6 x86: same; 32/32 over both | reach measured |
| A6 | VM table: traced-observer rows as untracked, D1 residual; `ident-*` 16/16 (VM, Actions arm) | `ident-*` 16/16 (Xeon 6975P-C), which has no `pidof`/`killall`-by-path rows | PASS |
| A7 | – | carried over from NEW3 (3/3) | PASS (carried) |
| A8 | VM: `execv: Permission denied`, child exit 1, no hang | same; vp level fails, not cached (3 targets) | PASS, = NEW3 |
| A9 | VM, 3 runs: every row = NEW3; Chromium and Firefox sandboxes on; TSYNC EINVAL (#1104); 500 spawns 32 → 34 | every row = NEW3; spawns 36 → 38 and 40 → 42, flat | PASS |
| A10 | arm64 gnu: miss → hit; arm64 musl: P4 60 valid | x64 gnu and x64 musl: miss → hit | PASS |
| A11 | n/a (no i386 on arm64) | ENOEXEC / 126 (main SIGSYS / 159) | PASS, = NEW3 |
| A12 | VM fspy-cli: rc 1, `Permission denied (os error 13)`; vp fails, not cached | same; an exec-allowed TMPDIR then misses and hits | PASS, = NEW3 |
| A13 | `5a449ad8`: 25 success + Bugbot neutral, Test (musl) included | – | PASS |

**Gate B** (worst verdict per probe, NEW4; NEW3 in the same runs):

| Machine | §4.1 | §4.2 | §4.4 | Other |
|---|---|---|---|---|
| VM `rwo` (aarch64, 7.0, glibc 2.43) | PASS apart from churn/race64 `KNOWN_B6`; .NET SKIP | 16 PASS | 12 PASS | Boehm 0/300 ×3 variants; Go, cgo, HotSpot 100/100 |
| Actions arm64 (V3; smoke N2) | 41 PASS + 2 `KNOWN_B6` of 43 | 16 PASS | 12 PASS | same |
| Actions x86 (Xeon 6975P-C; smoke EPYC 9V74) | 41 PASS + 2 `KNOWN_B6` of 43 | 16 PASS | 12 PASS | same |
| E1 musl | x86 71 rows: 65 PASS, 4 KNOWN, 2 `KNOWN_B6`; arm64 67 rows: 63 PASS, 2 KNOWN, 2 `KNOWN_B6` | | | no probe hit B8 |
| E2 4.18 (aarch64) | all = untracked, the D4 rows included | 15 PASS, F3 | – | Boehm 0/300 |
| E3 bookworm | `KNOWN_B6` churn/race64; `boehm-gc-altstack` PASS | pipe-inode artefacts only | | |
| E4 5.15 (aarch64) | churn/race64 `KNOWN_B6`; rest = untracked | F3 + pipe-inode artefact | – | Boehm 0/300 |

- The D4 rows `vfork-sigaltstack` and `nested-autodisarm` now pass, as untracked. The gate agent skipped
  `vfork-sigaltstack` (D4 only) on the VM and Actions; E1–E4 ran it.
- **smallalt** (new probe, `gate4/smallalt.c`): smallest program altstack that works with a trapped call in the
  handler (`open` / `nested`):

  | machine | untracked | NEW4 |
  |---|---|---|
  | arm64 | 5,248 / 10,112 | 10,048 / 14,848 |
  | x86 Xeon 6975P-C | 3,904 / 7,488 | 7,488 / 11,072 |

  NEW1 and NEW2 give NEW4's numbers. At common sizes:
  - glibc's `sysconf(_SC_SIGSTKSZ)` and arm64's 16,384 fit every scenario;
  - x86's legacy 8,192 and musl arm64's 12,288 fit `open` but not `nested`.
- Sources: `results/new4/gate/gateB.md`, `results/new4/oldk.md`, `results/envs/E*-*.md`.

**§4.5 integration** (NEW4 preview against the NEW3 preview, same jobs, x64 gnu, arm64 gnu and x64 musl; run
49150112706):
- cold-start race 0/7,200, B7 at vp level 0/4,500;
- vp in vp in 3 combinations and `--dry-run` = NEW3, now on musl too;
- seccomp unavailable: `NotUpdated(TrackingIncomplete)`, no hit;
- smoke cache on a real repo = NEW3 (465 inputs per subtask on gnu).

No output difference from NEW3. `paths` and `unwritable` weren't rerun (code unchanged). Source:
`results/new4/integ.md`.

## 4. Environments on NEW4

| Env | NEW4 result |
|---|---|
| E1 musl, x86-64 (`ubuntu-24.04`, Docker default profile) | step 1: 198/0/22 debug, 47/0 release, 22/0 ignored; `oxlint_type_aware` 10/10; 26/26 corpus cases, classes = NEW3, unique counts within 0.06%, strace 99.78–99.94% with 0 NEW3 paths missing; boardsesh failed 6/6 (4 × rc 139, 2 × rc 1), `KNOWN_B6` |
| E1 musl, aarch64 (`ubuntu-24.04-arm`) | step 1: 189/9/22 debug (9 `KNOWN_B8`), 47/0 release, 21/1 ignored (`oxlint_type_aware`, `KNOWN_B8`); 27/27 real cases incl. boardsesh; vfork leak flat (release spawn path works) |
| E2 Rocky 8, 4.18, glibc 2.28 (aarch64 lima) | §4.1 all = untracked; identity = NEW3; Boehm 0/300; A4 Jest + Next 15 5/5 ok |
| E3 default profile (`node:24-bookworm`), both arches | step 1: 224/0/33, release 62/0, ignored 32/1 (`exe_link_needs_procfs`, env); 11/11 real cases on each arch, classes = NEW3; B9 gone |
| E4 Ubuntu 22.04, 5.15, glibc 2.35 (aarch64 lima) | identity = NEW3; churn/race64 and A4 Jest + Next 15 (5/5) `KNOWN_B6`; Boehm 0/300 |
| E5 arm64 server hardware (N2, V3) | Gate B, A2, B6/B7/B9 repros as on x86; aarch64-musl B8 300/300 (`KNOWN_B8`); R6 arm shards: no NEW4-only class change |

At NEW4, x86 E2/E4 didn't run (decision 17:50Z), and aarch64 E2/E4 ran §4.1, §4.2, Boehm and A4 only.

## 5. Differential NEW3 → NEW4 (R6)

Source: `results/new4/diff/DIFF.md` (final 23:36Z), `results/new4/diff/diff-summary.json`, `decisions-new4-diff.md`.
- **Selection:** NEW3's 171 cases (seed 1117) plus 42 corpus cases with a Node worker-thread or `@swc/core` signal;
  every Next.js case was already in it. 213 selected cases (x86 123, arm 90) in 125 repos, 445 run with their prefix
  cases.
- **Run:** per-mode timeout 1,800 s, modes untracked, main, NEW3, NEW4 (NEW4 last). x86 run 49142241468 (5 shards),
  arm run 49142244752 (4 shards). All 9 shards green; no setup failure, budget stop or harness error.
- **Coverage:** 411 compared (x86 242, arm 169); 34 ENV_FAIL (untracked failed), mostly the same as in the NEW3
  differential.
- **Classes** (criteria 2, 3): 8 NEW4 BREAK/CRASH_SIG cases, all excluded classes identical under NEW3 (S1, K1, D3).
  FLAKY mantaq c1 and new-package c6 are as in rounds 1–2. MAPS in M4 and sampling cases, under NEW3 too. NEW3's
  differential failures that NEW4 doesn't repeat: ethercalc c3 MAPS, and erd-editor c6, which passes in every mode
  with the 1,800 s limit. `KNOWN_B6` 0 in 77 compared Next.js/SWC cases; `KNOWN_B8` 0 (glibc runners).
- **Identity** (criterion 4): 398 cases, 351 identical after normalisation; 47 residual cases explained.
  NEW3-and-main-only rows: 56 in 11 cases. Triage reruns:
  - nuxt-layerscope c6 (arm), 49167530664;
  - BlockNote c5, 49174028544, 6 reps in both orders.

  Both are nondeterministic.
- **MISS** (criterion 5): 14 joint cases, 11 carried over, 3 new and explained.
- **Maps** (criterion 10): NEW4/NEW3 median 0.994; the upward shift NEW3's lent stacks had is gone.
- **Triage of the three open cases:**
  - marimohub c2-test (arm): passes in every mode in 3 isolated reps; no NEW4 difference;
  - Moltenship c2-a11y (x86): not compared, because the triage lane lacked Playwright's browser (B3; not compared in
    round 2 either);
  - nuxt-layerscope c6-ready (arm): nondeterministic, as above.

## 6. P4, preview and overhead on NEW4

- **Preview.** Published; all 8 builds green on attempt 1. vite-plus CI on `c2045d23` is green on every Linux job.
  Ecosystem CI: 31/32 Linux jobs; varlet failed on an apt 403 before any vite-plus code ran (`results/preview/NEW4.md`).
- **P4** (the same 60 repos as NEW3):

  | Target | Valid | Cacheable tasks | Run-2 not hit | Run-3 false hits | Run-4 misses | Tracking incomplete |
  |---|---|---|---|---|---|---|
  | linux-arm64-gnu | 60 | 301 | 31 | 0 | 8 | 0 |
  | linux-x64-gnu | 60 | 301 | 31 | 0 | 9 | 0 |
  | linux-x64-musl | 60 | 272 | 24 | 0 | 5 | 0 |
  | linux-arm64-musl (best effort) | 60 | 272 | 24 | 0 | 5 | 0 |

  Every miss is explained. The extra gnu run-2 not-hit (31 against 30) is myslides `server#prebuild`: it shares a cache
  key with a sibling, and both rewrote the same file before either stored. Source: `results/p4/summary.md`
  "NEW4 re-check".
- **Overhead:** §1 row 9. On both arches BlockNote c2-lint is the closest case: 1.217 lanes (1.206 solo) on aarch64,
  1.194 on x86-64, with NEW4/NEW3 ≈ 1.0. The gap to main is the new backend's, not NEW4's.

## 7. Follow-ups (non-blocking)

New at NEW4:
1. **smallalt cost.** Each trapped call made from a handler that runs on a program-registered altstack adds one kernel
   signal frame there: +3.2–3.6 KiB on x86-64, +4.7–4.9 KiB on arm64. Stacks between one and two frames now overflow
   where untracked fits.
   - Rust std's overflow handler fits at its real sizes. On x86 hosts without AMX it has about 0.8 KiB to spare.
   - NEW1 had the same cost.
   - No real trigger (`results/new4/gate/gateB.md`).
2. **musl launcher panic on a glibc ELF interpreter.** Exec'ing glibc-linked `workerd` on musl (spool, myslides)
   panics in the launcher (`fspy_elf_loader/src/lib.rs:108: cannot open ELF interpreter: Error(2)`). Untracked, the
   exec fails with ENOENT. The task fails either way. Also in the NEW2 and NEW3 P4 logs. A clean ENOENT would match
   untracked (`results/p4/summary.md`).
3. **vp cache-restore race (myslides, arm64-gnu run 4).** `web#cf-typegen` hit the entry that `web#prebuild` (same
   cache key) had just stored in the same run, then failed with `Cache restore failed … failed to extract the output
   archive: No such file or directory`. This is vp's cache code, not fspy. Seen once in 240 pairs and not at NEW2 or
   NEW3 (`results/p4/summary.md`, `../DECISIONS.md` 19:00Z).
4. **README and changelog lines: drafted here, not applied.** They need the PR owner's go-ahead.
   - `crates/fspy/README.md`, Linux limits:
     - "A program that unmaps an alternate signal stack while it is still registered can crash when the thread
       exits under tracking (seen with glibc 2.34 or newer and with musl). The Wasm runtimes in Next.js 16.5.1 and
       older do this when running SWC Wasm plugins (`experimental.swcPlugins`, Jest through `next/jest`)."
     - "On aarch64 musl, a tracked program's `popen` or `posix_spawn` child can crash before exec, because musl runs
       it on a 5 KiB stack that the tracker's signal frame doesn't fit. aarch64 musl is supported on a best-effort
       basis."
   - `CHANGELOG.md`:
     - "Known issue: on Linux, `vp run` can crash tasks that run Next.js 16.5.1 or older with SWC Wasm plugins
       (`next build`, Jest)."
     - "Known issue: on Linux arm64 musl, tracked programs that start children with `popen` or `posix_spawn` can
       crash."
5. **x86-64 musl with AMX.** A process granted AMX tile state (`ARCH_REQ_XCOMP_PERM`) has a frame of about 12 KiB,
   which would overflow musl's spawn child on x86-64 too. NEW3's loan covered it; NEW4 doesn't. Never measured, and no
   JS-toolchain trigger is known (`results/musl-stack/summary.md`).

Carried from the NEW3 list, de-duplicated:

6. Fix-D gap: `readlinkat(open("/proc/self/exe", O_PATH|O_NOFOLLOW), "")` still returns the launcher (A9 on VM and
   x86, = NEW3).
7. Unwritable TMPDIR: fspy-cli and `vp` panic (rc 134) instead of failing the task. Since #1118 the message has lost
   the temp-file path. Not rerun at NEW4; the code is unchanged (`results/new3/integ.md`).
8. vp gaps that released vp shares: non-UTF-8 file names are dropped from task inputs, and a ~1,000-byte repo root
   can't open the cache DB. The second is now a documented limit (§2).
9. Under a noexec TMPDIR or K1, released vp 1.10.0 (main backend) runs a task untracked and caches it, which can give
   a false hit. The new backend fails closed (`results/integ/A12.md`).
10. Released vp can't exec static binaries in cached tasks on kernels before 5.0; the new backend can (changelog line,
    `findings/E2-released-vp-static-exec-einval.md`).
11. S1: `sudo` (setuid) is refused under NO_NEW_PRIVS in tracked tasks; optional docs note.
12. Probe-suite strace comparison: mask `pipe:[N]`, drop EPERM/EACCES from a pid with its own filter, and treat
    Chromium's strace-only temp file as timing.
13. vite-plus PR 3113 is behind vite-plus main (repinned to NEW4 without merging main).
14. D2: the K1 message is only `execv: Permission denied`; nothing names fspy's launcher or Landlock.
15. D6: the noexec-TMPDIR message names neither the launcher nor the temp dir; fallback dir and untracked fallback
    still to do.
16. `echo_matches_kernel_exec` fails where `/bin/echo` is uutils (env).
17. Untracked vp 1.8.0 hung on EL8 after `tsrs` failed to load (observation).

Dropped as obsolete: the B8 hand-rolled-vfork residual (B8 is now a documented limit), #1117's lend cost (#1117 is
gone), and F3 and `execstack` (now documented limits, §2).

## 8. Coverage gaps

None of these changes a criterion by itself.
1. **Old kernels at NEW4.** aarch64 E2/E4 ran §4.1, §4.2, Boehm and A4 only: no fspy suites, no §4.6 matrix, no real
   cases. No x86 4.18 or 5.15 kernel ran a real case at any build (decision 17:50Z: the x86 `rt_sigreturn` ordering
   only matters when a handler rewrites `uc_stack`, which NEW4 never does).
2. **ENOSYS fallbacks on a real kernel.** Only clone3's fallback ran on a real old kernel; openat2 and faccessat2 are
   backported in RHEL 8.10's 4.18. Carried from NEW3.
3. **A6 on x86 and A7.** x86 A6 is the `ident-*` probes, which have no `pidof`/`killall`-by-path rows. A7 (palot)
   wasn't rerun; both rest on unchanged #1111–#1113 code.
4. **B8 through the NEW4 preview `vp` on arm64 musl.** The `spawnstk` tasks under `vp run` that NEW3's table had
   weren't rerun at NEW4. P4 arm64-musl is clean. x86-64 AMX frames were never measured (follow-up 5).
5. **Timing.** 15 cases per arch at NEW4; the full-set figures are estimates (NEW3's full set × NEW4/NEW3 on the 15).
6. **Single-run probes.** Gate B runs each probe once, repeating 3× only after a failure (carried).
7. **Differential scope.** R6 compared 411 cases (213 selected), a sample of the sweep's 2,779. Criteria 3 and 5 rest
   on it plus the NEW2 sweep. Moltenship c2-a11y (x86) wasn't compared at NEW4 (the triage lane lacked the browser).
8. **B6 rate and signature.** On glibc, boardsesh crashed 2/2 first builds and 0/8 later builds; on E1 x86 it failed
   6/6. The first-build pattern (a cold cache?) wasn't tested. The real-project B6 classifications have partial
   signatures (§2). E1 arm64 had one NEW4 boardsesh run.

## Open items for the supervisor

1. **R6:** done; criteria 2–5 and 10 and §5 are filled from the final `results/new4/diff/DIFF.md`.
2. **DECISIONS.md:** closed. `../DECISIONS.md` (~16:50Z entries) records the B6 and aarch64-musl decisions as user
   entries with quotes. D4 obsolete is recorded as the supervisor's inference from them, approved through the plan.
3. **README and changelog lines** (§7 item 4): need the PR owner's go-ahead.
4. **The independent xhigh verdict check** (NEW4-PLAN Wave 3), now that R6 is in.
5. **NEW4 teardown:** done, 2026-12-14 about 00:15–00:25Z (§N12 below, from `teardown-new4.md`).

---

# History

The sections below are the earlier reports, kept as they were. "NEW3 re-check" judged `fb9b87d8` under the
unamended plan, and "NEW2" judged `03fbfbff`. Their section numbers carry an H prefix (NEW3) and an N prefix (NEW2),
so they can't be confused with the NEW4 sections above.

## NEW3 re-check (`fb9b87d8`), as reported 2026-12-13 ~14:45Z

Report subagent report-new3, from the round's records, with all NEW3 data in (differential, aarch64 timing, A13) and
the corrections from `VERDICT-CHECK.md` that the sources back. In this part, "the build under test" is NEW3, slot
`new1` is NEW2 and `new2` is NEW3. NEW3 preview: `vite-plus@0.0.0-commit.92f0572ae9505054e5f2c79122dcc8cf4b00108b`
(`results/preview/NEW3.md`).

### H0. Verdict on NEW3

**NOT READY TO SHIP.** The ship rule needs every §10 criterion to pass. On NEW3, criteria 2, 6 and 8 fail, criterion 1 is
INDETERMINATE, and the other eight pass (criterion 9 only marginally). These keep the verdict at NOT READY:

- **B9 (from #1106; in NEW2 and NEW3 alike).** A program's `SA_ONSTACK` handlers run on fspy's runtime stack, not on
  the stack the program registered. Boehm GC with `GC_register_altstack` then scans across guard pages and crashes.
  In containers: NEW3 12/300 (x86) and 23/300 (arm64), 4.0–7.7%; untracked and main 0/300. On bare runners: NEW3 x86
  4/700 and arm64 19/700, untracked 0 (main wasn't run there). Each bare figure adds the unchanged probe (1/400 and
  10/400) to an instrumented `sp` variant (3/300 and 9/300). D4 accepted this limit only "provided no probe or real
  case fails because of them". The §4.1 probe `boehm-gc-altstack` fails because of it, so D4 doesn't cover it. Fails
  criteria 2, 6 and 8.
- **B10 (from #1117; NEW3 only).** After `raise()` or `pthread_create()` block every signal and restore the mask, the
  lent stack stays registered with the kernel. Later `SA_ONSTACK` handlers in threads that never set an altstack run
  on a runtime stack. The Boehm `noalt` variant crashes NEW3 15/1000 against NEW2 0/1000 (p = 6e-5). It isn't one of
  D4's limits. Fails criterion 2. (It comes from a triage variant, not a §4 probe, so it doesn't count under 6.)
- **`execstack` tunable (round-1 item E; NEW1, NEW2 and NEW3).** A traced `/usr/bin/true` with
  `GLIBC_TUNABLES=glibc.rtld.execstack=2` stops with glibc's "cannot enable executable stack" and exits 127 under NEW2
  and NEW3 on the VM (glibc 2.43, aarch64). Untracked and main exit 0. On x86 (glibc 2.39) it runs in every mode. It
  isn't one of criterion 2's four exceptions, so it is a criterion-2 BREAK. The round logged it only as informational.
- **F3.** `ident-names-fexecve` fails 4/4 on all four E2/E4 guests (kernels before 6.14), as under NEW2. The fexecve
  `comm` is the file name, where the kernel uses the fd number. Exe and status are right, so the supervisor calls it
  cosmetic, but it isn't a D4 limit. Fails criterion 6 on its own, whatever happens to B9 and B10.
- **§4.5 rules not met** (criterion 6). Nested trackers: fspy-cli inside a traced task is refused by design (rc 1, no
  CSV), so vp-in-vp in three combinations replaced it. The supervisor hasn't confirmed that substitution. Long paths:
  the plan's pass is "cache hit on rerun", but a 1,008- or 1,021-byte repo root fails with `unable to open database
  file` before any task runs. Main and released vp fail the same way, so it is a vp limit, not the backend's; it still
  needs an explicit acceptance.
- **Criterion 1 is INDETERMINATE.** CI skipped Test (musl) at `fb9b87d8`, so the vt_bin e2e suite (with ignored tests)
  never ran on musl at NEW3; E1's fspy suites don't include it. A3 had 3 NEW3 runs, where the plan asks for 6/6, and no
  NEW1 run to show the trigger was live on that runner.

NEW3 fixed **B8** (aarch64 musl posix_spawn child crash: 0/20 against NEW2's 20/20, release, debug and the shipped
`vp`) and **B7** (ETXTBSY: 0/300 + 0/300 against NEW2's 30/300 + 41/300). Apart from B7, B8 and B10, NEW3 gives the
same results as NEW2 everywhere: the differential (358 cases run, 334 compared) found no NEW3 regression in a corpus
case, and overhead passes on both arches (NEW3/main geomean ≈ 1.026 on x86-64, 1.016 on aarch64).

**What would flip the verdict** (each item maps to a row of §H1 that doesn't pass):
1. **Fix B10 in #1117** (criterion 2). `end_loan` has to take the lent stack back on every path that unblocks
   signals, including glibc's `raise()` and `pthread_create` block/restore pairs. Pass: the `noalt` variant at NEW2's
   0/1000, with 0 off-stack handler calls in threads without an altstack.
2. **B9: fix it, or have the user accept it** (criteria 2, 6, 8). Either fix it in #1106's design (register the
   program's own stack whenever it is usable; or move `SA_ONSTACK` handler frames onto it with a trampoline) and rerun
   `boehm-gc-altstack` ≥ 300 times per arch; or the user explicitly accepts B9, with its trigger scope: a program
   `SA_ONSTACK` handler, interrupted by a collection, in a thread whose altstack is registered with
   `GC_register_altstack`. Plain Boehm programs are unaffected (NEW3 0/300). D4 is one decision with one proviso, so
   accepting B9 means accepting D4 again as a whole, without the proviso: the churn and nested-autodisarm D4 rows rest
   on the same limit. The triage also infers a silent variant (a skipped stack scan, so heap corruption instead of
   SIGSEGV), never observed or probed; the user should know that before accepting.
3. **`execstack` tunable: fix it, or have the user accept it** as a fifth criterion-2 exception (criterion 2).
4. **F3: fix it, or have the user accept it** (criterion 6).
5. **§4.5** (criterion 6): the supervisor confirms vp-in-vp as the nested-tracker check, and the user accepts the
   long-repo-root limit as vp's (or vp fixes it).
6. **Criterion 1:** Test (musl) green at the head under test; and A3 at 6/6, or a logged call that §2's short check
   allows 3 runs.
7. **Re-check the new head.** Any fix moves the head (plan §2): the B8/B9/B10 repros, Gate B on both arches, E1
   aarch64, the musl P4 targets, a short differential and A13 at the new head.

**Merge-order hazard** (an inference). The stack can't simply stop before #1117. Every measured build without #1117
(NEW1, NEW2) crashes musl's `posix_spawn`/`popen` child from a thread 20/20 on aarch64 musl release, and #1118 doesn't
touch that path. NEW3's reworked #1106 (`651953ef`) and `0f5b5292` weren't measured for B8, so this rests on NEW1, NEW2
and the code. Stopping before #1106 also brings back B6. So B10 must be fixed in #1117 (or on top of it), not by
dropping it, and B9 needs a fix to #1106's design or the user's acceptance.

### H1. §10 release criteria on NEW3

| # | Criterion | Verdict | Numbers (NEW3; NEW2 where it differs) | Source |
|---|---|---|---|---|
| 1 | Gate A on both architectures | **INDETERMINATE** | A13: CI skipped Test (musl) at `fb9b87d8`, so the vt_bin e2e suite (with ignored tests) never ran on musl at NEW3; E1's musl fspy suites (debug 205/0/22, release 54/0/22, ignored 22/0) don't include it. Test (linux-gnu), which runs vt_bin e2e on x86, and every other job that ran are green. A3: boardsesh rc 0 3/3 on x86 (8.84–10.46 GiB), where the plan asks for 6/6, with no NEW1 run as a control. The rest passes: A1 `ok` 3/3 on VM, x86 (Xeon 8370C) and N2; A2 VM fspy 263 pass / 1 env fail (uutils echo, as NEW2), Actions arm64 fspy 264/0, ELF 12/0, vt_bin e2e 318/0; A4 Jest 20/20 for Next 16 and 15, `next build` 3/3, on VM and x86, N2 10/10; A5 34 rows: 32 keep their round-2 classes (3 of them lose a round-2 MISS), boardsesh c1 PASS on x86 and arm, discordkit c3 ENV_FAIL on both machines as in round 2; A6 = untracked on VM, E2 and E4 (on x86 the A6 table wasn't run at NEW3; §4.2 probes instead); A7 palot 3/3; A8, A11, A12 messages byte-identical to NEW2; A9 = NEW2; A10 cache miss → hit on all 4 targets (table §H3) | `results/A13-ci-new3.md`, `results/gateA-new3-x86.md`, `results/new3/gateA-aarch64.md`, `results/new3/integ.md`, `results/new3/DIFF.md` |
| 2 | No BREAK/CRASH_SIG caused by the build (except K1, 32-bit, noexec, setuid/NNP) | **FAIL** | B9: `boehm-gc-altstack` SIGSEGV, NEW3 12/300 (x86) and 23/300 (arm64) in containers, untracked and main 0; bare runners NEW3 4/700 and 19/700, untracked 0, main not run; NEW2 14/300 and 13/300 in containers. B10: `noalt` variant NEW3 15/1000, NEW2 0/1000. `execstack` tunable: a traced `/usr/bin/true` exits 127 under NEW2 and NEW3 on the VM (glibc 2.43), untracked and main 0; there since NEW1 and not one of the four exceptions. B8 fixed (0/20), B7 fixed (0/300 ×2). E1/E3 real cases 0 BREAK; typestyles c1-ci on E1 x86 failed 1 of NEW3's 2 runs (NEW2 2 of 2, untracked 0 of 2) on a vitest 5 s timeout, class PASS by the harness rules because NEW3's first run matched untracked. P4 output has no segfault, SIGSYS or `Text file busy`. Differential: 10 NEW3 BREAK/CRASH_SIG cases; 9 have the same class under NEW2 in the same run (S1 ×5, K1 ×2, D3 i386, erd-editor c6 hitting the 1,200 s harness timeout on a slow runner), the 10th is Moltenship c2-a11y, round 1's B3. NEW2 failed this on B8 | §H2 below; `findings/B9-boehm-runtime-altstack-triage.md`, `findings/envs-ctr-boehm-gc-runtime-altstack.md`, `results/new3/gateA-aarch64.md` (row E), `results/new3/vm-logs/a9-run1.log`, `results/envs/E1-x86_64.md` |
| 3 | No round-1 PASS that fails under the build and passes under the reference | **PASS** | NEW3 vs NEW2 differential (x86 95 and arm 76 selected cases, 334 compared): 2 cases pass under NEW2 and fail under NEW3 in the same run, both known: Moltenship c2-a11y = B3 (Vitest results-cache order, same alternation as round 2) and ethercalc c3 MAPS = M6 sampling (6 isolated reps: NEW3 5,637–8,645, NEW2 5,425–8,672). Round 2's FIX_REGRESSION cases pass under NEW3 apart from discordkit c3 (ENV_FAIL, drift). NEW2 vs NEW1: PASS. B10 is a NEW3-only regression, but in a triage variant, not a corpus case | `results/new3/DIFF.md` §2, `results/sweep/SWEEP.md` §3.1 |
| 4 | Access sets identical on the 100-case sample, apart from #1113 paths | **PASS** | NEW3 vs NEW2 on all 318 cases where untracked, NEW2 and NEW3 exit 0. These are the differential's signal-selected cases, not the plan's seed-20261213 sample. 41 exact, 245 after normalisation and round-1 same-build noise; 73 residuals, all temp names, cache/build state, accumulating logs, order-dependent work or nondeterministic probes. `DIFF.md` normalises step by step, so a row survives when its collapsed form is in both sets; normalised in one step, 36 of the 73 become identical and no case keeps more than 6 rows that main and NEW2 have and NEW3 lacks (recomputed for this report). No NEW3-only loss: the one candidate (nuxt-layerscope c5, 2 shiki files) is lost by NEW2 too in isolated reruns (NEW2 0 rows in 2 of 5, NEW3 in 1 of 10). NEW1 vs NEW2 on the seed sample: 88/100 | `results/new3/DIFF.md` §3, `results/new3/diff.json`, `results/sweep/SWEEP.md` §4 |
| 5 | Every MISS explained | **PASS** | MISS is joint (main recorded, neither NEW2 nor NEW3), so NEW3 adds none; 10 cases with MISS, each in a round-2 group or G7 (postcss probes). NEW2: MISS_MATCHED 15, MISS_NEW 48, MISS_CANDIDATE 27, all grouped | `results/new3/DIFF.md` §4, `results/sweep/SWEEP.md` §3.4 |
| 6 | §4 probes pass, or the difference is one D4 accepted | **FAIL** | B9 breaks D4's condition. F3 fails on its own: `ident-names-fexecve` 4/4 on all four E2/E4 guests (kernels before 6.14), not a D4 limit. §4.5: the nested-tracker check was replaced by vp-in-vp (fspy-cli under `vp run` is refused, rc 1, no CSV) and the supervisor hasn't confirmed the substitution; a 1,008- or 1,021-byte repo root gets no cache hit (`unable to open database file`; a vp limit, the same on main). Otherwise NEW3 = NEW2 on every probe on VM, N2, EPYC 9V74 and E1–E4: §4.1 3 D4 rows with the listed behaviour (accepted only while D4 stands; flip item 2); §4.2 16/16 on 7.0; §4.4 12/12; §4.6 only KNOWN rows and the Chromium strace artefact. B10 counts under criterion 2 | §H3 below, `results/new3/E2E4.md`, `results/new3/integ.md` |
| 7 | No corpus repo depends on D1's residual | **PASS** | scan: 332/335 repos, 831 hits in 79 repos, `depends_on_d1_residual` empty; sweep: 78 flagged repos, no failure tied to a process lookup. NEW3 changes nothing here (#1113 rebased only) | `results/scans/proc-scan.md`, `results/sweep/SWEEP.md` §5 |
| 8 | E1–E5: no BREAK/CRASH_SIG; `PR_SET_MM_MAP` works or degrades cleanly | **FAIL** (B9 only) | B9 crashed the E3 probe run (1 of 4 NEW3 runs on each arch) and reproduces on E5's arm64 runner (19/700 bare); it isn't environment-specific. Everything else passes: E1 27/27 real cases on each arch by harness class (typestyles c1-ci on x86: one NEW3 rerun failed on a vitest timeout, as both NEW2 runs did), B8 fixed; E3 11/11 on each arch; E2/E4 steps 1–3 = NEW2 on both arches; boardsesh PASS in E1 and E3; `PR_SET_MM_MAP` = 0 on 4.18, 5.15 and under both container profiles. No real case ran on x86 E2/E4 at any build (§H7). NEW2 failed this on B8 | §H4 below, `results/envs/E1-*.md`, `results/envs/E3-*.md`, `results/new3/E2E4.md` |
| 9 | Overhead: geomean ≤ 1.10, no case > 1.25, each arch | **PASS (marginal)** | x86-64 (codespace; the 15 costliest cases rerun): full-set estimate NEW3/main ≈ 1.026, ≈ 1.026 without effect-cf c1 (case-by-case 1.023); the rerun subset 1.066 (1.067 without effect-cf c1), max 1.228 (BlockNote c2-lint); NEW3/NEW2 1.005. aarch64 (VM, all 66 cases, solo reruns substituted): 1.016, 1.017 without effect-cf c1, max 1.208 (BlockNote c2-lint solo). That case's lane value is 1.295, above 1.25. The solo rerun is the brief's rule, not the plan's (§7 asks only for a quiet machine), so this PASS is a judgement call. BlockNote c2-lint is within about 4% of the limit on both arches. NEW3/NEW2 1.002 | `results/timing/x86-64/new3.md`, `results/timing/aarch64/report.md` |
| 10 | No MAPS growth, incl. churn and fork probes | **PASS** | Differential: NEW3/NEW2 peak maps median 1.006 (p90 1.06, n = 332), median +3 entries over cases with ≥ 1,000 maps; tree RSS and maxrss medians 1.00; the high-ratio cases are sampling (ethercalc c3 M6, effect-cf c2 bimodal in every mode over 8 reps). Probes: VM churn peak 41–42 (bound 228), fork500 139–153 (bound ≥ 258); altstack-race64 about +20 maps against NEW2 on 3 machines, within its bound; 500-spawn loops flat. The `blocksig-threads` probes block with `sigfillset`, which leaves out libc-internal signals, so they don't trigger #1117's lend (it needs all 64 bits). The only direct lend measurement is `spawnstk lend 64`: +138 maps and +22.6 MiB VSZ for 64 threads against NEW2, kept after they exit. The lend path at scale was never probed (§H7) | `results/new3/DIFF.md` §5, `results/new3/gateB-aarch64-vm.md`, `results/gateB/*/summary.md`, `results/musl-stack/summary.md` |
| 11 | P4 on every Linux target | **PASS** | 60/60 valid repos on arm64-gnu, x64-gnu, arm64-musl and x64-musl; 0 false hits, 0 unexplained misses, 0 tracking incomplete. The VM's 15-repo lane was skipped (TIMING_ACTIVE). NEW2: 142–152 valid per target | `results/p4/summary.md` "NEW3 re-check" |
| 12 | ≥ 30 passing repos per arch in the sweep | **PASS** | NEW2 sweep: aarch64 163, x86-64 289. The NEW3 plan reuses the NEW2 sweep for what the differential doesn't touch (`../DECISIONS.md` 08:36Z) | `results/sweep/SWEEP.md` §6 |

### H2. Blockers

#### Fixed

| # | What | Fixed by | NEW3 evidence |
|---|---|---|---|
| B6 | A thread that frees its altstack without disabling it gets SIGSEGV at exit (Wasmtime/Wasmer SWC plugins in Next.js) | #1106 (NEW2 on) | A1 `ok` 3/3 on VM, x86 and N2 (NEW1 SIGSEGV 3/3); A4 Jest Next 16 and 15 20/20 each on VM and x86, `next build` 3/3; boardsesh c1-typecheck 3/3 on x86 and PASS in E1/E3 on both arches |
| B4 | Other processes see fspy's launcher as a traced program's `exe` and `comm` | #1111–#1113 (NEW2 on), D1 residual accepted | A6 traced-observer rows = untracked (VM, E2, E4); §4.2 16/16 on 7.0; A7 palot 3/3; `PR_SET_MM_MAP` = 0 on 4.18, 5.15, containers |
| B7 | ETXTBSY on the first traced spawn while other threads spawn | #1118 (NEW3) | `etxtbsy spawn 4`: NEW3 0/300 (VM) and 0/300 (x86 EPYC 7763) against NEW2 30/300 and 41/300; vp level 0/4,500; cold-start race 0/7,200; vite-plus CI on the NEW3 pin green, including the Linux x64 test that failed under NEW2 |
| B8 | aarch64 musl: a `posix_spawn`/`popen` child of a thread without an altstack takes the SIGSYS frame on musl's 5,120-byte child stack and crashes | #1117 (NEW3) | `popen` and `realfa` from a thread: NEW3 release 0/20 on VM M4 and N2, debug 0/20 on M4, N2 and Neoverse-V3, against NEW2 20/20; tsgolint `envp = NULL` 0/20 against 20/20; `oxlint_type_aware` (debug, musl) 10/10 against 0/10; NEW3 preview `vp` on arm64 musl 0/20 against the NEW2 preview's 20/20. x86-64 margin +1,120 bytes |

Sources: `results/musl-stack/summary.md` "NEW3 re-check", `findings/envs-ctr-musl-debug-envp.md`,
`findings/E1-etxtbsy-first-launch.md`, `results/new3/integ.md`, `results/preview/NEW3.md`, Gate A files above.

#### Open: B9, Boehm GC registered altstacks (criteria 2, 6, 8)

- **Rates.** `boehm-gc-altstack` (8 threads, each registers a 64 KiB altstack with `GC_register_altstack`), 300 direct
  runs in `node:24-bookworm` under Docker's default profile: x86 NEW2 14, NEW3 12; arm64 NEW2 13, NEW3 23; untracked
  and main 0 on both. NEW2 vs NEW3 over both arches 31/660 vs 36/660 (p = 0.62). Bare runners (no container filter):
  x86 NEW3 4/700, arm64 NEW3 19/700, untracked 0.
- **Attribution: #1106, first commit `d5738b87`.** x86 container, 400 runs each: `76905b9f` (#1105 head) 0, NEW1 0,
  `d5738b87` 15, `651953ef` (#1106 head) 23, NEW3 18 (p = 5e-5 for 0 vs 15).
- **Mechanism (confirmed).** Every program `SA_ONSTACK` handler call runs on a stack the program didn't register (NEW2
  9,280/9,280, NEW3 12,384/12,384; untracked 9,600/9,600 on the registered stack). Boehm's suspend handler records
  that sp. It is in neither the registered altstack nor the thread stack, so Boehm scans from it up to the thread's
  stack top, across guard pages, and a marker thread faults. All 112 symbolized cores show this layout.
- **Scope.** Needs a program `SA_ONSTACK` handler, interrupted by a collection, in a thread whose altstack is
  registered with `GC_register_altstack`. Plain Boehm: untracked 0/200, NEW2 0/200, NEW3 0/300 (Boehm's own suspend
  handler isn't `SA_ONSTACK`). Mono's legacy Boehm mode registers altstacks but masks the suspend signal in its
  handler; Crystal doesn't register; a GitHub code search found no other non-vendored callers; no JS toolchain in the
  E1/E3 sets uses Boehm. Go, cgo and HotSpot: 0 failures in 100 runs each. Inferred, not observed: when the runtime
  stack lies above the thread stack, Boehm skips that thread's stack instead (possible heap corruption).
- **Fix direction (triage).** Make the kernel's stack for a thread that set its own altstack the program's own stack
  whenever it is usable; switch to a runtime stack only when the program's stack is unmapped, freed or too small for a
  SIGSYS frame. Cheaper alternative: run `SA_ONSTACK` program handlers through a trampoline that moves the frame onto
  the registered stack (restores sp and `uc_stack`).
- Evidence: `findings/B9-boehm-runtime-altstack-triage.md`, `findings/envs-ctr-boehm-gc-runtime-altstack.md`,
  `results/b9/`, `results/envs/NEW3-*-e3-repro/`.

#### Open: B10, #1117's lent stack outlives the blocking call (criterion 2)

- **Rates.** Boehm `noalt` and `noaltq` variants (no `sigaltstack`, no `GC_register_altstack`, an `SA_ONSTACK`
  SIGUSR1 handler), x86 container: untracked 0/700, NEW2 0/1,000, `651953ef` 0/700, `0f5b5292` (#1118 head, NEW3
  without #1117) 0/700, `3344ca65` (#1117 commit 1) 15/700, NEW3 15/1,000 (p = 6e-5 against NEW2).
- **Attribution: #1117.** It starts at `3344ca65`; `fb9b87d8` narrows it but doesn't fix it.
- **Mechanism.** Handler calls off the thread stack: NEW3 18,009/21,384, `3344ca65` 21,132/21,132, NEW2 2,400/21,600
  (main thread only, its pre-installed initial stack), `651953ef` and `0f5b5292` 0. glibc's `raise()` and
  `pthread_create` block every signal and then restore the mask. #1117 lends a runtime stack during the block, but the
  lent stack stays registered after the restore. After the first `raise()` or `pthread_create()`, handlers in threads
  that never set an altstack run on a runtime stack. All 15 NEW3 cores show B9's layout. This contradicts
  `fb9b87d8`'s stated intent (no target handler runs on a lent stack).
- **Scope.** Any program whose handlers assume the thread stack, or read `uc_stack` or their own sp, in threads with
  no altstack. Go, cgo and HotSpot: 0 failures in 100 runs each under NEW3.
- **Fix direction (triage).** `end_loan` must reclaim the lent stack on every path that unblocks a signal; or return
  it on `rt_sigreturn` from the lending handler; or lend only for the `clone`/`vfork` the loan exists for. Regression
  test: a thread with no altstack calls `raise()` twice with an `SA_ONSTACK` handler that checks its sp is on the
  thread stack.
- Evidence: `findings/B9-boehm-runtime-altstack-triage.md` §4, `results/b9/run-49097314424/`,
  `results/b9/run-49096451680/`.

#### Open: `execstack` tunable (criterion 2)

- **What.** With `GLIBC_TUNABLES=glibc.rtld.execstack=2`, a traced `/usr/bin/true` stops with "Fatal glibc error:
  cannot enable executable stack as tunable requires …" and exits 127 under NEW2 and NEW3. Untracked and main exit 0.
- **Where.** The VM (aarch64, glibc 2.43), in every NEW3 A9 run. On x86 (glibc 2.39) the row exits 0 in every mode.
- **Since.** NEW1: round 1's smoke run listed it as a "known optional gap" (item E), and Gate A kept it as an
  informational row. It isn't one of criterion 2's four exceptions (K1, 32-bit, noexec, setuid under NO_NEW_PRIVS), so
  it is a BREAK caused by the build. It needs a fix or the user's explicit acceptance as an exception.
- Evidence: `results/new3/gateA-aarch64.md` (row E), `results/new3/vm-logs/a9-run1.log`, `results/vm-gateA/A9.md`,
  `results/cs-gateA/A9.md`, `../LOG.md` (18:08Z).

#### Also failing or open on the letter

- **F3** (criterion 6): fexecve `comm` before 6.14, 4/4 on all four E2/E4 guests (`findings/E2E4-fexecve-comm-pre614.md`).
- **§4.5** (criterion 6): the nested-tracker substitution is unconfirmed, and a ~1,000-byte repo root gets no cache hit
  (`results/new3/integ.md`, `results/integ/4.5-integration.md`).
- **A13 and A3** (criterion 1): Test (musl) didn't run at `fb9b87d8`; A3 had 3 runs, not 6.

Unchanged and accepted: B2 (32-bit exec, D3) and K1 (Landlock, D2) behave as in round 1 and NEW2.

### H3. Gate A and Gate B on NEW3

**Gate A** (NEW3 and NEW2 in the same job or VM session every time; no item changed outcome between them):

| Item | aarch64 | x86-64 | Verdict |
|---|---|---|---|
| A1 | VM: `ok` 3/3 (gnu and static musl); N2: 3/3; NEW1 SIGSEGV 3/3 | Xeon 8370C: `ok` 3/3 | PASS |
| A2 | VM: fspy 263/1 (env), `altstack.rs` 7/7 incl. #1117's 4 new tests, `proc_identity.rs` 7/7, release ELF 11/1 (env), `vt_materialized_artifact` 4/4 + 5/5 reruns; Actions arm64: fspy 264/0, ELF 12/0, vt_bin e2e 318/0 | fspy suites pass in E1, E3 (Docker) and E2/E4 (KVM) x86 step 1 (one env-only ignored failure in E3); vt_bin e2e at NEW3 on x86 is green in stack CI Test (linux-gnu) (A13) | PASS |
| A3 | – (plan: codespace only); boardsesh PASS in E1/E3 on arm | EPYC 9V74: rc 0 3/3, 127–201 s, peak 8.84–10.46 GiB, no OOM; the plan asks for 6 runs, and the job had no NEW1 run as a control | short (3 of 6) |
| A4 | VM: NEW3 20/20 (Next 16.4.6) and 20/20 (15.5.29), `next build` 3/3; N2 10/10; E2/E4 VMs 20/20 | Xeon 8573C: 20/20 and 20/20, `next build` 3/3 | PASS |
| A5 | differential (arm): boardsesh c1 PASS; A5 rows keep their round-2 classes | differential (x86): same; discordkit c3 ENV_FAIL (untracked webServer timeout), as in round 2 | PASS (34 rows, `results/new3/DIFF.md`) |
| A6 | VM, E2, E4: traced-observer rows = untracked; untracked observer sees the launcher (D1) | A6 table not run at NEW3. Instead: §4.2 identity probes 16/16 (EPYC 9V74), which have no `pidof` or `killall` by path rows; E2/E4 x86: launcher's `PR_SET_MM_MAP` = 0, `process.title` and exe right for a traced parent | PASS on aarch64; x86 partial |
| A7 | – | Xeon 8573C: 3/3, 6,244 tests pass, linux-install-lifecycle 12/12 | PASS |
| A8 | arm64 gnu (Actions): preview `vp run` fails, not cached | `execv: Permission denied`, exit 1; preview `vp run` fails, not cached (x64 gnu and musl) | PASS, = NEW2 |
| A9 | VM, 3 runs: every row = NEW2; Chromium sandbox on; TSYNC → EINVAL (#1104); maps 32 → 36 after the first spawn, then flat to 500 | every row = NEW2; Chrome 1259 sandboxed; spawn loop 40 → 40 and 46 → 46 | PASS |
| A10 | arm64 gnu (Actions): miss → hit → edit miss → hit; arm64 musl: cached `vp run lint` hit (musl-stack) and P4 60 valid | x64 gnu and x64 musl: same | PASS |
| A11 | – | ENOEXEC / 126 (main SIGSYS / 159) | PASS, = NEW2 |
| A12 | VM fspy-cli: rc 1 at once, NEW2's exact message; arm64 gnu `vp`: fails, not cached | fspy-cli and `vp` (x64 gnu and musl): same message, not cached; an exec-allowed TMPDIR then misses and hits | PASS, = NEW2 |
| A13 | `gh pr checks 1117` at `fb9b87d8`: Test (linux-gnu) (includes vt_bin e2e), Clippy, Benchmark (linux), Format and done green; Test (musl) skipped by CI's conditions | E1 musl fspy suites at NEW3, debug 205/0/22, release 54/0/22, ignored 22/0 on both arches; they don't include the workspace `cargo test` and `--ignored` run the musl job does, so vt_bin e2e never ran on musl | **INDETERMINATE** (`results/A13-ci-new3.md` calls it PASS; the plan needs the musl job green) |

**Gate B** (worst verdict per probe, NEW3; NEW2 identical on every row unless noted):

| Machine | §4.1 | §4.2 | §4.4 | §4.6 |
|---|---|---|---|---|
| VM `rwo` (aarch64, 7.0) | 10 PASS, 3 D4 | 16 PASS | 12 PASS | 26 PASS, 1 FAIL (Chromium strace artefact), 2 KNOWN |
| N2 (Actions arm64) | 13 PASS, 3 D4 | 16 PASS | 12 PASS | 27 PASS, 2 KNOWN |
| EPYC 9V74 (Actions x86) | 13 PASS, 3 D4 | 16 PASS | 12 PASS | 26 PASS, 1 FAIL (mime.cache artefact), 4 KNOWN |
| E1 musl | VM 65 rows, arm runner 67 rows, x86 71 rows: PASS / D4 / KNOWN only, 0 differences from NEW2 | | | |
| E2 4.18 (aarch64 / x86) | 10 PASS, 3 D4 | 15 PASS, 1 FAIL (F3) | 12 PASS | 23 PASS, 1 FAIL, 1 KNOWN / 22 PASS, 1 FAIL, 2 KNOWN (Chromium artefact) |
| E3 bookworm | VM 63 rows = NEW2 (pipe-inode rows masked); arm and x86 runners: **boehm-gc-altstack SIGSEGV in 1 of 4 NEW3 runs** (B9; 300-run repro above); x86 `sig-pipe-int` 1 of 4, then 30/30 in every mode (noise) | | | |
| E4 5.15 (aarch64 / x86) | 10 PASS, 3 D4 | 13 PASS, 3 FAIL (F3 + 2 pipe-inode artefacts) | 12 PASS | 27 PASS, 2 KNOWN / 26 PASS, 3 KNOWN |

- The D4 rows (altstack-churn, vfork-sigaltstack, nested-autodisarm) show the same listed behaviour as NEW2.
- `boehm-gc-altstack` passed its single run in the VM, N2, EPYC, E1, E2 and E4 suites. B9 shows only over many runs.
- New `blocksig-threads64/512` rows: PASS everywhere, maps near untracked. They block with `sigfillset`, which leaves
  out libc-internal signals, so they don't trigger #1117's lend (it needs all 64 bits); they say nothing about its cost.
- Sources: `results/new3/gateB-aarch64-vm.md`, `results/gateB/x86-64-gha/summary.md` and
  `results/gateB/arm64-gha/summary.md` "NEW3 re-check", `results/envs/E1-*.md`, `results/envs/E3-*.md`,
  `results/new3/E2E4.md`.

**§4.5 integration** (NEW3 preview vs NEW2 preview, same jobs, x64 gnu, arm64 gnu, x64 musl; run 49092176046):
cold-start race 0/7,200; B7 at vp level 0/4,500; vp in vp in 3 combinations and `--dry-run` = NEW2; seccomp
unavailable gives `NotUpdated(TrackingIncomplete)` and no hit; odd paths miss then hit, fspy-cli NEW2 vs NEW3 0 diff
lines, with the same two vp gaps. Two plan rules aren't met (criterion 6): fspy-cli under `vp run` is refused (rc 1, no
CSV), so vp-in-vp stands in for nested trackers, unconfirmed by the supervisor; and a 1,008-byte repo root fails with
`unable to open database file`, so it never gets the cache hit the plan asks for (main fails the same way).
The only output difference is the unwritable-TMPDIR panic text (follow-ups). Source:
`results/new3/integ.md`.

### H4. Environments on NEW3

| Env | NEW3 result |
|---|---|
| E1 musl (aarch64: VM + `ubuntu-24.04-arm`; x86: `ubuntu-24.04`) | step 1: 205/0 debug, 54/0 release, 22/0 ignored on both arches; `altstack.rs` 7/7; debug `oxlint_type_aware` 10/10 (NEW2 0/10); real cases 27/27 PASS on each arch (26 + boardsesh), classes = NEW2, strace 99.78–99.94% with 0 NEW2 paths missing from NEW3. typestyles c1-ci on x86 failed 1 of NEW3's 2 runs (the rerun), NEW2 2 of 2, untracked 0 of 2, each on the same vitest 5 s timeout; class PASS because NEW3's first run matched untracked |
| E2 Rocky 8, 4.18 (aarch64 lima VM; x86 KVM guest) | fspy 220/0, ignored 32/0, `vt_materialized_artifact` 4/4 (#1118's forked-child write works without clone3); `PR_SET_MM_MAP` = 0; A1/B6b ok; A4 (Next 15) 20/20 on aarch64; probes = NEW2 |
| E3 default profile (`node:24-bookworm`) | step 1: 231/0, ignored 32/1 (`exe_link_needs_procfs` needs unshare, env); real cases 10/10 + boardsesh on each arch, 0 true misses; probes = NEW2 except B9 |
| E4 Ubuntu 22.04, 5.15 (aarch64 lima VM; x86 KVM guest) | fspy 231/0, release ELF 11/0, ignored 33/0, `vt_materialized_artifact` 4/4; `PR_SET_MM_MAP` = 0; A4 20/20 (Next 15 and 16), `next build` 3/3 on aarch64; probes = NEW2 |
| E5 arm64 server hardware (N2) | Gate B = NEW2; A1 3/3, A4 10/10; B8 fixed on N2 and V3; B9 19/700 bare |

E2/E4 ran steps 1–3 on NEW3; their real cases are NEW2's, and none ran on x86 (§H7). §N6 has NEW2's instances; at NEW3,
E1 and E3 aarch64 ran on GitHub `ubuntu-24.04-arm` (Docker 28.0.4, kernel 7.0.0-1020-azure).

### H5. P4, preview and overhead on NEW3

- **Preview.** Published, all 8 builds green, no reruns; vite-plus CI on `92f0572a` green (25 pass, 4 skipped),
  including the Linux x64 test that hit ETXTBSY under NEW2 (`results/preview/NEW3.md`).
- **P4** (60 repos, the same on every target):

  | Target | Valid | Cacheable tasks | Run-2 not hit | Run-3 false hits | Run-4 misses | Tracking incomplete |
  |---|---|---|---|---|---|---|
  | linux-arm64-gnu | 60 | 301 | 30 | 0 | 11 | 0 |
  | linux-x64-gnu | 60 | 301 | 30 | 0 | 10 | 0 |
  | linux-arm64-musl | 60 | 270 | 24 | 0 | 5 | 0 |
  | linux-x64-musl | 60 | 272 | 24 | 0 | 7 | 0 |

  Every miss is explained. Of 240 (target, repo) pairs, 37 differ from NEW2: the run-3 probe picked another file (33),
  myslides' shared cache key and musl bail timing, and fiveway's dependency drift (fails the same on both builds in a
  back-to-back recheck). Source: `results/p4/summary.md` "NEW3 re-check".
- **Overhead, x86-64** (codespace, 15 costliest cases rerun, 08:42–10:30Z): rerun subset NEW3/main 1.066 (1.067
  without effect-cf c1), max 1.228 (BlockNote c2-lint; NEW2/main 1.218 in the same run); full-set estimate ≈ 1.026
  with and without effect-cf c1 (case-by-case 1.023); NEW3/NEW2 1.005, max 1.048. No case > 1.25. PASS.
- **Overhead, aarch64** (VM `rwo`, all 66 cases, lanes 09:03–13:39Z, solo reruns 13:40–13:54Z): with the two solo
  reruns substituted, NEW3/main 1.016 (1.017 without effect-cf c1, a near no-op of ~0.35 s), max 1.208 (BlockNote
  c2-lint solo); lane values alone 1.020 (1.020 without effect-cf c1), max 1.295 (BlockNote c2-lint, the only lane
  value > 1.25). NEW3/NEW2 1.002 (1.005 lanes); yielded-dev/agent c6's lane 1.139 measured 0.998 solo. Go group
  NEW3/NEW2 0.986. PASS.
- BlockNote c2-lint is the closest case on both arches (1.228 and 1.208), with NEW3/NEW2 about 1.0, so the gap to main
  is the new backend's, not NEW3's.

### H6. Follow-ups (non-blocking)

Items 13 and 14 keep their numbers but moved up, because they fail a criterion.

1. B8 residual: a hand-rolled `vfork`/`clone(CLONE_VM)` child on a small stack, whose parent masked with musl's
   `sigfillset` (bits 32–34 clear), gets no lend and still takes 4,768 bytes on aarch64; no real program seen
   (`results/musl-stack/summary.md`).
2. #1117 lend cost: each thread that ever blocks every signal keeps a runtime stack (2 maps, ~350 KiB virtual,
   ~12 KiB RSS on aarch64); 64 threads cost +138 maps, +22.6 MiB VSZ and +0.8 MiB RSS, reused by later threads.
   Probably also behind altstack-race64's +20 maps (`results/musl-stack/summary.md`).
3. Fix-D gap: `readlinkat(open("/proc/self/exe", O_PATH|O_NOFOLLOW), "")` still returns the launcher in NEW3 (A9 on
   VM and x86).
4. Unwritable TMPDIR: fspy-cli and `vp` panic (rc 134) instead of failing the task; NEW3's message lost the temp-file
   path (bare `Os { code: 13 }`) because #1118 writes in a forked child (`results/new3/integ.md`).
5. vp gaps that released vp shares: non-UTF-8 file names are dropped from task inputs, and a ~1,000-byte repo root
   can't open the cache DB; unchanged on NEW3 (`results/new3/integ.md`). The long root also misses §4.5's "cache hit on
   rerun" (criterion 6, verdict).
6. Released vp 1.10.0 (main backend) on glibc runs a task untracked and caches it under a noexec TMPDIR (a false hit
   after an input change) or the K1 rule; NEW2/NEW3 fail closed (`results/integ/A12.md`, F7).
7. Released vp can't exec static binaries in cached tasks on kernels before 5.0; NEW2/NEW3 can (changelog line,
   `findings/E2-released-vp-static-exec-einval.md`).
8. S1: `sudo` (setuid) is refused under NO_NEW_PRIVS in tracked tasks (`playwright install --with-deps`); optional
   docs note (`results/sweep/sudoscan.json`).
9. Probe-suite strace comparison: drop EPERM/EACCES results of a pid that installed its own filter, mask
   `pipe:[N]`, and treat Chromium's strace-only `TransportSecurity` temp file as timing
   (`findings/gateB-x86-chromium-mime-eperm.md`, `results/new3/gateB-aarch64-vm.md`).
10. vite-plus PR 3113 is now behind vite-plus main (repinned to NEW3 without merging main); update it before the next
    preview (`results/preview/NEW3.md`).
11. D2: the K1 message is only the program's `execv: Permission denied`; nothing names fspy's launcher or Landlock
    (unchanged on NEW3).
12. D6: the noexec-TMPDIR message names neither the launcher nor the temp dir, and the launcher is still written to
    the noexec mount; fallback dir plus untracked fallback still to do (unchanged on NEW3).
13. F3: moved to the verdict (fails criterion 6 on its own).
14. `execstack` tunable: moved to §H2 Blockers (a criterion-2 BREAK outside the exceptions).
15. `echo_matches_kernel_exec` fails where `/bin/echo` is uutils (env; NEW1, NEW2, NEW3 alike).
16. Untracked vp 1.8.0 hung on EL8 after `tsrs` failed to load (observation, F12).

### H7. Coverage gaps

What the round didn't measure, at NEW3 or at all. None of these changes a criterion by itself.

1. **Real cases on old and mid kernels on x86.** The x86 E2 (4.18) and E4 (5.15) guests ran under KVM but did only
   steps 1–3 (`../DECISIONS.md` 19:57Z). The plan allows that fallback only when `/dev/kvm` is missing. So no real case
   ran on an x86 4.18 or 5.15 kernel at any build. E2/E4 at NEW3 reuse NEW2's real cases, and aarch64 E2 filled 24 of
   28 slots.
2. **ENOSYS fallbacks on a real kernel** (§4.6). Only clone3's fallback ran on a real old kernel. RHEL 8.10's 4.18
   backports openat2 and faccessat2, so their fallbacks never ran on a real kernel. A supported image without those
   backports would close this, for example Ubuntu 20.04 GA (5.4) or Debian 10 (4.19).
3. **Identity residuals are inflated.** `DIFF.md` §3 normalises step by step, so a row survives whenever its collapsed
   form exists in both sets. Its row lists, and the row categories built from them, are capped at 80 rows per
   direction; the counts, including "NEW2-only rows main also has", are not capped. Normalised in one step, 36 of
   the 73 residual cases become identical (`VERDICT-CHECK.md` counted 33 with its own pass).
4. **Single-run probes.** The Gate B suite runs each probe once, with 3 repeats only after a non-pass.
   `boehm-gc-altstack` passed every single run; it took 300-run repeats to find B9 (4.0–7.7% in containers). Rare
   failures in other probes would stay hidden the same way.
5. **#1117's lend path at scale.** The `blocksig-threads` probes don't trigger the lend (criterion 10). Only
   `spawnstk lend 64` measured it. B9's inferred silent variant (heap corruption instead of a crash) was never probed
   either.
6. **Timing.** x86 timed 47 of about 69 planned cases at NEW2 (37 of round 1's 59) and reran only 15 at NEW3; the rest
   of the NEW3 figure is an estimate. The aarch64 NEW3 run had no NEW1 mode, so D4's NEW2/NEW1 check on Go-heavy cases
   was measured on x86 only.
7. **Gate A at NEW3.** No A6 table on x86 (the x86 cell uses §4.2 probes, which have no `pidof` or `killall` by path
   rows). A3 had 3 runs with no NEW1 or main run.
8. **Differential scope.** It covers 334 of the sweep's 2,779 cases (12%), as §2's short check; criteria 3 and 5 at
   NEW3 rest on that sample plus the NEW2 sweep.
9. **Environment versions at NEW3.** §N6 describes NEW2's instances. At NEW3, E1 and E3 aarch64 ran on GitHub's
   `ubuntu-24.04-arm` (Docker 28.0.4, kernel 7.0.0-1020-azure); image digests are only in the raw `runner.txt` files.

### H8. Open items for the supervisor (NEW3)

1. **B9:** take the fix-or-accept question to the user with the scope in §H2; accepting it means accepting D4 again
   without its proviso.
2. **B10:** a #1117 fix, then the re-check in "What would flip the verdict".
3. **`execstack` tunable:** a fix, or the user's acceptance as a fifth criterion-2 exception.
4. **F3:** the user's acceptance (cosmetic) or a fix, for criterion 6.
5. **§4.5:** confirm vp-in-vp as the nested-tracker check; take the long-repo-root limit to the user (vp's, not the
   backend's).
6. **Criterion 1:** Test (musl) green at the head under test; A3 at 6/6, or log the call that 3 runs suffice.
7. **Coverage gaps** (§H7), mainly real cases on x86 E2/E4 and the openat2/faccessat2 fallbacks on a real kernel.
8. **Teardown** (§N12): the only placeholder left.
9. The NEW2-era open items are in §N13 below, with their status.


## NEW2 (original round-2 build)

This part is the first draft of ~01:10Z against **NEW2** `03fbfbff`, with the sweep placeholders filled from the
final `results/sweep/SWEEP.md` (03:15Z). Its provisional verdict was NOT READY because of B8, which NEW3 fixes. B9,
found later, is in NEW2 too (x86 14/300, arm64 13/300), so NEW2 would also fail criterion 6. Section numbers carry an
N prefix to keep them apart from the NEW3 sections above.

### N1. §10 release criteria on NEW2

| # | Criterion | Verdict on NEW2 | Numbers | Source |
|---|---|---|---|---|
| 1 | Gate A on both architectures | **PASS** | A1–A4, A6–A13 pass on every machine where they ran (table §N2); A5 PASS from the sweep: 28 PASS, discordkit c3 = drift, boardsesh c1 and mdx-marimo c2 covered by arm (PASS), dify c6 VM OOM (PASS on arm), noxaur/finite gone | `results/vm-gateA/summary.md`, `results/cs-gateA/summary.md`, `results/integ/summary.md`, `results/A13-ci.md`, `results/sweep/SWEEP.md` §7 |
| 2 | No BREAK/CRASH_SIG caused by NEW2 (except K1, 32-bit, noexec, setuid/NNP) | **FAIL** | B8: aarch64 musl release, popen / posix_spawn(fa, NULL) from a non-initial thread → child SIGSEGV 20/20 (NEW2, NEW1, preview vp); fixed in NEW3. Found later: B9 (`boehm-gc-altstack`, NEW2 14/300 x86, 13/300 arm64). B7 (ETXTBSY): `etxtbsy spawn 4` 30/300 (VM) and 41/300 (x86), and it failed vite-plus CI on the NEW2 pin; first not counted because `vp run` measured 0/1,500 (F2), but criterion 2 says "anywhere", so it counts. `execstack` tunable exit 127 (VM, glibc 2.43), as on NEW3. Sweep: PASS, every NEW2 BREAK/CRASH_SIG is an excluded class identical under NEW1 (S1, K1, i386) or drift | `results/musl-stack/summary.md`, `findings/envs-ctr-musl-debug-envp.md`, `results/sweep/SWEEP.md` §3.2 |
| 3 | No round-1 PASS that fails under NEW2 and passes under NEW1 | **PASS** | 5 FIX_REGRESSION cases (squircle, discordkit, vinext, threadlines FLAKY; trpc-nuxt MAPS), each rerun alone 5–10 times in every mode: 0 NEW2 failures, no growth (repo race, drift, 2 timing flakes, M1 bimodality) | `results/sweep/SWEEP.md` §3.1 |
| 4 | NEW1 = NEW2 access sets on 100 cases, apart from #1113 paths | **PASS** | seed 20261213: 88/100 identical after normalisation; 12 residuals all run state or nondeterminism; no #1113 paths in the sample | `results/sweep/SWEEP.md` §4 |
| 5 | Every MISS explained | **PASS** | MISS_MATCHED 15 (round-1 groups), MISS_NEW 48 and MISS_CANDIDATE 27, all grouped; new group R2-O1 (harness order) confirmed by an order test | `results/sweep/SWEEP.md` §3.4 |
| 6 | §4 probes pass, or the difference is one D4 accepted | **FAIL** | First judged "FAIL on the letter (cosmetic)" for F3 (fexecve `comm` before 6.14, E2/E4). B9, found later in NEW2 too, breaks D4's condition. The §4.5 rules aren't met, as on NEW3 (nested-tracker substitution unconfirmed, no cache hit under a ~1 KB repo root). Otherwise: §4.1 3 D4 rows, §4.2 16/16 on kernels ≥ 6.14, §4.4 12/12, §4.6 PASS apart from KNOWN gaps and harness artefacts | §N3 below; `findings/E2E4-fexecve-comm-pre614.md`, `findings/B9-boehm-runtime-altstack-triage.md` |
| 7 | §4.3: no corpus repo depends on D1's residual | **PASS** | 332/335 repos scanned, 831 hits in 79 repos, `depends_on_d1_residual` empty; sweep: 78 flagged repos, 801 cases, no BREAK/FLAKY tied to a process lookup; palot c2 FIXED | `results/scans/proc-scan.md`, `results/sweep/SWEEP.md` §5 |
| 8 | E1–E5: no NEW2 BREAK/CRASH_SIG; `PR_SET_MM_MAP` works or degrades cleanly | **FAIL** (B8 in E1 aarch64; B9 in E3) | E1 aarch64 real cases 26 PASS / 7 ENV / 0 BREAK, but B8 reproduces there in release; E1 x86 26/26; E2 24/28 slots PASS (3 unfilled, 1 n/a); E3 25+25 PASS; E4 28/28; E5 Gate B identical to the VM, B8 reproduced on N2. `PR_SET_MM_MAP` = 0 on 4.18 (4K and 64K pages), 5.15, containerd and Docker default profiles | §N6 below |
| 9 | Overhead: geomean NEW2/main ≤ 1.10, no case > 1.25, each arch | **PASS** | x86-64: 47 cases, geomean 1.021, max 1.190; aarch64 (derived from the NEW3 run's per-case medians, which include NEW2 and main): NEW2/main ≈ 1.014, max 1.243 in the lanes (BlockNote c2-lint), 1.224 solo | `results/timing/x86-64/report.md`, `results/timing/aarch64/report.md` |
| 10 | No MAPS growth, incl. churn and fork probes | **PASS** | churn peak 43 / 40 / 49 vs bounds 228 / 228 / 240 (VM / N2 / EPYC); fork500 136 / 189 / 172 vs bounds 303 / 365 / 356; 500-spawn loops flat in E1–E4. Sweep: every NEW2 MAPS case rerun or matched (ethercalc M6, trpc-nuxt M1, erd-editor M7, M4, M2); untracked spans the same range | `results/gateB/*/summary.md`, `results/sweep/SWEEP.md` §3.2 |
| 11 | P4 on every published Linux target | **PASS** | valid repos arm64-gnu 152, x64-gnu 150, arm64-musl 142, x64-musl 142; 0 false hits; every false miss explained; 0 tracking incomplete | `results/p4/summary.md` |
| 12 | ≥ 30 passing repos per arch in the sweep | **PASS** | aarch64 163 (union of VM 127 and arm Actions 163), x86-64 289; 1,095 aarch64 and 1,066 x86 PASS cases | `results/sweep/SWEEP.md` §6 |

### N2. Gate A

"aarch64" = VM `rwo` (Ubuntu 26.04, kernel 7.0.0-48, glibc 2.43) unless noted. "x86-64" = codespace (Ubuntu 24.04,
kernel 6.8.0-1070-azure, glibc 2.39, AMD EPYC) unless noted.

| Item | aarch64 | x86-64 | Verdict |
|---|---|---|---|
| A1 B6 C repro | NEW2 `ok` 3/3; NEW1 SIGSEGV 3/3; untracked, main, pr13 ok | NEW2 `ok` 3/3; NEW1 SIGSEGV 3/3 | PASS |
| A2 fspy suites + vt_bin e2e with ignored tests | fspy* 259 pass / 1 fail (`echo_matches_kernel_exec`: uutils `/bin/echo` refuses a mismatched `/proc/self/exe`; fails at NEW1 too); elf loader release 11/1 (same test); e2e 318/0, both new e2e cases ok | CI (A13) | PASS |
| A3 boardsesh c1-typecheck, 6 runs | not in the plan for the VM; VM sweep run hit SKIPPED_DISK, rerun dropped (PASS on arm Actions); E4 PASS on 12 GiB | NEW2 6/6 rc 0 (round 1: 0/4); untracked 2/2, main 1/1; NEW1 reference SIGSEGV 2/3 (trigger live) | PASS |
| A4 B6 real tools | Jest Next 16.4.6 and 15.5.29: NEW2 ok 20/20 each, NEW1 SIGSEGV 3/3 each; `next build` + 12 s page: NEW2 3/3, NEW1 SIGSEGV | same counts | PASS |
| A5 round-1 Next 16 cases + B6-flagged cases | 28 PASS; discordkit c3-e2e = drift (untracked_r fails too, isolated triage 0/8); boardsesh c1 and mdx-marimo c2 SKIPPED_DISK on the VM, PASS on arm (VM reruns dropped); dify c6 VM OOM untracked, PASS on arm; noxaur/finite gone | same | PASS (`results/sweep/SWEEP.md` §7) |
| A6 B4 checks table | traced-observer rows = untracked (exe, comm, pgrep, pidof, killall, palot scan, `process.title`, no `FSPY_LAUNCH`, sibling-exe exec, ps-list 9); untracked observer's exe = launcher (D1) | same; per-PR attribution as on the VM | PASS |
| A7 palot c2-test, 3 runs | – | NEW2 3/3 rc 0, linux-install-lifecycle 12/12 (round 1: 0/3); needed umask 022 and an ACL-free `/tmp/opencode` (environment, every mode) | PASS |
| A8 K1 Landlock | fspy-cli: KNOWN in the probe suite; as a `vp run` task: fails, exit 1, ~86 ms, not cached | fspy-cli: `execv: Permission denied`, immediate; `vp run` task on x64 gnu/musl and arm64 gnu Actions: same as aarch64 | PASS |
| A9 fixes D, A + #1104, B; Chromium sandbox | all rows as NEW1/untracked (owntrap, Firefox, Chromium + headless shell with the sandbox on, TSYNC → EINVAL by design, dotnet, PyInstaller, AppImage, `/proc/self/exe`, ELOOP, comm, vfork maps flat over 500 spawns); main fails Chromium (preload `ESRCH` panic) | same; Chrome 160 + headless shell sandboxed under NEW2 | PASS |
| A10 preview `vp run`, miss then hit | arm64 gnu (VM), arm64 musl (VM container): miss → cached → hit, no tracking-incomplete text | x64 gnu, x64 musl (Actions); 2nd arm64 gnu machine (ubuntu-24.04-arm) | PASS |
| A11 B2 i386 | – | NEW2 ENOEXEC / 126, main SIGSYS / 159 (unchanged) | PASS |
| A12 noexec TMPDIR | fspy-cli: rc 1 at once, `Permission denied (os error 13)`; vp: fails, not cached, then exec TMPDIR misses and hits | same (codespace used its stock noexec `/dev/shm`); vp on x64 gnu/musl and arm64 gnu Actions: same | PASS |
| A13 stack CI at NEW2 | run 48993210781 attempt 2: Test (linux-gnu), Test (musl) incl. `--ignored`, Benchmark, Clippy green; every other platform green after the known Windows x64 Firefox flake rerun | – | PASS |

Observations from Gate A, not failures:
- `readlinkat(open("/proc/self/exe", O_PATH|O_NOFOLLOW), "")` returns the launcher under NEW2 and NEW1 (fix-D gap, F4 in §N10).
- An unwritable TMPDIR makes fspy-cli panic in every build, main included (F5 in §N10).
- main can't run Chromium's sandbox (A9), so NEW2 is better than main there.

### N3. Gate B probes (§4)

Suite: `probes/` (`probes/README.md`); 209–354 s per machine for the full suite. Machines: **VM** `rwo` (aarch64, 7.0,
glibc 2.43); **N2** GitHub `ubuntu-24.04-arm` (Neoverse-N2, SVE2 at 128-bit VL, AT_MINSIGSTKSZ 4720, 7.0.0-1020-azure);
**EPYC** GitHub `ubuntu-24.04` (AMD EPYC 7763, no AVX-512, AT_MINSIGSTKSZ 1776, 7.0.0-1020-azure). Environment runs are
in §N6. Every non-pass mode was repeated 3 more times; none was flaky.

#### N3.1 §4.1 sigaltstack virtualization (NEW2)

| Probe | VM | N2 | EPYC | E1 a64 / x86 | E2 | E3 | E4 |
|---|---|---|---|---|---|---|---|
| rust-overflow-main / -thread | PASS | PASS | PASS | PASS (musl main-thread untracked has no message: BASE-BAD, NEW2 = untracked) | PASS | PASS | PASS |
| go-preempt, esbuild-bundle, tsgo-typecheck | PASS | PASS | PASS | PASS | PASS (main fails: static exec EINVAL) | PASS | PASS |
| asan-clean / asan-overflow | PASS | PASS | PASS | SKIP / PASS | PASS | PASS | PASS |
| altstack-churn (20,000 threads) | D4 (0/20000 handlers on the registered stack); maps 43 vs bound 228 | D4; 40 vs 228 | D4; 49 vs 240 | D4 | D4 | D4 | D4 |
| altstack-race64 (5 runs) | PASS 5/5 | PASS | PASS | PASS | PASS | PASS | PASS |
| fork500 | PASS; maps 136 vs bound 303 | PASS; 189 vs 365 | PASS; 172 vs 356 | PASS | PASS | PASS | PASS |
| vfork-sigaltstack | D4 (parent's next query = B, untracked A) | D4 | D4 | D4 | D4 | D4 | D4 |
| nested-autodisarm | D4 (`sp_in_registered=0`; flags as untracked) | D4 | D4 | D4 | D4 | D4 | D4 |
| boehm-gc-altstack | PASS (1 run) | PASS | PASS | PASS / PASS | PASS | PASS | PASS (1 run each; 300-run repeats later crashed NEW2 13–14/300: B9) |
| dotnet-hello | SKIP (no SDK on the VM) | PASS | PASS | SKIP | SKIP | SKIP | SKIP |

NEW1 fails altstack-churn and altstack-race64 (SIGSEGV, B6) and nested-autodisarm on every glibc ≥ 2.35 machine; pr13
fixes all three. On glibc 2.28 (E2), NEW1 fails only nested-autodisarm because glibc's thread exit makes no trapped
call there; the B6b variant (`results/envs/scripts/B6b-freed-altstack-trap.c`) shows NEW1 SIGSEGV and NEW2 ok on 4.18.

#### N3.2 §4.2 /proc identity (NEW2)

| Probe | VM | N2 | EPYC | E1 | E2 (4.18) | E3 | E4 (5.15) |
|---|---|---|---|---|---|---|---|
| ident-names dynamic, static, shebang, longname | PASS | PASS | PASS | PASS | PASS | PASS | PASS |
| ident-names-fexecve | PASS (kernel 7.0 names it after the file) | PASS | PASS | PASS | **FAIL** (cosmetic: NEW2 `fexec-target`, kernel `3`) | PASS | **FAIL** (same) |
| ident-cmdline-title, -rewrite, ident-environ | PASS | PASS | PASS | PASS | PASS | PASS | PASS |
| ident-auxv-startstack | PASS | PASS | PASS | PASS | PASS | PASS | PASS |
| ident-mm-denied (PR_SET_MM → EPERM) | PASS: program runs, comm fixed; traced observer sees exe = launcher, original argv, `FSPY_LAUNCH` in environ (designed degraded path) | PASS | PASS | PASS | PASS | PASS | PASS |
| ident-exe-race | PASS: launcher seen before first output in 191/200, max 360 µs, mean 114 µs, 0 after | PASS: 192/200, max 1445 µs | PASS: 191/200, max 1751 µs | PASS | PASS | PASS | PASS |
| ident-exe-others (untraced, exited, zombie) | PASS | PASS | PASS | PASS | PASS | PASS | PASS |
| ident-node-pslist | PASS | PASS | PASS | PASS (ps-list N/A on BusyBox `ps`, every mode) | PASS | PASS | PASS |
| ident-gdb-attach | PASS (gdb can't read SVE registers here, untracked too) | PASS; outside gdb sees the launcher, no symbols (D1) | PASS; same | PASS | PASS | PASS | PASS |
| ident-odd-paths, ident-nest20 | PASS (sets = NEW1) | PASS | PASS | PASS | PASS | PASS after masking `pipe:[inode]` | PASS after masking `pipe:[inode]` (aarch64 and x86 KVM) |

`ident-names-fexecve` before 6.14: the same on aarch64 and x86-64 KVM guests of E2 and E4, 4/4 each, and with the
minimal repro twice per kernel. Exit status, exe and accesses are right.

#### N3.3 §4.4 signals to a traced tree (D5)

12/12 PASS on VM, N2, EPYC, E1 (both arches), E2, E3 and E4: Node with workers, a Go tool and a three-stage `sh`
pipeline, each × SIGINT to the group, SIGTERM to the root, SIGKILL to one child, SIGSTOP/SIGCONT. Every case had the
same top status, the same output files and 0 tagged processes left, in every mode.

#### N3.4 §4.6 mechanism matrix (NEW2)

| Group | VM | N2 | EPYC | E1 | E2 | E3 | E4 |
|---|---|---|---|---|---|---|---|
| binaries (dyn/static, PIE/non-PIE, musl, `#!`, relative, execveat, fexecve, symlinked interp) | PASS | PASS | PASS | PASS (musl-gcc rows SKIP: plain cc is musl) | PASS; static-pie, musl SKIP | PASS; musl SKIP | PASS |
| process creation (posix_spawn, vfork, fork+exec, clone3, Rust Command, Node child_process + workers) | PASS | PASS | PASS | PASS | PASS (clone3 ENOSYS → fallback) | PASS (profile clone3 ENOSYS) | PASS |
| runtimes (Go esbuild, Bun, Python) | PASS | PASS | PASS | PASS | PASS (Bun SKIP on x86 guest) | PASS | PASS (Bun SKIP on x86 guest) |
| nested seccomp (own filter ± TSYNC; Chromium sandbox) | PASS | PASS | own filter PASS; Chromium harness FAIL = false positive | PASS; Chromium SKIP | PASS; x86 guest Chromium strace artefact | PASS; Chromium sandbox can't start in the container (every mode) | PASS; aarch64 Chromium strace artefact; x86 n/a (libatk missing) |
| heavy fs (git status/clone, pnpm/yarn install) | PASS | PASS | PASS | PASS | PASS | PASS | PASS |
| ENOSYS paths | clone3 ENOSYS by NEW2 design; kernel has all | same | same | openat2, faccessat2 OK, clone3 ENOSYS (profile) | clone3, pidfd_open ENOSYS; openat2 and faccessat2 backported, so those fallbacks were not exercised | clone3 ENOSYS (profile) | all present |
| known gaps | K1, noexec KNOWN | K1, noexec KNOWN | K1, noexec, i386 (D3), int 0x80 KNOWN | K1, noexec KNOWN | noexec KNOWN; no Landlock | K1, noexec KNOWN | K1, noexec KNOWN |

Strace comparison: on VM, N2 and EPYC, every NEW2 item has 0 strace-seen paths missing from the CSV, except EPYC's
Chromium row. That row is a harness false positive: three `stat`s of `mime.cache` that Chromium's own filter refuses
with EPERM and that happen only when strace slows Chromium down (strace 8/10, fspy without strace 0/33, fspy under
strace records them 4/4; `findings/gateB-x86-chromium-mime-eperm.md`).

#### N3.5 §4.3 static scans

- **B6 scan** (`results/scans/b6-scan.md`, Actions run 48999326584, 332/335 repos; 3 repos now 404):
  - One flagged repo, boardsesh/boardsesh (`swcPlugins` + `@swc-contrib/plugin-graphql-codegen-client-preset`).
  - No `.swcrc` plugins and no Jest `workerThreads: true`.
  - A5 list: 34 Next-16 cases on 27 repo-machine pairs where the Next CLI loaded `@next/swc`. Round 1's 39/30 can't
    be reproduced; the broad count, any Next 16 JS, is 76/39.
- **Process-lookup scan** (`results/scans/proc-scan.md`): 831 hits in 79 repos:

  | Class | Hits | Repos |
  |---|---|---|
  | inside_tree | 257 | 43 |
  | outside_tree | 119 | 34 |
  | self | 55 | 18 |
  | remote | 43 | 18 |
  | not_a_lookup | 224 | 27 |
  | doc_mention | 133 | 38 |

  - No hit depends on D1's residual in a round-1 case.
  - The one inside-tree exe lookup that executes the path it reads is AReaL-Harness `host-cleanup.cjs`. #1113 fixes
    it, and its cases are kept in the sweep.

#### N3.6 §4.5 integration with `vp run` (preview vs released 1.10.0)

| Check | Machines | Result |
|---|---|---|
| Cold-start race, 8 × `vp run`, empty TMPDIR | VM arm64 gnu (20 + 200 iterations), VM arm64 musl, Actions x64 gnu, x64 musl, arm64 gnu | 0 failures in 2,400 runs; always exactly one launcher. PASS |
| Nested: fspy-cli under `vp run` | VM, Actions x64 gnu, arm64 gnu | refused by design (`already tracked by an outer fspy session`, same on main); replaced by vp-in-vp |
| Nested: vp in vp (NEW2⊃NEW2, NEW2⊃main, main⊃NEW2), `vp run --dry-run` in a task | same | outer miss → hit → miss after an inner input change; inner `NotUpdated(NestedTracking)`; outer inputs identical across combinations and equal to fspy-cli NEW2 alone. PASS |
| Seccomp unavailable (filter denies `seccomp()` and `prctl(PR_SET_SECCOMP)`) | all five | task runs, `NotUpdated(TrackingIncomplete)`, next run not a hit; without the filter miss then hit. PASS |
| Long and odd paths (spaces + non-ASCII, non-UTF-8 repo path and file name, 3,814-byte accessed path) | VM, Actions x64 gnu, arm64 gnu | miss → hit; NEW1 = NEW2 fspy-cli. PASS for the backend, with two vp gaps that main shares (non-UTF-8 file names left out of inputs; a ~1 KB repo root fails with `unable to open database file`, which misses the plan's "cache hit on rerun", criterion 6) |
| B7 (ETXTBSY) at vp level, 3 graphs × 100, fresh TMPDIR each | all five | NEW2 0/1,500, main 0/1,500 |

Message when seccomp is unavailable (verbatim, VM): `→ Not cached: automatic file tracking couldn't record everything
this task did: could not install seccomp filter for `…/node-v24/bin/node`: Operation not permitted (os error 1).
Configure `input` and `output` manually to enable caching.`

Source: `results/integ/4.5-integration.md`, `results/integ/B7.md`.

### N4. Round-1 comparison (§5 sweep)

Final analysis: `results/sweep/SWEEP.md` (03:15Z; waves 1 and 2, the VM's trimmed queue, triage runs). Every changed
case is explained there case by case; this is the summary.

**Coverage** (queue entries):

| Machine | Entries | Done | Setup failed | Trimmed (arm-only on aarch64) |
|---|---|---|---|---|
| VM `rwo` (lanes v1, v2) | 209 | 149 | 0 | 60 |
| Actions arm64 (Neoverse-N2), runs 49002076746 + 49036683993 | 189 | 173 | 16 | 0 |
| Actions x86-64, runs 49002089329 + 49036674742 | 355 | 324 | 31 | 0 |

**Per case against round 1** (most severe tag per case):

| Machine | Cases | Same | FIX_REGRESSION | DRIFT | ENV_FAIL_NEW | MISS_NEW | MISS_CANDIDATE | MISS_MATCHED | FIXED | NEW_COVERAGE | MAIN_FAIL_NEW | MAIN_FAIL_GONE | NOT_RUN |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| VM | 640 | 592 | 1 | 1 | 8 | 9 | 0 | 1 | 7 | 0 | 7 | 1 | 13 |
| arm | 771 | 702 | 2 | 1 | 2 | 16 | 10 | 5 | 6 | 16 | 6 | 2 | 3 |
| x86 | 1368 | 1247 | 2 | 3 | 13 | 23 | 17 | 9 | 5 | 27 | 10 | 0 | 12 |

- **FIX_REGRESSION (5), none NEW2's:** klink-ing/squircle c1 (repo race), discordkit c3-e2e (drift), cloudflare/vinext
  c4 and Threadlines/threadlines c6 (timing flakes, 0 failures in 30 and 15 isolated runs), wobsoriano/trpc-nuxt c2
  (MAPS, round-1 M1 bimodality; 10 reruns).
- **BREAK/CRASH_SIG under NEW2:** all excluded classes, identical under NEW1: S1 sudo under NO_NEW_PRIVS (fetchlet c6 on
  three machines, myslides c5 on two, zintl c2), K1 (eta c4/c5), D3 i386 (asm-editor c5, whose CRASH_SIG is expected
  test output). Moltenship/time c2-a11y is round 1's B3, a Vitest results-cache file-order artefact
  (`findings/moltenship-overlap-hover.md`). ItsWendell/palot c2 and boardsesh c1 are FIXED (B4, B6).
- **MAPS:** ethercalc c3 (M6), trpc-nuxt (M1), erd-editor c6 (M7, Chrome renderers), boilerplate_solidjs and relayit
  (M4), AReaL (M2): sampling noise, untracked spans the same range.
- **MISS:** MISS_MATCHED 15, MISS_NEW 48, MISS_CANDIDATE 27, all grouped. A MISS row is one main recorded and neither
  NEW1 nor NEW2 did, so none comes from a NEW1-to-NEW2 change. Groups: R2-O1 (new: main is now the second run and does
  the leftover work), G13+ (random names), STATE (per-run tool state), G2/G7/G9/G10-like (nondeterministic resolver
  probes), RUN-DEP (work only one run did), DRIFT-NET (GitHub API rate limit).
- **Other class changes:** MAIN_FAIL_NEW/GONE are main-only (main's `Invalid argument (os error 22)` spawn failure);
  NEW_COVERAGE cases had no tracked round-1 result; FIXED cases are round-1 flakes gone in both builds.
- **Drift list (28 entries, `results/sweep/SWEEP.md` §3.5):** untracked failed too, for causes outside fspy: rolldown
  panic (braintrust, VM), missing vite-plus native binding (forge, VM), VM OOM (dify c6), Cloudflare API (tedix c3),
  jsdom teardown (kaneo c2, VM; halo c4, VM), Node 26 ABI without a uWebSockets binary (silkpulse~node26, VM and x86),
  concurrent builds on one output dir (Moondark c2, etf~node26), Vitest file order (Moltenship c2 on x86 and arm),
  missing build output (stet c6), repo gone (noxaur/finite), missing wasm std (media-processors c1/c5/c6), failing
  browser tests (unworklet c6), missing glib-2.0 (capubridge c6, arm), GitHub API rate limits (mangowm c3 on arm;
  solyx c3 and c5 on x86), Playwright webServer timeout (discordkit c3), marimohub c2 (arm, untracked_r fails too),
  pondorasti~node26 install (VM and x86), auth-service hook timeouts (herkules c3), erd-editor c6 (round-1 ENV_FAIL,
  now covered).
- **Not run (28 cases):** boardsesh c1–c6 and mdx-marimo c2–c5 on the VM (SKIPPED_DISK; arm ran them), marimohub
  c4–c6 on all three machines, justus c2–c3, palot c3–c6 and cascivo c6 on x86 (SKIPPED_BUDGET), OpenScene c1 and
  exscalibur c1 on x86 (HARNESS_ERROR).

### N5. NEW1 vs NEW2 access-set identity

From `results/sweep/SWEEP.md` §4 and `results/sweep/identity.json`:
- **Sample:** 100 cases drawn with seed 20261213 from 1,528 eligible first-wave cases (arm 28, VM 20, x86 52), both
  builds back to back in the same lane.
- **Result:** exact 21; 88 identical after normalisation (per-run names, hex/random-token collapse) and round 1's
  same-build noise. The 12 residuals are run state or nondeterminism: Vite SSR temp files, mkdtemp fixtures,
  lazily loaded optional packages, JVM hsperfdata, wrangler logs, turbopack cache, a nested vp cache replay
  (d4research c6), a tsgo case-sensitivity probe, npm `_cacache` dirs.
- **#1113 paths:** none in the sample; fspy drops `/proc/<pid>/...` rows by design.
- **PASS.** No path NEW2 consistently fails to record.
- **NEW3 vs NEW2** (`results/new3/DIFF.md` §3): all 318 compared cases where untracked, NEW2 and NEW3 exit 0 (x86 184,
  arm 134), back to back in the same lane: 41 exact, 245 identical after the same normalisation; 73 residuals, all
  temp names, cache/build state, accumulating logs, order-dependent work (R2-O1, nested vp cache) or nondeterministic
  probes (G7, G9/G10-like). No NEW3-only loss. PASS.

Supporting evidence outside the sweep:
- E1, E3 and E4 real cases: NEW1 and NEW2 unique-access counts are equal in most cases and within 0.65% in the rest.
  The one larger E1 difference, braintrust c1-build at 4.5%, is NEW2 reading 576 extra `js/dist/` files.
- §4.2 `ident-odd-paths` and `ident-nest20`: NEW2's sets equal NEW1's.

### N6. Environments (§6)

| Env | Where | Exact versions | Seccomp / LSM | Results (NEW2) |
|---|---|---|---|---|
| E1 musl, aarch64 | VM `rwo` (kernel 7.0.0-48-generic), rootless nerdctl v2.4.1 / containerd v2.4.1 / runc 1.5.2 | `node:24-alpine` = `sha256:0b019592717d952c939500c73f855a8441f7b6d0b9ad4b4cdcaf086c7de477c4`, `node:22-alpine` = `sha256:2dcba0c1231f6aeb65339ab6c76a46f4c1e5f697de5a48243abdcbf50edbc498`; Alpine 3.25.0, musl 1.2.6, BusyBox 1.38.0; Node 24.24.0 / 22.24.0; fspy-cli static-pie musl | containerd built-in default profile (`Seccomp: 2`, 1 filter, defaultAction ERRNO, 383 names): clone3 ENOSYS, unshare EPERM, clone with namespace flags EPERM | Step 1: 211/1/23 + 22/1 ignored (the two failures also fail at NEW1: a static-pie fixture issue and debug-only oxlint; the second is B8's precursor). Step 2: B6, A4 (Next 16 musl SWC) fixed, B4 = untracked, `PR_SET_MM_MAP` = 0. Probes: 0 FAIL. §4.6 PASS. Real cases: 33 run, **26 PASS, 7 ENV (musl gaps), 0 BREAK**; strace cross-check on 5 cases 98.3–99.94% (misses only random temp names). boardsesh DEFERRED_MEM on NEW2 (ran in the NEW3 re-check: PASS). **B8 reproduces here in release (FAIL; fixed in NEW3)** |
| E1 musl, x86-64 | Actions ubuntu-24.04 (7.0.0-1018-aws), Docker 28.0.4 rootful, containerd v2.4.2, runc 1.5.3 | same image digests; fspy-cli built in the container with CI's musl RUSTFLAGS | Docker default profile (`seccomp,profile=builtin`, AppArmor `docker-default`): clone3 ENOSYS, unshare EPERM | Step 1: 201/0/22 + 22/0 ignored (elf loader fixture can't link with Alpine 3.25 gcc). Probes PASS / D4 / KNOWN. 26 cases **26 PASS**; strace on 3 cases 99.78–99.94%. `PR_SET_MM_MAP` works. B8 margin +0.9..+3.1 KiB, 0/20. PASS |
| E2 RHEL 8, aarch64 | lima VM `r2-rocky8` (vz, 4 vCPU, 6 GiB, 50 GiB, no host mounts) | Rocky 8.10 GenericCloud `sha256:946b5b9845aa5e3ed98f1bc6ee9873201712a2aef01b87731aed16857e0ca13f`; kernel **4.18.0-553.197.1.el8.r2_4k** (Rocky's own SRPM rebuilt with 4 KiB pages; the stock 64K kernel can't boot on Apple silicon); cross-check on the genuine 64K `4.18.0-553.el8_10` under qemu TCG; glibc 2.28-251.el8_10.55 | no container filter (`Seccomp: 0`); SELinux enforcing; no Landlock. Probe: openat2, faccessat2 backported; clone3, pidfd_open ENOSYS | Step 1: 216/0 + 33/0 ignored (elf loader tests can't build: no `rcrt1.o` in EL8); 64K: 215/215 runnable. B6b fixed on 4K and 64K; B4 = untracked; **`PR_SET_MM_MAP` = 0 on 4K and 64K**. Probes §4.1 10 PASS + 3 D4, §4.2 15 PASS + fexecve, §4.4 12/12, §4.6 24 PASS + 1 KNOWN. A4 via Next 15.5.29 (Next 16's SWC needs glibc 2.29). Real cases: **24 of 28 slots PASS** (14 with MAIN_FAIL from main's static-exec EINVAL), 3 unfilled (no EL8-compatible replacement), boardsesh n/a. No BREAK/CRASH_SIG |
| E2 RHEL 8, x86-64 | KVM guest on Actions ubuntu-24.04 (EPYC 7763), 4 vCPU, ~12 GiB | Rocky 8.10 GenericCloud x86_64 `sha256:e56066c58606191e96184de9a9183a3af33c59bcbd8740d8b10ca054a7a89c14`, stock kernel 4.18.0-553.el8_10.x86_64, glibc 2.28 | SELinux enforcing; clone3/pidfd_open ENOSYS; no Landlock | Steps 1–3 only (plan option B). Tests 216/0 + 32 ignored. B6b fixed, B4 = untracked, `PR_SET_MM_MAP` = 0. §4.2 15 PASS + fexecve; §4.6 22 PASS, 2 KNOWN, Chromium strace artefact (main and NEW1 the same). Runs 49008208473, 49012799190 |
| E3 default profile, aarch64 | VM `rwo` (7.0.0-48), rootless nerdctl v2.4.1 | `node:24-bookworm` = `sha256:2eff7bfe375e165896a9398f15ec98647a1882909c9fb31fca16dd3e1dfe3624`; Debian 12.15, glibc 2.36-9+deb12u15 | containerd built-in default (ARM+AARCH64, 14 rules / 383 names): **clone3 ENOSYS** (errnoRet 38), **unshare EPERM**, clone with namespace flags EPERM; prctl, seccomp, ptrace allowed | Probes 0 FAIL (pipe-inode rows masked). §4.6 PASS; Chromium sandbox can't start in any mode. 26 cases **25 PASS, 1 ENV** (squircle: WebKit libraries), **0 true misses vs main**. `PR_SET_MM_MAP` = 0. Fedora SELinux VM skipped (not cheap) |
| E3 default profile, x86-64 | Actions ubuntu-24.04 (7.0.0-1018-aws), Docker 28.0.4 | same digest | Docker default profile; same clone3 / unshare results | Step 1: 227/0/33, elf 11/11, ignored 32/1 (`exe_link_needs_procfs` needs unshare, which the profile refuses). Probes PASS. 25 cases **25 PASS**, classes = soak 25/25, 0 true misses vs main. `PR_SET_MM_MAP` = 0 |
| E4 Ubuntu 22.04 GA 5.15, aarch64 | lima VM `r2-u2204` (vz, 4 vCPU, 6 then 12 GiB, 50 GiB, no host mounts) | `ubuntu-22.04-server-cloudimg-arm64.img` release-20261109 `sha256:e429865ad84a083a84fdbd51bf6fd6e4174bbb1610ba0d72ca01014c656d45bc`; kernel 5.15.0-203-generic; glibc 2.35-0ubuntu3.15 | no container filter; AppArmor; Landlock ABI 1; all ENOSYS-probe calls present | Step 1: 227/0/33, release elf 11/0, ignored 33/0. B6/B6b fixed, B4 = untracked, `PR_SET_MM_MAP` = 0. Probes §4.1 10 + 3 D4; §4.2 13 PASS + fexecve + 2 pipe-inode artefacts; §4.6 26 PASS, 2 KNOWN, Chromium strace artefact. A4 Next 16.4.6 PASS. Real cases **28/28** (24 same classes, 3 with MISS explained as noise or not NEW2's, 1 replaced and PASS; boardsesh PASS on 12 GiB). No BREAK/CRASH_SIG |
| E4, x86-64 | KVM guest on Actions (Xeon Platinum 8370C) | `ubuntu-22.04-server-cloudimg-amd64.img` release-20261109 `sha256:77d19e53656f87c95f1f6c6be59c789083b3f77fa08f9d88011ee04085c61f87`; 5.15.0-203-generic; glibc 2.35 | AppArmor; Landlock ABI 1 | Steps 1–3. Tests 227/0 + 33 + 11. §4.2 13 PASS + fexecve + 2 pipe-inode artefacts; §4.6 26 PASS, 3 KNOWN; Chromium n/a (no libatk in the stock image) |
| E5 arm64 server hardware | GitHub `ubuntu-24.04-arm`: Neoverse-N2 r0p0, SVE/SVE2 at 128-bit VL, no SME, AT_MINSIGSTKSZ 4720, kernel 7.0.0-1020-azure, glibc 2.39 | – | runner default | Gate B suite: verdicts identical to the VM, plus dotnet-hello and Chromium PASS. §4.5 and A8/A10/A12 PASS. P4 arm64 gnu 152 / musl 142 valid. **B8 reproduced here** (musl). Sweep arm shard: 189 entries, 173 done, 771 cases, 163 passing repos, 603 PASS cases. A1 and A4 ran later on a Neoverse-V3 arm runner (LOG 01:19Z: A1 NEW2 `ok` 6/6, A4 15/15) and in the NEW3 re-check on N2 (A1 3/3, A4 10/10) |

`PR_SET_MM_MAP` (criterion 8): succeeds with the launcher's values on 4.18 (4K and 64K pages, aarch64 and x86-64),
5.15, 7.0, and under containerd's and Docker's default profiles. The degraded path (filter returns EPERM for
`PR_SET_MM`) was checked by `ident-mm-denied` everywhere: the program runs, comm is fixed, and `exe`, `cmdline` and
`environ` keep describing the launcher.

Environment-only failures found along the way, none caused by fspy:
- Native prebuilds needing glibc ≥ 2.29–2.35, or C++20, on EL8: workerd, tsrs, `@codemod.com/cli`, better-sqlite3,
  node-pty.
- musl gaps: tsrs, workerd and Playwright browsers have no musl builds.
- Pre-6.13 coarse file timestamps break a zod-compiler Vitest test untracked.
- Docker's profile blocks the userns-based tests and the Chromium sandbox.

### N7. Overhead (§7, criterion 9)

**x86-64 (codespace, AMD EPYC 7763, kernel 6.8, two lanes of one physical core each):**
- 47 cases: 37 of round 1's 59 plus 10 Go/thread cases. Every case had ≥ 3 usable rounds and every task exited 0.
- NEW2/main: geomean **1.021**, p90 1.101, max **1.190** (TypeCellOS/BlockNote c2-lint; NEW1 is the same there,
  NEW2/NEW1 0.996).
- NEW2/NEW1: geomean **1.000**, max 1.050. No case above 1.10, so there is nothing to investigate and nothing goes
  under D4.
- Go-heavy cases: NEW2/NEW1 0.958–1.003 for the 6 tsgo extras and 0.991–1.026 for round 1's tsgo cases.
- Short cases (< 5 s untracked, 3 cases): NEW2/main geomean 1.102, max 1.136.
- **PASS on x86-64.**

Source: `results/timing/x86-64/report.md`. 4 h 41 min of codespace time, 18:37–23:18Z.

**aarch64 (VM `rwo`, quiet, 66 cases, 09:03–13:54Z):** measured with main, NEW2 and NEW3 together
(`results/timing/aarch64/report.md`). The report gives NEW3 figures (§5 above: NEW3/main 1.016 with solo reruns,
max 1.208). NEW2/main, derived from its per-case medians: geomean ≈ 1.014 (1.015 without effect-cf c1), max 1.243
in the lanes (BlockNote c2-lint) and 1.224 solo. No case > 1.25. Round 1's aarch64 figure was 1.6% NEW/main.
**PASS on aarch64 (derived).**

### N8. P4 per target (§8, criterion 11)

| Target | Machine | Repos tried | Valid | Cacheable tasks (run 1) | Run-2 not hit (all explained) | Run-3 false hits | Run-4 misses (all explained) | Tracking incomplete |
|---|---|---|---|---|---|---|---|---|
| linux-arm64-gnu | Actions ubuntu-24.04-arm | 211 | **152** | 1041 | 127 | 0 (1 fresh-entry hit) | 68 | 0 |
| linux-arm64-gnu | VM `rwo` (2nd machine; round 1's 15) | 15 | 15 | 130 | 0 | 0 | 0 | 0 |
| linux-x64-gnu | Actions ubuntu-24.04 | 211 | **150** | 1031 | 105 | 0 (1 fresh-entry hit) | 49 | 0 |
| linux-arm64-musl | node:24-alpine on ubuntu-24.04-arm | 211 | **142** | 865 | 109 | 0 | 42 | 0 |
| linux-x64-musl | node:24-alpine on ubuntu-24.04 | 210 | **142** | 858 | 107 | 0 | 53 | 0 |

Notes:
- **Fresh-entry hit.** The only flagged hit (Koutaro-Hanabusa/myslides) is not a false hit. Two tasks share one cache
  key (same cwd and command), and the first stored a fresh entry after the edit. The VM recheck reproduced this twice
  (`results/p4/check-myslides/`).
- **Round 1's 15 VM repos** give the same result as in round 1.
- **No "Text file busy"** (B7) and no seccomp or tracking-incomplete text in any run output.
- **musl-only invalid repos** come from packages without musl builds: tsrs, workerd, `@opentui/core`, and the missing
  cargo toolchain.

**PASS on all four targets.** Source: `results/p4/summary.md`.

#### t3code cached test tasks (local cache)
- **What ran:** pingdotgg/t3code `7d136494` on the NEW2 preview (`vite-plus@0.0.0-commit.30d9196d…`, vite-task
  `03fbfbff`), local cache only (no remote URL, no credentials). Actions run 49057592064.
- **Scope:** t3code CI's `test:cached` invocation for apps/server, as 4 shards, plus every test under `packages/`.
  That is 1119 cached groups per target, one per test file, with explicit `input` including `{auto: true}`.
- **Four runs:** cold, unchanged, one test file edited, `packages/shared/src/usageMerge.ts` edited.

| target | run 1 miss | run 2 hit / miss | run 3 | run 4 misses = recorded readers | false hits | tracking incomplete |
|---|---|---|---|---|---|---|
| linux-x64-gnu | 1119 | 1051 / 68 | only the edited group, 5 of 5 lanes | 9 = 9 | 0 | 0 |
| linux-arm64-gnu | 1119 (1 flaky failure) | 1049 / 70 | only the edited group, 5 of 5 lanes | 9 = 9 | 0 | 0 |

- **Run-2 misses:** all are `apps/server/tmp` *added*. A sibling test (`AcpSessionRuntime.processTree.test.ts`)
  creates that folder in run 1, so these are correct.
- **Run-4 hits the static import graph flags:** 9 tests, through a lazy `import("../server.ts")` that never runs, or
  a `vi.mock` stub. An independent strace of plain `vp test run` shows they never touch the file (positive control
  opens it).

**PASS on both targets.** Source: `results/p4/t3code-cached.md`.

### N9. §1 decisions: checks

| # | Decision | What the round checked | Result |
|---|---|---|---|
| D1 | Accept: untracked observers see the launcher as `/proc/<pid>/exe` | §4.3 scan; the untracked-observer rows of A6 and §4.2 | ✔ No corpus repo depends on the residual (§N3.5). Residual seen as expected on every machine: exe = launcher, comm and cmdline correct, `pidof`/`killall` by path miss; gdb attached from outside sees the launcher and has no symbols (N2, EPYC). |
| D2 | K1 ships fail-closed; better message is a follow-up | A8 | ✔ The task fails in 50–90 ms with exit 1, no hang or crash, nothing cached (run 2: "no previous cache entry found"); 5 machines, gnu and musl. main runs it untracked and caches it. Message below. |
| D3 | 32-bit: accept, same as main | A11; §4.6 m-i386 / m-int80 | ✔ i386 exec ENOEXEC / 126 under NEW2 (main SIGSYS / 159); `int 0x80` open from a 64-bit process runs but isn't traced (main kills it); asm-editor c5 BREAK as in round 1. |
| D4 | #1106's listed limits accepted unless a probe or real case fails because of them | §4.1 probes; Go-heavy timing | ✔ at first: on every machine the three D4 rows show only the listed behaviour: handlers on the runtime's stack (churn 0/20000 on the registered stack), the vfork child's `sigaltstack` changing the parent's record, SS_AUTODISARM nesting. Boehm GC and .NET as untracked. Go cases NEW2/NEW1 ≤ 1.026 on x86-64; aarch64 Go group NEW3/NEW2 0.986, NEW3/main 0.989. B8 is not one of D4's limits (it is the SIGSYS frame's placement in a vfork child of a thread without an altstack, present before #1106). **Later reversed:** ≥ 300-run repeats showed `boehm-gc-altstack` crashing NEW2 and NEW3 (B9), so D4's condition fails; ✘ (see the NEW3 verdict) |
| D5 | Include the backend's side of signals | §4.4 | ✔ 12/12 on 7 environments, 0 leftovers. |
| D6 | noexec temp dir ships as is (fails); fallback is a follow-up | A12 | ✔ fspy-cli and preview `vp` fail at once (vp in 84 ms) with an error, nothing cached even after an input change; an exec-allowed TMPDIR then misses and the next run hits; 5 machines for vp, both arches for fspy-cli. The launcher file is still written to the noexec mount (mode 0755, 125,144 bytes). Message below. |

**A8 message, D2 follow-up** (preview `vp run`, identical on gnu and musl, `vp run` exit 1):
```
$ /…/landlock-exec /usr:/lib:/etc:/bin -- /bin/echo hello
execv: Permission denied

  [1] tiny#build: $ /…/landlock-exec /usr:/lib:/etc:/bin -- /bin/echo hello ✗ (exit code: 1)
      → Cache miss: no previous cache entry found
```
The only text is the program's own `perror`. Nothing names fspy's launcher or Landlock. fspy-cli shows the same
`execv: Permission denied` (child exit 1).

**A12 message, D6 follow-up** (preview `vp run`, identical on gnu and musl, `vp run` exit 1):
```
$ node build.mjs
✗ Failed to spawn process: underlying os error: Permission denied (os error 13)

  [1] tiny#build: $ node build.mjs
      → Cache miss: no previous cache entry found
      ✗ Error: Failed to spawn process
        ↳ underlying os error: Permission denied (os error 13)
```
Nothing names the launcher, the temp dir or `noexec`. fspy-cli prints `Error: underlying os error: Permission denied
(os error 13)`, rc 1. For comparison, released vp 1.10.0 on glibc prints ld.so's `… from LD_PRELOAD cannot be
preloaded (failed to map segment from shared object): ignored.`, runs the task untracked and caches it (F7 in §N10).

Sources: `results/integ/A8.md`, `results/integ/A12.md`, `results/cs-gateA/A8.md`, `results/cs-gateA/A12.md`.

### N10. Findings and follow-ups

| # | Finding | Class | Evidence | What an owner should do |
|---|---|---|---|---|
| F1 | **B8**: aarch64 musl, a vfork-style `posix_spawn` child of a thread without an alternate stack takes the 4,768-byte SIGSYS frame on musl's 5,120-byte child stack. In release this writes 112 bytes past it, so `popen()` / `posix_spawn(&fa, NULL)` children SIGSEGV (20/20, NEW1 too, preview vp too). Debug builds overrun to `envp` (the original symptom: tsgolint exec'd with `envp = NULL`). With a non-NULL attr (Rust `Command`) the overrun lands in unused memory, which is why oxlint stays correct in release | **Blocker on NEW2** (criteria 2, 8); **fixed in NEW3** (#1117), residual in §6 follow-up 1 | `findings/envs-ctr-musl-debug-envp.md`, `results/musl-stack/summary.md` (runs on N2 49010020428 and VM logs) | Make sure the SIGSYS frame never lands on a stack the program owns. Candidate (untested): install a runtime alternate stack per thread on its first trap, not only for the initial thread. Fix the module comment `altstack.rs:20-23`, which assumes the parent always has one. Add a regression test (popen from a pthread with a handler installed, aarch64 musl, release and debug) and check x86-64 with AMX state (frame ~12 KiB, not measured). Re-run E1 aarch64 and the musl P4 target after the fix |
| F2 | **B7**: the first traced spawn after the launcher is written can fail with ETXTBSY when other threads of the same process spawn at that moment (a child inherits the temp file's write fd). NEW2 3–6%, NEW1 9%, main 0% with 4 threads | **Follow-up for embedders** (not a `vp run` blocker); **fixed in NEW3** (#1118) | `findings/E1-etxtbsy-first-launch.md`, `results/integ/B7.md` | `vp run` spawns tasks from one thread: 0/1,500 at vp level and 0 in 2,400 cold-start runs. It fails vite-plus's own multi-threaded `vp_command` test on the NEW2 pin (CI run 48999935088) and may affect `vp create`'s `runCommandWithFspy`. Fix before vite-plus CI can be reliable: retry exec on ETXTBSY, materialize the launcher before other threads spawn (or under a lock that also blocks spawns), or exec from a sealed memfd |
| F3 | fexecve (`execveat(fd, "", AT_EMPTY_PATH)`) on kernels before 6.14: NEW2 sets comm to the file name (the 6.14+ rule); the kernel gives the fd number (`3`). Exit status, exe and accesses are right | **Cosmetic**; a criterion-6 difference that D4 doesn't cover | `findings/E2E4-fexecve-comm-pre614.md` (E2, E4, both arches) | Decide: pick comm per kernel version (fd number before 6.14), or accept and document. Proposed: accept as cosmetic |
| F4 | `readlinkat(open("/proc/self/exe", O_PATH\|O_NOFOLLOW), "")` returns the launcher under NEW2 and NEW1; untracked and main return the program. A gap in fix D | **Follow-up** (pre-existing) | `results/cs-gateA/A9.md`; also E2, E3, E4 A9 rows | Handle the empty-path `readlinkat` on an fd opened on `/proc/self/exe` (and `/proc/<pid>/exe`) like the path forms fix D already covers |
| F5 | An unwritable TMPDIR makes fspy-cli panic in every build, main included: `Failed to initialize global spy: … PermissionDenied`, rc 134 | **Follow-up** | `results/cs-gateA/summary.md` (A12 side note) | Return an error instead of panicking in `SPY_IMPL` init; check what `vp run` does in the same case (not tested in the round) |
| F6 | vp-level gaps shared by the preview and released vp: (a) non-UTF-8 file names are left out of a task's inputs, although fspy records them; (b) a repo root of ~1,000+ bytes fails before any task runs with `Failed to initialize cache: unable to open database file` | **Follow-up** (vp, not the backend) | `results/integ/4.5-integration.md`, `decisions-integ.md` 17:31Z | (a) Decide whether such paths should make the task uncacheable rather than be dropped silently. (b) Open the cache DB through a shorter path, or report the limit clearly |
| F7 | Released vp 1.10.0 (main backend) on glibc: with a noexec TMPDIR it runs the task untracked behind ld.so's warning and caches it, giving a false hit after an input change on 3 glibc machines. Under the K1 Landlock rule it also runs untracked and caches (the input-change step wasn't run for A8) | **Follow-up for the released line**; NEW2 fails closed instead | `results/integ/A12.md`, `results/integ/A8.md` | Shipping NEW2 removes it on Linux. If 1.x gets another release first, treat a failed preload as tracking incomplete |
| F8 | Released vp (main backend) can't exec static binaries in cached tasks on kernels before 5.0: `SECCOMP_FILTER_FLAG_NEW_LISTENER` → EINVAL (esbuild, tsgo/tsc-rs on RHEL 8) | **Follow-up for the released line**; NEW2 fixes it | `findings/E2-released-vp-static-exec-einval.md` | Worth one changelog line when NEW2 ships ("cached tasks can run static binaries on RHEL 8 / kernels before 5.0") |
| F9 | S1: `sudo` (setuid) refused under NO_NEW_PRIVS in tracked tasks, e.g. `playwright install --with-deps`: fetchlet c6 (3 machines), zintl c2 | **Known exclusion** (criterion 2; out of scope since 11-27); NEW1 the same | `LOG.md` 23:57Z, `results/sweep/sudoscan.json` | None required. Optional: a docs note that setuid helpers can't run inside tracked tasks |
| F10 | Probe-suite strace comparison: (a) calls that the program's own filter refuses with an errno (EPERM) aren't dropped, only SIGSYS-trapped ones, which gives the x86-64 Chromium mime.cache false positive; (b) `./pipe:[inode]` names differ per run (E3, E4) | **Cosmetic** (harness) | `findings/gateB-x86-chromium-mime-eperm.md`, `results/envs/E3-aarch64.md` | In `probes/lib/fsnorm.py`: mark a pid as filtered once it installs a filter and drop its EPERM/EACCES results; mask `pipe:[N]` |
| F11 | Moltenship/time c2-a11y BREAK in the sweep: Vitest results-cache file order (round 1's B3) | **Not a defect** | `findings/moltenship-overlap-hover.md` | Add to `explained.json` as group B3 |
| F12 | Untracked `vp run` (vite-plus 1.8.0) on EL8 hung until the 1,200 s timeout with 4 zombie `tsrs` children after they failed to load (GLIBC_2.34); a toy workspace with the same binary exits at once | **Observation** (vp, not fspy) | `results/envs/raw/E2-t3code-vp-hang-gdb.txt`, `decisions-envs-vm.md` 18:50Z | Look at the gdb backtrace if vp hangs are reported on old glibc |
| F13 | `echo_matches_kernel_exec` fails where `/bin/echo` is uutils coreutils (refuses a mismatched `/proc/self/exe`); NEW1 the same | **Cosmetic** (test environment) | `results/vm-gateA/A2.md` | Use a test binary that doesn't check its own exe |

Other notes:
- The Windows x64 `vitest_browser_firefox_runs_with_its_sandbox` timeout at `03fbfbff` is under separate investigation
  and outside this report.
- vite-plus preview CI on `30d9196d`: Linux x64 Test failed on B7, and macOS snapshot shards failed in a TypeScript
  build step, which is pre-existing (`results/preview/preview.md`).

### N11. Machines, VMs, disks and machine time

| Machine | Spec | Used for | Time / state |
|---|---|---|---|
| VM `rwo` | lima, aarch64 (Apple M4), Ubuntu 26.04, kernel 7.0.0-48, glibc 2.43, 8 CPU, 11 GB RAM; shared with other sessions | builds; aarch64 Gate A, Gate B, §4.5; E1/E3 containers; sweep lanes v1, v2 (v3 for a while); P4 VM lane; musl-stack; triage; aarch64 timing (main, NEW2, NEW3; 09:03–13:54Z on 12-13) | Round started 16:32Z on 12-12; sweep lanes run until ~12:45Z on 12-13, then the boardsesh/mdx-marimo reruns and aarch64 timing (~4.5 h). Disk: 11 GB free at 16:32Z; 4.7 GB at 18:33Z, when about 3.5 GB of round-2 scratch was deleted and boardsesh was SKIPPED_DISK; 6.6 GB at 19:52Z, when lane v3 was removed |
| VM `r2-rocky8` (E2) | lima vz, 4 vCPU, 6 GiB, 50 GiB disk, no host mounts | E2 aarch64 | Created ~16:46Z, stopped 19:59Z; disk kept. Kernel and image artifacts kept locally (`envs-vm/images/`); the image holds the local CA bundle and must not be uploaded |
| VM `r2-u2204` (E4) | lima vz, 4 vCPU, 6 → 12 GiB, 50 GiB disk, 6 GiB swap, no host mounts | E4 aarch64; Rocky kernel build; 64K TCG guest | Created ~16:46Z, stopped 19:59Z; disk kept |
| Codespace `fspy-exp2-5xr9r4wvwr2xq6` | x86-64 AMD EPYC 7763, 4 vCPU (2 cores × 2 SMT), 15 GiB, kernel 6.8.0-1070-azure, `/tmp` 118 GB | x86-64 Gate A (16:43–18:36Z, 1 h 55 min); x86-64 timing (18:37–23:18Z, 4 h 41 min) | ≈ 6 h 40 min of the 4-core machine. Stopped 23:18Z, not deleted; `/tmp/r2` ~16 GB plus `/tmp/r2/tm` ~25 GB left in place. Billing showed 16.3 4-core h at the start and 17.7 at 18:37Z (lagging); final reading not found |
| GitHub Actions (`wan9chi/fspy-linux-exp`, public) | ubuntu-24.04 (EPYC 7763 / Xeon 6975P-C / Xeon 8370C), ubuntu-24.04-arm (Neoverse-N2) | scans 48999326584; sweep 49002076746 (arm), 49002089329 (x86), wave 2 49036674742 / 49036683993, A5 49002063716 (cancelled), triage2 49037204731, 49037901974 and others; integ 49004878755; P4 49004148739, 49004518482 (cancelled), 49006795476, 49015599053, 49026733277, 49026743350; Gate B 49011743406 (+49011551747 cancelled, 49021038436, 49023652925 debug); musl-stack 49010020428; envs KVM 49008208473, 49012799190; envs-ctr 49031709414, 49032123029 (49030955040 cancelled); harness smokes 49000940685, 49001518516, 49000943724 | Free public-repo minutes; total minutes not recorded. The 20-job concurrency limit queued p4, Gate B x86 and musl-stack behind the sweep for hours |
| Mac | – | orchestration; downloads (untrusted, own dirs); P4 raw results | 53 GB free at 22:40Z; P4 raw 5.4 GB; sweep downloads pruned after merging |

NEW3 re-check (2026-12-13 from 08:36Z):
- Codespace: x86-64 timing rerun, restarted ~08:38Z, lanes 08:42–10:30Z, stopped 10:32Z (about 1 h 55 min). It came
  back with an empty `/tmp`, so the first run's `/tmp/r2` data listed above is gone.
- Lima VMs `r2-rocky8` and `r2-u2204`: E2/E4 aarch64 08:54–09:02Z, then stopped; NEW3's source and target (about
  3 GB) left on their disks.
- VM `rwo`: Gate A/B and E1/E3 steps 1–2 until ~09:05Z, then aarch64 timing (TIMING_ACTIVE from 09:02Z).
- Actions runs: musl-stack 49088489192, 49088735615, 49089052627, 49090929448; Gate B 49088942021 (smoke
  49088659496); Gate A 49088945075, 49089825447; A2 arm64 49089907704; envs KVM 49089851526; envs-ctr 49089306327,
  repros 49094536013, 49094902808; integ 49092176046 (smokes 49091212672, 49091427335); P4 49090878069, 49090887686,
  49090897505, 49090907281 (fiveway rechecks 49092854044, 49092864630); B9/B10 triage 49096200013, 49096451680,
  49097314424; differential 49089207195, 49089210615 (smoke 49088906933). vite-plus: preview publish 49088288274, CI
  49088288333.

### N12. Teardown

NEW4 teardown, done 2026-12-14 about 00:15–00:25Z (supervisor):
- Codespace `fspy-exp4-ppw6wgx66vc579` (x86 timing): deleted. The unrelated codespace on `wan9chi/fspy` was not touched.
- VM `rwo` (shared; not restarted or resized):
  - Mac home remounted read-only (`virtiofs lima-<tag> on $MAC_HOME (ro)`).
  - `kernel.apparmor_restrict_unprivileged_userns` restored to 1; `USERNS_ZERO` flag removed.
  - Deleted: `~/exp/r2/tmp` (timing work dirs, incl. `timing4`); download caches `~/exp/tools/{bun-cache,pnpm-store,corepack,npm-cache,ms-playwright}`. `~/e2e-src`/`~/e2e-target` did not exist. Disk went from 12 GB to 26 GB free.
  - Kept: `~/exp` (3.6 GB of results, harness and toolchains). No containers remained.
  - Other sessions' dirs, `~/edge-research`, the musl dirs, `~/.cache/ms-playwright`, `/var/tmp/x` and a running process from another session's musl test build were not touched.
- Lima VMs `r2-rocky8` (4.18) and `r2-u2204` (5.15): stopped, not deleted; disks in `~/.lima/r2-rocky8` and `~/.lima/r2-u2204`.
- Mac: keep-awake `keepalive2.sh` (pid 17288) stopped (`KEEPALIVE_STOP` touched, process killed because it sleeps 600 s between checks); machine monitor stopped. A `caffeinate -d` (pid 80864) predates round 2 and is not ours; left alone. No untrusted download dirs remained in /tmp.
- vite-plus PR 3113: left pinned to NEW4 (`c2045d23`), as after the NEW2/NEW3 rounds.
- Public repo `wan9chi/fspy-linux-exp`: kept.

Round 2's teardown (NEW2/NEW3), kept as history:

Teardown, done 2026-12-13 between about 14:30Z and 15:10Z:

- **Codespace** `fspy-exp2-5xr9r4wvwr2xq6`: deleted. The unrelated codespace on `wan9chi/fspy` was not touched.
- **VM `rwo`** (shared; not restarted or resized):
  - Mac home remounted read-only (`virtiofs lima-<tag> on $MAC_HOME (ro)`).
  - `kernel.apparmor_restrict_unprivileged_userns` restored to 1, and the `USERNS_ZERO` flag removed so keepalive2 no longer resets it.
  - Lanes keeper stopped.
  - Deleted: repo clones and work dirs (`~/exp/r2/lanes/v1`, `~/exp/r2/tmp` including the timing lanes' work dirs, `~/e2e-src`); download caches (`~/exp/tools/{bun-cache,pnpm-store,corepack,npm-cache,ms-playwright}`); the gateB private Chromium copy. Disk went from about 10 GB to 27 GB free.
  - `~/e2e-target` no longer existed.
  - Kept: `~/exp` (3.6 GB of results, harness and toolchains).
  - No round-2 containers remained. The base images in rootless nerdctl were left, because other sessions may use them.
  - Other sessions' dirs, `~/edge-research`, the musl dirs, `~/.cache/ms-playwright` and `/var/tmp/x` were not touched.
- **Lima VMs `r2-rocky8` (4.18) and `r2-u2204` (5.15)**: stopped and not deleted. Their disks are in `~/.lima/r2-rocky8` and `~/.lima/r2-u2204` and still hold the NEW3 source and target (about 3 GB).
- **Mac:**
  - Keep-awake (`keepalive2.sh`, via `KEEPALIVE_STOP`) and the machine monitors stopped.
  - Untrusted download dirs deleted (`/tmp/gateb-dl-*`, the musl apk temp dir).
  - Kept: results, including P4 raw (gzipped, about 1.9 GB) and `results/envs/NEW3-*`.
- **Public repo `wan9chi/fspy-linux-exp`**: kept. Each agent checked that it holds nothing private.


### N13. Open items from the NEW2 draft, with status

1. Sweep placeholders: filled from the final `results/sweep/SWEEP.md` (§N1, §N4, §N5).
2. aarch64 timing: done (§5 for NEW3, §N7 for NEW2).
3. Criterion 6 / F3: still open; the supervisor keeps it cosmetic, but it fails criterion 6 on its own (verdict).
4. boardsesh in E1 and E3: ran in the NEW3 re-check on both arches, PASS.
5. E5 A1: ran on Neoverse-V3 (NEW2, 6/6) and on N2 (NEW3, 3/3).
6. Actions minutes and the final codespace billing reading: not recorded.
7. A3 on aarch64: covered by arm Actions (sweep) and by boardsesh in E1/E3 on NEW3.
8. §4.5 nested trackers: vp-in-vp in three combinations replaced NEW1/NEW2 fspy-cli nesting (fspy-cli is refused
   inside a traced task by design); NEW3 repeated it.
   The supervisor still has to confirm the substitution; until then criterion 6 counts it as not met.
9. E2 ENOSYS fallbacks: coverage limit, recorded (NEW3 open item 8).
10. B8 follow-through: done in the NEW3 re-check (fixed).
11. Teardown: §N12 still a placeholder.
