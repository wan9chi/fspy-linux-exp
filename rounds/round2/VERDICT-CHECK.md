# Independent verdict check: round 2, NEW3 (`fb9b87d8`)

What I checked: `ROUND-2-REPORT.md` (the 14:10Z version) against `../ROUND-2.md`, the `# Round 2` section of
`../DECISIONS.md`, and the evidence files the report cites. Paths are relative to `round2/` unless they start with `../`.
References are `file:line`.

I ran no experiments. I did two in-memory computations on existing data and wrote nothing to disk:
- the 73 NEW3-vs-NEW2 identity residual cases, re-normalised from `results/new3/r/<m>/<slug>/<case>/{main,new1,new2}.raw.gz`
  with the harness's own `Normalizer`/`generic`/`aggn`;
- a count of repos with a PASS case in `results/new3/diff.json`.

## 1. Verdict

**NOT SHIP.** The ship rule (`../ROUND-2.md:7`) needs all twelve §10 criteria to pass. At NEW3, criteria 2, 6 and 8 fail on
evidence that holds up when checked against the sources.

**B9.** The §4.1 probe `boehm-gc-altstack` segfaults under NEW2 and NEW3 and never untracked or under main:
- in containers, NEW3 12/300 on x86 and 23/300 on arm64, against 0/300 for untracked and main
  (`findings/envs-ctr-boehm-gc-runtime-altstack.md`);
- on bare runners, NEW3 4/700 and 19/700, against untracked 0.

It bisects to #1106's first commit: 0/400 at its base, 15/400 at `d5738b87` (`findings/B9-boehm-runtime-altstack-triage.md`
§1). All 112 symbolized cores show the limit that D4 lists: the program's `SA_ONSTACK` handlers run on the runtime's stack.
D4's acceptance holds only "provided no probe or real case fails because of them" (`../ROUND-2.md:123`). That condition is
broken, so B9 counts against criteria 2, 6 and 8 (the E3 probe runs crashed on both arches).

**B10.** A separate criterion-2 failure that only NEW3 has: the Boehm `noalt` variant crashes 15/1000 against NEW2's 0/1000
(p = 6e-5), starting at #1117's first commit.

The report misses three more things:
- criterion 6 also fails on F3;
- criterion 2 also fails on the letter on the glibc 2.43 `execstack` row;
- criterion 1 is not established at NEW3, because CI skipped the musl job.

None of these can turn the verdict to ship. They add to what must be fixed or accepted.

## 2. §10 criteria

