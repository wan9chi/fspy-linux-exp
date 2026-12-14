# Independent verdict check: NEW4 (`5a449ad8`) readiness report

Checked 2026-12-14, read-only. The rules are `../ROUND-2.md` §10 and its NEW4 amendments. The claim under review is
the NEW4 part of `ROUND-2-REPORT.md` (lines 1–360). Every per-criterion verdict below was formed from the raw results
before the report's §1 table was read. Paths are relative to `round2/` unless they start with `../`.

**Overall: agree with READY TO SHIP under the amended §10.** All twelve criteria pass on the raw evidence, and
`KNOWN_B6`/`KNOWN_B8` are applied within scope. None of the disagreements below changes a criterion. But the verdict
text understates B6's measured reach and overstates the B6 signature evidence. Those statements should be corrected
before anyone relies on the verdict wording or on the drafted README and changelog lines.

## 1. Per-criterion verdicts (mine, from raw results) against the report

| # | Mine | Report | Agree | Raw basis |
|---|---|---|---|---|
| 1 | PASS | PASS | yes | A2 arm64: `results/new4/gate/a2-arm-gha/exits.txt` (FSPY/ELFREL/E2E exit 0), e2e log `317 passed; 0 failed`. A13: `gate/a13-checks.tsv` shows Test (linux-gnu) and Test (musl) success. A6/A8/A9/A11/A12: `gate/gateA.md:21-28`, `gate/vm-gateA/a12.log`, `a8.log`. A10: `new4/integ.md:26` on 3 targets, plus `p4/summary.md` NEW4 table (arm64-musl: 60 valid, 0 tracking incomplete). A1/A3/A4/A5 measured: `repros/b6-reach.md:18-27,47`. Caveats: A7 (palot) wasn't rerun; it is carried over by `NEW4-PLAN.md:49`. x86 A6 has no pidof/killall-by-path rows |
| 2 | PASS (under exclusions) | PASS | yes on the verdict; no on the evidence wording (D2, D4) | R6 `diff-summary.json`: `new4_only_break_crash` [], `candidate_blockers` [], `fix_regression` []. `segv.new2` is false in all 445 records. The 8 BREAK/CRASH_SIG are S1/K1/D3, identical under NEW3 (`DIFF.md` §2). E1 x86 boardsesh = B6 (cores). E1 arm64 debug test failures = B8, aarch64 musl only. churn/race64 = B6 pattern with a separation control (`gate/gateB.md:39-43`) |
| 3 | PASS (reference NEW3, per the approved plan R6) | PASS | yes | `fix_regression` []; the 3 same-run class differences are on the NEW3 side (`DIFF.md:13`) |
| 4 | PASS | PASS | yes (minor wording, D7) | 398 cases, 351 identical after normalisation. I recomputed 56 NEW3-and-main-only rows over 11 case entries from `diff.json`; the two largest groups were rerun in isolation and are symmetric noise (`diff-summary.json` triage) |
| 5 | PASS | PASS | yes | 14 MISS cases, all joint (`DIFF.md` §4) |
| 6 | PASS (informational) | PASS (informational) | yes | Every probe failure is triaged: churn/race64 → B6 with an all-disable control; smallalt → no real trigger (`gate/gateB.md:87-148`); F3; pipe-inode artefacts (`new4/oldk.md:64`) |
| 7 | PASS (carried) | PASS | yes | Scan and sweep carried over by `NEW4-PLAN.md:51`; #1111–#1113 code is unchanged |
| 8 | PASS on the approved scope | PASS | yes on the verdict; no on one number (D4) | E1 x86: 26/26 + boardsesh `KNOWN_B6`. E1 arm64: 27/27; debug test failures `KNOWN_B8`. E3: 11/11 per arch. E5: R6 arm shards (N2) and Gate B (V3). `PR_SET_MM_MAP` = 0 / = NEW3 (`envs/E1-aarch64.md` NEW4 Steps 1–2; `new4/oldk.md:51-62`). Gap: E2/E4 at NEW4 are aarch64 only, with probes plus A4 Jest and no real cases. `NEW4-PLAN.md:53-55` says threaded cases don't carry over, so E2/E4 real-workload evidence at NEW4 is absent, not carried (report:223, :334 disclose this) |
| 9 | PASS | PASS | yes | 15-case subset: aarch64 1.054 / max 1.217, x86 1.065 / max 1.194 (`timing/*/new4.md`). Full-set estimates 1.011 / 1.033. The subset follows the approved plan (Wave 2). The NEW3 aarch64 case not in the subset with a high lane value (agent c6, 1.176) was 1.027 solo |
| 10 | PASS | PASS | yes on the verdict; no on wording (D5) | R6: NEW4 over the bound in 3 cases, all over it under NEW3 too (`DIFF.md:157`). churn maps come from the all-disable variant because the original crashes (B6); fork500 is within bounds (`gate/gateB.md:46-61`) |
| 11 | PASS | PASS | yes | 4 targets × 60 valid, 0 false hits, 0 unexplained misses, 0 tracking incomplete (`p4/summary.md` NEW4 table) |
| 12 | PASS (carried) | PASS | yes | `results/sweep/SWEEP.md:415-418` (163 / 289) |