| # | Mine | Report | Agree | Decisive evidence |
|---|---|---|---|---|
| 1 | **INDETERMINATE** | PASS | **No** | A13 requires "every Linux job green ... (glibc, musl, including the ignored tests)" (`../ROUND-2.md:161`). At NEW3, `results/A13-ci-new3.md:6` says "Skipped by CI's own conditions: Test (musl)". E1 ran the fspy suites but not the vt_bin e2e suite on musl, and the report concedes this (`ROUND-2-REPORT.md:62`, `:263`). Also, A3 had 3 NEW3 runs where the plan asks for 6/6 (`results/gateA-new3-x86.md:26`, `../ROUND-2.md:151`) |
| 2 | FAIL | FAIL | Yes | B9: NEW3 12/300 and 23/300, untracked and main 0 (envs-ctr finding). B10: 15/1000 against 0/1000 (B9 triage §4). Not counted by the report: `execstack` exit 127 under NEW2 and NEW3 (`results/new3/gateA-aarch64.md:42`) |
| 3 | PASS | PASS | Yes | Two cases have the FIX_REGRESSION shape (`results/new3/DIFF.md` §2), and both are explained. Moltenship is B3, which an order-controlled experiment proved: untracked fails too after a passing run (`findings/moltenship-overlap-hover.md` §3). ethercalc is M6 sampling: 6 reps give NEW3 5,637–8,645 and NEW2 5,425–8,672 |
| 4 | PASS | PASS | Yes (the report's wording is wrong, see C2) | NEW1 vs NEW2: 88/100 identical, and the 12 residuals are triaged (`results/sweep/SWEEP.md` §4). NEW3 vs NEW2: my one-shot re-normalisation makes 33 of the 73 residuals identical. No case keeps more than 7 rows that main and NEW2 have and NEW3 lacks, and all of those are temp or run state |
| 5 | PASS | PASS | Yes | `SWEEP.md` §3.4. In `DIFF.md` §4, the 10 joint MISS cases are all grouped |
| 6 | FAIL | FAIL | Yes on the verdict. The report understates the causes | B9 breaks D4. F3: `ident-names-fexecve` fails 4/4 on all four E2/E4 guests (`results/new3/E2E4.md`, focus question 4). The §4.5 nested-tracker rule is unresolved (B3) |
| 7 | PASS | PASS | Yes | `results/scans/proc-scan.json:68`: `depends_on_d1_residual_in_round1_cases` is empty. `SWEEP.md` §5 |
| 8 | FAIL | FAIL | Yes | The E3 probe runs crashed 1 in 4 on each arch, and the repro gives 12/300 and 23/300 (`results/envs/E3-*.md`, NEW3 sections). `PR_SET_MM_MAP` returns 0 on 4.18, 5.15 and in containers (`E2E4.md`). Coverage gap: no real cases on x86 E2 or E4 (§4, item 2) |
| 9 | PASS | PASS | Yes, but marginal (C5) | x86: the 15-case subset has max 1.228 and NEW3/NEW2 1.005; the full-set estimate is 1.026 (`results/timing/x86-64/new3.md`). aarch64: 1.016 with max 1.208 solo; the lane value is 1.295 (`results/timing/aarch64/report.md`) |
| 10 | PASS | PASS | Yes, but the `blocksig` evidence is overstated (C1) | `DIFF.md` §5: maps median 1.006. Churn 41–42 (bound 228), fork500 139–153 (bound 258), race64 197–216 (bound 230). The lend cost was measured directly only by `spawnstk lend 64` (+138 maps) |
| 11 | PASS | PASS | Yes | `results/p4/summary.md`, NEW3 re-check: 60 valid repos on each of 4 targets, 0 false hits, 0 unexplained misses, 0 tracking incomplete |
| 12 | PASS | PASS | Yes | `SWEEP.md` §6: 163 aarch64 and 289 x86-64. The NEW3 differential on its own also clears 30: 42 arm and 62 x86 repos with a PASS case (`diff.json`) |

## 3. Errors, unsupported numbers and misapplied rules

### A. Changes a criterion

**A1. Criterion 1 is marked PASS although A13's musl condition isn't met** (`ROUND-2-REPORT.md:62`, `:155`).
- Criterion 1 needs "stack CI's Linux jobs green" (`../ROUND-2.md:429`), and A13 names musl explicitly (`:161`).
- At `fb9b87d8`, Test (musl) was skipped (`results/A13-ci-new3.md:6`).
- The substitute, E1's fspy suites (205/0/22, 54/0/22, ignored 22/0), doesn't include the workspace `cargo test` and
  `--ignored` run that the musl job does (`results/A13-ci.md`). So the vt_bin e2e suite never ran on musl at NEW3.
- The report's own open item 5 (`:263`) and flip item 4 (`:50`) contradict its PASS.

Smaller deviations:
- **A3:** 3 NEW3 runs where the plan asks for "6 runs ... 6/6" (`../ROUND-2.md:151`). The job had no NEW1 run to show the
  trigger was live on that runner (`results/gateA-new3-x86.md:26`).
- **A6 on x86:** the A6 table wasn't run at NEW3. There is no A6 row in `results/gateA-new3-x86.md`. The x86 cell
  (`ROUND-2-REPORT.md:148`) uses §4.2 probes instead, and those have no rows for pidof or killall by path.

Verdict: INDETERMINATE until the musl job is green at the head under test.

### B. Doesn't change a verdict, but changes what must be fixed or accepted

**B1. The summary undercounts criterion 6's causes.** `ROUND-2-REPORT.md:18-19` says "criteria 2, 6 and 8 fail ... All three
failures come from two open blockers".
- Criterion 6 also fails on F3 whatever happens to B9 and B10: `ident-names-fexecve` fails 4/4 on every E2/E4 guest at NEW3
  (`results/new3/E2E4.md`).
- F3 is not a D4 limit (`../DECISIONS.md:308`).
- The flip list has it (`:47`), but the criterion-6 row (`:67`) calls it "cosmetic" without counting it.
- So fixing B9 and B10 alone would not flip the verdict.

**B2. The `execstack` row is a criterion-2 BREAK that the report doesn't count.**
- With `GLIBC_TUNABLES=glibc.rtld.execstack=2`, NEW2 and NEW3 exit 127 ("cannot enable executable stack") on glibc 2.43,
  while untracked and main run (`results/new3/gateA-aarch64.md:42`).
- Criterion 2 covers "anywhere (sweep, environments, probes)" with four named exceptions (`../ROUND-2.md:430`). This isn't
  one of them.
- It exists since NEW1 (`../LOG.md:6` calls it a "known optional gap"). That clears it for criterion 3, not for criterion 2.
- The report lists it only as follow-up 14 (`ROUND-2-REPORT.md:252`), and `../DECISIONS.md:526` doesn't address criterion 2.
- It needs a fix or an explicit acceptance, and it is missing from "What would flip the verdict".

**B3. §4.5 checks are scored as passes although their rules aren't met** (criterion 6).
- **Nested trackers:**
  - The pass rule is "tasks succeed and each level records the same accesses as when run alone" (`../ROUND-2.md:235-239`).
  - fspy-cli under `vp run` is refused: rc 1, no CSV (`results/new3/integ.md`; `ROUND-2-REPORT.md:415`).
  - vp-in-vp replaced it, and the report says "the supervisor still has to confirm the substitution" (`:696`).
  - The NEW3 criterion-6 row and the flip list don't mention it.
- **Long paths:**
  - The plan includes a repo path near `PATH_MAX`, with "cache hit on rerun" as the pass (`../ROUND-2.md:242-243`).
  - A 1,008- or 1,021-byte repo root fails with `unable to open database file` before any task runs
    (`results/integ/4.5-integration.md:76`, `results/new3/integ.md`).
  - Released vp has the same limitation, so this is vp, not the backend. The report still files it under PASS "with two vp
    gaps" (`:418`) instead of listing it as an exception that needs acceptance.

### C. Doesn't change a criterion: wrong or unsupported statements

**C1. The `blocksig-threads` probes don't exercise #1117's per-thread lend** (`ROUND-2-REPORT.md:71`, `:171`; also
`results/new3/E2E4.md`, focus question 3).
- The probe blocks with `sigfillset` + `pthread_sigmask` (`../public/gateb/src/c/blocksig-threads.c:42-43`). glibc and musl
  leave the libc-internal signals out of that mask.
- #1117 lends a stack only when all 64 bits are set (`results/musl-stack/summary.md:162`, `:191`, `:224`).
- The arm64 data agrees: 512 threads give NEW3 1060 maps against 1040 untracked, "not a per-thread cost"
  (`results/gateB/arm64-gha/summary.md:265`).

So "flat from 64 to 512" doesn't show that the lend cost is bounded. The only direct measurement is `spawnstk lend 64`: +138
maps and +22.6 MiB VSZ for 64 threads, kept after they exit (musl-stack summary). B10 keeps lent stacks registered after the
blocking call, which makes it likely that more threads hold a lend than the "concurrent blockers" framing suggests.
Criterion 10 still passes on the differential, but the lend path at scale was never probed.

**C2. Criterion 4's "a superset of a 100-case sample" is wrong** (`ROUND-2-REPORT.md:65`). The 318 cases are the
differential's signal-selected cases (`results/new3/selection.json`), not a superset of the fixed seed-20261213 sample.

`DIFF.md` §3's identity check also has two weaknesses:
- **The 80-row cap.** The column "NEW2-only rows main also has" and the row categories are computed from lists capped at
  80 rows per direction (`results/new3/bin/diff.py:67-68`).
- **The stepwise diff.** The diff is done step by step (`diff.py:42-59`), so a row survives whenever its collapsed form also
  exists in both sets.

Example: AReaL c4 on x86 shows 173 NEW2-only rows, 164 of them also in main. Normalised in one step, NEW2 and NEW3 are
identical. My recomputation over all 73 residual cases:
- 33 become identical;
- no case keeps more than 7 rows that main and NEW2 have and NEW3 lacks:
  - goat c5 on arm: nested-vp startup rows;
  - zintl c1 on x86: per-run `$REPO/.tmp/w*` dirs;
  - nuxt-layerscope c5 and mpc-plus c1: already triaged.

This supports PASS, but the evidence as published doesn't show it.

**C3. "E1 27/27 real cases" leaves out a tracked-only failure** (`ROUND-2-REPORT.md:69`, `:186`).
- typestyles c1-ci on E1 x86 failed in NEW3's rerun: NEW3 1/2, NEW2 2/2, untracked 0/2. The cause is a vitest 5 s timeout
  (`results/envs/E1-x86_64.md:152`).
- The harness class is PASS, because NEW3's first run matched untracked.
- It isn't a BREAK by the harness rules, but the report should disclose it.

**C4. The bare-runner sentence** (`ROUND-2-REPORT.md:23`) is inaccurate in two ways:
- It says "Untracked and main: 0", but main wasn't run on the bare runners (B9 triage §3: untracked, pre-#1106 and NEW3
  only).
- The 4/700 and 19/700 add the unchanged probe (1/400 and 10/400) to the instrumented `sp` variant (3/300 and 9/300).

**C5. Criterion 9 on aarch64 rests on a substitution the plan doesn't define.**
- BlockNote c2-lint measured 1.295 in the lanes, which is above 1.25.
- PASS uses a solo rerun (1.208). That trigger comes from the agent brief (`../DECISIONS.md:505`), not from §7.
- It is defensible under §7's "quiet machine", because the lane drifted while the other lane prepared dify, so I keep
  PASS. It should be labelled a judgement call.
- The case is within 4% of the limit on both arches (x86 1.228).

**C6. The merge-order hazard is an inference** (`ROUND-2-REPORT.md:53-56`). "#1106 through #1118 don't fix B8" rests only
on NEW1 and NEW2. NEW3's reworked #1106 (`651953ef`) and `0f5b5292` were never measured for B8.

**C7. B10 is counted under criterion 6** (`:28-29`, `:67`), but it came from a triage variant (`noalt`), not a §4 probe.
Criterion 2 is where it belongs. This is harmless.

**C8. D4 rows are still shown as accepted** (`:67`, `:169`) although the report says D4's condition fails. D4 is one
decision with one proviso. Once B9 breaks it, the churn and nested-autodisarm D4 rows rest on the same limit and are no
longer accepted differences. Flip item 2 should say that accepting B9 means re-accepting D4 as a whole.