## 2. Disagreements with the report

D1. **Verdict, B6 rate (report:22).** The report says "crashed 1 in 3 cold builds on glibc". In the raw data NEW4 crashed only
on the first build of each A3 job (`repros/run-49142129250/a3-x86/a3.txt`: `new2_1` rc 139, `new2_2`/`new2_3` rc 0;
the same on arm; `b6-reach.md:26-31`). The report's own §2 says "only on the job's first, cold build" (report:109). On
glibc, NEW4 crashed boardsesh on 2 of its 2 first builds and on 0 of 8 later builds (A3 runs 2–3, R6 and E3). "Cold" is
the agent's hypothesis ("may reuse" caches, `b6-reach.md:31`). Either way, "1 in 3 cold builds" understates the rate on
the condition users usually have (fresh CI checkouts). The verdict also leaves out that the A4 real-tool rows, which
count as real projects under the blocker rule (`../ROUND-2.md:443`), crash 20/20 (Jest + `next/jest` + SWC plugin, Next
16 and 15) and 3/3 (`next build` + plugin) on both arches (`b6-reach.md:18-25`).

D2. **B6 signature evidence (report:58 "108/108 NEW4 crash records with the B6 signature"; report:94-95 "All 108 …
match: … 2 boardsesh").** Only 16 cores were analysed with gdb. All 16 show SI_KERNEL (128), address 0, and an exiting
thread in `start_thread` (`run-49142129250/b6-{x86,arm}/b6/*/new4-run{1,2}-core.*.gdb.txt`). The other 92 records give
only the comm, the tid and "not the initial thread". That includes both A3 boardsesh crashes
(`a3-{x86,arm}/a3/core-meta.txt`: `comm=tokio-rt-worker … sig=11 main_thread=no`). The source says only that the 108
"name a non-initial thread" (`b6-reach.md:34`). So the real-project B6 classifications rest on partial signatures. A3
has no si_code, si_addr or exit-path frame. E1 x86 has an exit-path backtrace but no siginfo (below).

D3. **"None on glibc < 2.34" / "glibc ≥ 2.34 and musl only" (report:44, :96; README draft report:292).** This is stated as
a rule. It was measured with one real trigger (Jest + Next 15.5.29, 5 runs) on one aarch64 Rocky 8 VM, plus the
synthetic churn/race64 probes (`new4/oldk.md:5,42-49`). `next build`, x86 glibc 2.28 and Next 16 weren't run on glibc
2.28 at NEW4. The mechanism argument (no trapped call on glibc 2.28's thread-exit path) is plausible, but the README
line narrows the documented limit beyond the evidence. Suggested wording: "not observed on glibc 2.28 (aarch64, Jest
trigger)".

D4. **E1 x86 boardsesh "exits 139 6/6" (report:64).** The raw exit codes are 139/139 (`envs/NEW4-x86_64-e1-bs/cases-n22.log`),
1/139 (`NEW4-x86_64-e1-bsc/cases-n22.log`) and 139/1 (`NEW4-x86_64-e1-bsc2/cases-n22.log`): 4 runs exited 139 and 2
exited 1 (`envs/E1-x86_64.md:233` has it right). Only the 2 bsc2 runs have cores, and they show no siginfo:
`core.tokio-rt-worker.*.gdb.txt` gives the backtrace `__block_app_sigs` in musl's thread exit. The bsc2 rc-1 run ended
`62/64 successful`, and its second failed task isn't identified. All 6 runs are failures and the B6 attribution is
reasonable, but "139 6/6" and "cores as above" overstate the evidence.

D5. **Maps wording (report:66; `DIFF.md:173,180,188,190`).** The report says "every case > 1.15× NEW3 is within the same
run's untracked/main range". The generator tests something else: `NEW4 ≤ max(untracked, main) × 1.15 + 50`, on maps only
(`diff/bin/gen4.py:209-210`). NEW4 is above the range in, for example, cascivo c4 (4581 against 4442), void-docs (8107
against 7026) and mangowm (2492 against 2265). samebase c4's tree RSS is 3925 MB against 3206 MB for untracked and main,
and RSS isn't tested at all. Every one is under the MAPS bound, so criterion 10 stands.

D6. **B6 runtime naming (report:90-91; README draft report:292-294).** The report says "Wasmtime < 48 does this". Next 15
runs SWC plugins in Wasmer 6.1 (`../ROUND-2.md:57`), and Next 15.5.29 crashes 20/20 under NEW4 (`b6-reach.md:22-23`).
The Next.js version bound covers this case, but naming only Wasmtime understates which runtimes trigger B6.

D7. **"Each is explained" (report:60) for the 56 NEW3-and-main-only rows.** In three of the 11 cases the only explanation
is a category tag ("tmp"). There is no case-specific explanation or rerun: Threadlines c6 arm (7 rows), marimohub c2
x86 (2) and samebase c6 x86 (2) (`DIFF.md:88,93,98`). The rows are `$TMP` paths, and the write screen shows Threadlines
rows in both directions (`diff/writescreen.json`), so this doesn't affect criterion 4. But "each is explained" is
generous.

D8. **Stale open item (report:353).** It says the user's B6, B8 and D4 decisions appear only in the plan. `../DECISIONS.md:537-539`
now records the B6 and aarch64-musl decisions as (user) entries with quotes, and D4 obsolete as the supervisor's
inference from them.

D9. **Verdict completeness.** The verdict names B6 and aarch64-musl B8 but no coverage gap that bears on supported targets.
The first gap is E2/E4 real cases at NEW4, absent by the plan's own carry-over rule; x86 old kernels never ran real
cases. The second is x86-64 musl with AMX, where B8 "still counts" (`../ROUND-2.md:449`) and which NEW3's loan covered
but NEW4 doesn't; it was never measured. Both are disclosed in §7 item 5 and §8 items 1 and 4. They don't fail a
criterion under the blocker rule, but they belong in the verdict's stated conditions.

Related raw-data inconsistency, not in the report: `envs/E3-x86_64.md:175-176` says boardsesh c1-typecheck "does not run
SWC wasm plugins". `envs/E1-x86_64.md:222-224` shows the same case running `next build` with `swcPlugins`, and that is
where it crashes.

## 3. Amendment check (`../ROUND-2.md` lines 11–20, §1, §3, §4.1, §10, §11)

| Amendment | Basis | Within the basis? |
|---|---|---|
| NEW4 is the build under test ("NEW2" reads as NEW4) | user approval of NEW4-PLAN, `../DECISIONS.md:541`; plan §1 | yes |
| D4 obsolete; §4.1 drops `vfork-sigaltstack` and Boehm's "or recorded under D4" | `../DECISIONS.md:539` (supervisor, follows from the user's entries at 537–538); NEW4-PLAN §4 (approved) | yes. §1 attributes it to "the user", but it is the supervisor's inference approved through the plan |
| Criteria 2 and 8 exclude `KNOWN_B6` and aarch64-musl `KNOWN_B8` | `../DECISIONS.md:537-538` (user); NEW4-PLAN §4 | yes. B8 is scoped to aarch64 musl, and x86-64 musl still counts (`../ROUND-2.md:449`) |
| B6 defined generically ("a program unmaps its own alternate stack while still registered") | the user: "We don't fix for this kind of misbehaviors" (`../DECISIONS.md:537`); plan §4 | yes |
| Criterion 6 informational; blocker rule in the §10 preamble | `../DECISIONS.md:540` (user, quoted); NEW4-PLAN §1b | yes; the preamble matches plan §1b word for word in substance |
| Documented limits: execstack, F3, §4.5 nested tracker, §4.5 long root | user 17:07Z as applied in NEW4-PLAN §1b | yes |
| Criterion 11: arm64-musl best effort | `../DECISIONS.md:538`; plan §4 | yes |
| A1/A3/A4/A5 "measure reach"; criterion 1 wording; A3 3 runs instead of 6 | NEW4-PLAN §4 and R2 (approved); the criterion 1 edit is consequential (`../DECISIONS.md:649`) | yes |
| §11 B6 row annotation | consequential (#1106 gone) | yes |

Used by the report but not written into `../ROUND-2.md`:
- NEW3 replaces NEW1 as the reference for criteria 3 and 4 (NEW4-PLAN R6 and harness mapping §3).
- Criterion 9 is judged on the 15-case subset (NEW4-PLAN Wave 2, Q3).

Both rest on the approved plan, so they aren't unauthorised loosening, but the runbook text for criteria 3, 4 and §7
still says NEW1 and the full set.

**No criterion was weakened without a (user) decision or the approved plan.**

## 4. Exclusions applied narrowly?

**`KNOWN_B6`, evidence per assignment:**
- **R2 A1 (C repro, 20) and A4 Jest/`next build` (86):** 16 cores have the full signature (SI_KERNEL, address 0,
  `(Exiting)` in `start_thread`). The rest have the comm (`b6`, `WorkerThread`, `tokio-rt-worker`) on a non-initial
  thread, and these are deterministic repros. Adequate.
- **R2 A3 boardsesh (2):** core-meta only (SIGSEGV, non-initial `tokio-rt-worker`). Partial.
- **E1 x86 boardsesh (6):**
  - 2 runs have cores: next-swc `tokio-rt-worker`, non-initial, in musl `__pthread_exit → __block_app_sigs`, with no
    siginfo.
  - 4 runs have no core.
  - Partial, but the musl exit-path frame plus the Wasmtime thread fits B6, not B8.
- **E1/E3 A4 5/5 ×4, E1/E3 C repro, E4 A4 5/5:** classified by repro identity. E4's probe crashes have strace with
  SI_KERNEL (`new4/oldk.md:39`).
- **Gate B churn/race64:** the all-disable control passes 3/3 everywhere. Adequate.

Nothing non-B6 was found under the label. But the two real-project assignments lack SI_KERNEL/address-0 evidence (D2,
D4).

**`KNOWN_B8`: aarch64 musl only.** It is applied only to the E1 aarch64 debug test failures and `oxlint_type_aware`
(`envs/E1-aarch64.md` NEW4) and to the aarch64 crash-matrix rows. On x86-64 musl:
- the crash matrix is 0/300 in all four cells (`repros/crash-matrix.md:35-38`);
- E1 x86 has no B8 (198/0/22, `oxlint_type_aware` 10/10);
- P4 has 0 B8.

Correctly scoped.

**Crashes, losses or false hits under an exclusion without evidence:**
- None found.
- The musl launcher panic (glibc `workerd`) is listed as pre-existing and as a follow-up, not hidden under an
  exclusion. It is present in the NEW2 and NEW3 P4 logs, and the task fails untracked too.
- The myslides cache-restore error is attributed to vp's restore path, not tracking, which is plausible.
- P4 has 0 false hits on all 4 targets.

## 5. "Unresolvable paths are ignored by design"

- The rule is invoked only for `./pipe:[inode]` rows: `new4/oldk.md:64` and the E3 `ident-odd-paths`/`nest20`
  artefacts. Both sides have these rows; only the inode differs, and set sizes are equal. They aren't counted as losses,
  and nothing lost was relabelled as one.
- The reverse doesn't happen either:
  - The strace cross-checks report `strace_unresolved` 0 and `missing_from_new2_but_in_new1` 0. The missing rows are
    per-run `node-compile-cache` names (`envs/NEW4-*-e1-cases/exp/results/*/c1-build/xcheck.json`).
  - The 56 NEW3-and-main-only rows are all resolvable paths. They were treated as possible losses and tested (the two
    largest groups by isolated reruns), not waved off as unresolvable.
  - The vinext `(deleted)` row is NEW3-only, and main lacks it.
- **Rule applied correctly in both directions.**

## 6. Verdict line and documented limits

- **"All twelve criteria pass" under the amended rules:** accurate.
- **B8 statement:** accurate and not understated. Every `popen` and `posix_spawn(…, NULL attr)` child crashes, 300/300
  from any thread. It breaks 9 debug tests plus `oxlint_type_aware`, and no release test, real case or P4 repo.
- **B6 statement:** understated (D1, D3, D6) and overstated in its evidence (D2, D4). The verdict should give:
  - A4's deterministic 100% on real tools;
  - boardsesh on glibc: 2/2 first builds and 0/8 later builds (2/10 runs overall);
  - musl x86: 6/6 regardless of order;
  - "not observed on glibc 2.28 for the Jest trigger" instead of "none on glibc < 2.34";
  - that Wasmer (Next 15) is affected as well as Wasmtime.
- **Other documented limits:** execstack, F3, the §4.5 nested tracker and long root are stated correctly. smallalt is a
  follow-up with its measured cost: +3.2–3.6 KiB per frame on x86 and +4.7–4.9 KiB on arm64. x86's legacy 8 KiB stack
  and musl arm64's 12 KiB stack fail the `nested` case.
- **Missing from the verdict's conditions:** the E2/E4 real-case gap and the unmeasured x86-64 musl AMX case (D9).