## 4. DECISIONS.md calls I think are wrong under ROUND-2.md

1. **`../DECISIONS.md:460` (10:51Z): A13 at NEW3 accepted as PASS with Test (musl) skipped.** `../ROUND-2.md:161` requires
   the musl job to be green, and the E1 substitute doesn't run vt_bin e2e on musl. This decides criterion 1 (A1).
2. **`:235` (19:57Z): no real cases on x86 E2/E4, "because (B) asks for steps 1–3".**
   - The guests ran under KVM (`:231`).
   - `../ROUND-2.md:306-308` allows the steps-1–3-only fallback only when `/dev/kvm` is missing.
   - Result: no real case ran on an x86 4.18 or 5.15 kernel at any build (criterion 8 coverage).
3. **`:201` and `:313`: B7 not counted against criterion 2 for NEW2,** because `vp run` measured 0/1,500.
   - Criterion 2 says "anywhere".
   - B7 reproduced at 3–6% in the embedder repro and failed vite-plus CI on the NEW2 pin.
   - This doesn't matter for NEW3, which fixes B7 (0/300 twice). NEW2's criterion-2 row (`ROUND-2-REPORT.md:283`) should
     still list it.
4. **`decisions-gateB-x86.md:21` (08:44Z): A3 at NEW3 cut to 3 runs, with no NEW1 control and no main.**
   - §2's "short check of the difference" (`../ROUND-2.md:129-130`) can justify fewer runs, but A3's pass is 6/6.
   - The call was never merged into `../DECISIONS.md`, which §0 requires for every judgement call.
5. **`:409` (10:14Z): B10 "not D4 because D4 covers programs' own altstacks".**
   - D4's first limit reads "the program's `SA_ONSTACK` handlers run on the runtime's stack" (`../ROUND-2.md:123`), without
     that restriction.
   - The sound reason is that B10 comes from #1117, and D4 covers #1106's limits. The outcome is the same.
6. **`:505`, `:509`: the solo-rerun substitution for timing** is a rule from the brief, not the plan. It is acceptable, but
   it should be recorded as a judgement call (C5).
7. **`:531` (14:00Z): criterion 4 calls the 318 cases "a superset".** It is fine as the short check, but the claim is wrong
   (C2).
8. **`:510`: a record error.** "13:55:17Z aarch64 NEW3 timing started" is wrong: the lanes started at 09:03Z
   (`results/timing/aarch64/report.md`). It changes nothing.

Checked and consistent with the plan:
- `:407` B9 classed as a blocker;
- `:308` F3 judged a FAIL on the letter;
- `:311` criterion 7 from the scan;
- `:329` the NEW3 plan as a §2 short check;
- `:486` Moltenship classed B3 without a rerun (the harness's own reruns and the order-controlled proof support it);
- `:493` erd-editor's timeout (both builds hit it, untracked 1,145 s);
- `:115` the strict A5 list (every corpus case ran in the sweep anyway).

## 5. Gaps against ROUND-2.md (including "Done means")

1. **A13 at NEW3:** the musl job didn't run, so the vt_bin e2e suite never ran on musl at the build under test.
2. **Real cases on old and mid kernels:**
   - none ran on x86 E2 or E4 at any build;
   - E2 and E4 at NEW3 reuse NEW2's real cases (`ROUND-2-REPORT.md:192`);
   - E2 on aarch64 filled 24 of 28 slots.
3. **§4.6 ENOSYS fallbacks** (`../ROUND-2.md:258-259`): only clone3's fallback ran on a real kernel, because RHEL 8.10
   backports openat2 and faccessat2 (`ROUND-2-REPORT.md:265-266`). A real image without those backports inside the
   supported range would close this under §0's real-kernel rule, for example Ubuntu 20.04 GA 5.4 or Debian 10 4.19. The
   report records it as a limit only.
4. **§4.5:** the nested-tracker substitution is unconfirmed, and a long repo root can't be cached (B3).
5. **§7 coverage:**
   - x86 timed 47 of about 69 planned cases at NEW2 (37 of round 1's 59) and only 15 at NEW3; the rest is an estimate.
   - The aarch64 NEW3 run had no NEW1 mode, although the plan's modes include NEW1 (`../ROUND-2.md:386`). So D4's check,
     "§7 NEW2/NEW1 on Go-heavy cases", was measured on x86 only.
6. **A6 table at NEW3 on x86** wasn't run as such (A1).
7. **Done means, per-environment versions:**
   - The report sends readers to §N6, which describes NEW2's environment instances.
   - At NEW3, the E1 and E3 aarch64 real cases and step 1 ran elsewhere: GitHub `ubuntu-24.04-arm`, Docker 28.0.4, kernel
     7.0.0-1020-azure (`results/envs/E1-aarch64.md`, NEW3 section).
   - The image digests exist only in the raw `runner.txt` files.
8. **Done means, §4 probe tables:** NEW3 has counts only; per-probe tables exist only for NEW2. More important, the probe
   suite runs each probe once, with 3 repeats only after a non-pass. B9 passed every single run (`ROUND-2-REPORT.md:170`),
   so the suite can't see failures at about 4%. It took 300-run repeats to find them.
9. **Scope of the NEW3 differential:** it covers 334 of the sweep's 2,779 cases (12%). That is acceptable as §2's short
   check, but criteria 3 and 5 at NEW3 rest on that sample plus the NEW2 sweep.
10. **Never probed:**
    - the per-thread lend cost at scale (C1);
    - B9's inferred silent variant, where a skipped stack scan causes heap corruption instead of a crash.
11. **Teardown (§N12):** still a placeholder, intentionally; not counted.
