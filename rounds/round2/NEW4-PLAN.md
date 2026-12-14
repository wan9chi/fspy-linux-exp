# Round 2, NEW4 re-check: plan (for approval)

Status: a draft. Nothing has run, nothing has been pushed and no PR has changed. Approval for repinning the preview
from earlier rounds doesn't carry over (decision Q1).

## 1. What changed

- **NEW4 = `5a449ad8`**, the head of stack #1121 (#1118 `16b-launcher-etxtbsy`). #1106 (virtual sigaltstack) and #1117
  (thread altstack loan) are gone. The user's decisions (2026-12-13/14):
  - **B6** (Wasmtime < 48 unmaps an alternate stack it still has registered; Next.js through 16.5.1 ships it) is a
    program bug. It is out of scope and documented as a known incompatibility. B9 is gone with #1106.
  - **aarch64 musl is best effort.** B8 (musl's posix_spawn child overflows its 5 KiB stack on aarch64) is documented,
    not fixed. B10 is gone with #1117.
- **Code against the closest measured build.** Against #1118 `0f5b5292` (NEW3 minus #1117), NEW4 only takes out
  #1106's code: `altstack.rs`, the `sigaltstack` trap, the `sp()` helpers, the `stack::map` split, `altstack.rs` tests
  and the Jest e2e fixture. That is 14 files, +20/−588 lines. `sigaltstack` is no longer trapped. Each SIGSYS frame
  goes on the program's own alternate stack if it registered one, otherwise on the current stack. No thread gets a
  stack from the runtime, including the initial thread; NEW1 gave the initial thread one, NEW4 doesn't. Everything else
  (#1111–#1113 identity, #1118 ETXTBSY, D/A/B/#1104 fixes) has the same code as in NEW3.
- **Stack CI at `5a449ad8`** is green on every job, **Test (musl) included**. At NEW3 that job was skipped, which is
  why criterion 1 was INDETERMINATE.

## 1b. Blocker rule (user, 2026-12-14)

"Blockers must come from real projects." A failure that only a synthetic repro or probe triggers is a documented
limit or a follow-up, not a blocker. A probe failure becomes a blocker only if a real project (corpus case, sweep,
E1/E3 real cases, P4 repos, or the A-rows built on real tools) hits the same failure.

Applied to the items the NEW3 verdict left open:
- **`execstack` tunable:** edge-case item E from the 2026-12-11 research. It had 0 real triggers: no exec-stack ELF
  among about 300 scanned, and no use of `GLIBC_TUNABLES`. Documented limit.
- **F3 (`fexecve` comm):** only the `ident-names-fexecve` probe triggers it, and no corpus case shows it. Documented
  limit.
- **§4.5 nested tracker:** fspy-cli inside a traced task is a synthetic setup; vp-in-vp, the real-world form, passes.
  Not a blocker.
- **§4.5 long repo root (~1,000 bytes):** synthetic, and a vp limit shared with main and released vp. Documented
  limit.
- **B9/B10:** probe-triggered, and gone with #1106/#1117 anyway.

So criterion 6 ("§4 probes pass") becomes informational. Probes still run, to find regressions and point triage at
real cases.

## 2. Evidence that carries over from NEW3, and why

The code below is unchanged, so its NEW3 results stand without a rerun. Each rerun item in §3 includes a short check
that would catch a bad merge.

- §4.2 `/proc` identity (#1111–#1113), E2/E4 identity on 4.18 and 5.15, and `PR_SET_MM_MAP`.
- A6–A12 behaviour: B4 table, palot, K1, D3, noexec TMPDIR, Chromium/Firefox seccomp, vfork leak.
- B7 (#1118): rerun anyway, because it's cheap.
- The sweep (criteria 7 and 12) and the scan.

These don't carry over, because they run through signal-stack code that changed:
- all of §4.1;
- every case with threads, workers, Go, Chromium or Next.js;
- the B8 behaviour on musl (now also on the main thread);
- B6, now expected to crash again;
- timing on the trap path. NEW4 does less work per trap than NEW3 (one fewer trapped syscall, no altstack
  bookkeeping), but that is an argument, not a measurement.

## 3. Runs

Same rules as round 2: Actions in `wan9chi/fspy-linux-exp`; the shared VM `rwo`, with the Mac home unmounted while
untrusted repos run; no voidzero-dev writes except Q1. Harness mapping: `new1` = NEW3 `fb9b87d8` (reference), `new2` =
NEW4.

**Wave 0 (≈ 20 min).** Build NEW4 artifacts on Actions and on `rwo`: x86-64 and aarch64, gnu and musl, debug and
release, plus the fspy-cli test binaries. Run a smoke check for the right binary in each slot.

**Wave 1 (parallel, ≈ 1.5–2 h; the longest item sets the wall time):**

| # | What | Where | Pass / purpose |
|---|---|---|---|
| R1 | Gate A on both arches. A2: fspy suites and vt_bin e2e with ignored tests on aarch64 (CI covers x86 and x86 musl). A9 edge repros. A6, A8, A11, A12 quick re-checks. A13 = CI above | Actions arm64 + x86, `rwo` | as in ROUND-2.md |
| R2 | **B6 rows as a known incompatibility:** A1 C repro, A3 boardsesh (3 runs), A4 Jest with Next 16.4.6 / 15.5.29 and `next build`, A5's 39 Next.js-16 cases plus the corpus cases the §4.3 scan flagged | Actions x86 + arm | Not a gate. Measures B6's reach for the docs; expected near round 1's (1 of 30 repo-machine pairs, boardsesh) |
| R3 | All of Gate B §4.1, without the D4 rows. Churn, fork500, signal storms, Go, .NET, Boehm (registered and `noalt`), nested handlers on small program altstacks | Actions x86 + arm, `rwo` | Informational (§1b). Expected: as untracked, MAPS bounded, Boehm 0/300 like untracked, `noalt` 0 off-stack calls. A probe failure triggers a search for a real-project trigger in R2/R5/R6 and the sweep; only a real trigger makes it a blocker |
| R4 | Crash repro matrix, 300 runs per mode. B7 ETXTBSY. B8 popen/posix_spawn from the main thread and from a thread, on aarch64 musl (documents scope) and x86 musl (should pass; margin 0.9–3.1 KiB). B9/B10 variants | Actions | Documents the limits (§1b); none gates on its own. Expected: B7 0/300, x86 musl B8 0/300, B9/B10 0/300 |
| R5 | E1 (Alpine/musl) and E3 (bookworm/glibc): step 1 suites, probes, 27 + 11 real cases. aarch64 musl is reported as best effort | Actions containers | x86 E1, E3 both arches: no BREAK/CRASH_SIG from NEW4. aarch64 E1: list what B8 breaks, for the docs |
| R6 | Differential, NEW3 → NEW4. The NEW3 selection (171 cases, seed 1117) plus every Next.js and worker-thread case. 14 shards sized by NEW3 durations, longest first, smoke-tested first, per-mode timeout raised to 1800 s (erd-editor) | Actions, ≤ 14 jobs | Criteria 2–5 and 10. NEW4-only BREAK/CRASH_SIG has to be B6 (Next.js SWC/Wasmtime signature) or aarch64-musl B8; anything else is a blocker |
| R7 | (Needs Q1.) Repin vite-plus PR 3113 to `5a449ad8`, toggle `preview-build`, rerun failed jobs only. Then P4 on 4 targets (arm64-musl best effort) and the integration checks (A8/A12, cold-start race, B7 at vp level, smoke cache) | voidzero-dev/vite-plus (one push), Actions, `rwo` | Criteria 11 and A10. 0 false hits; ≥ 40 valid repos per arch on gnu/x64-musl |
| R8 | (Optional, Q4.) Gate B §4.1 on the stopped lima VMs `r2-rocky8` (4.18) and `r2-u2204` (5.15) | Mac | Older x86 `rt_sigreturn` ordering; no lend code left, so low risk |

**Wave 2 (after R1/R3 leave `rwo` quiet, ≈ 1 h; Q3):** timing confirmation. The 15 costliest cases from NEW3's
reruns, BlockNote c2-lint first, NEW4 against main. On `rwo` (aarch64), and on a new codespace on
`wan9chi/fspy-linux-exp` for x86, deleted afterwards. Pass: criterion 9 on both arches with no case above 1.25. NEW3's
full-set figures stand as the upper bound (x86 1.026, aarch64 1.016).

**Wave 3 (≈ 1 h):**
- Report. A NEW4 verdict section and §10 table; NEW3 moves under history.
- One independent xhigh check of the verdict against §10, given the report and the results only.
- Teardown, as in round 2.

**Total ≈ 4–4.5 h wall time** on the recommended path. The minimal path is about 2.5 h: skip R8 and Wave 2, and cut R6
to the Next.js, worker-thread and signal-heavy cases (about 60).

## 4. Document edits

These are local files in `$EXP`; there are no GitHub writes.

- **ROUND-2.md:**
  - D4 obsolete.
  - §4.1 loses the D4 rows.
  - Criterion 2 gains two exclusions next to S1/K1/D3:
    - **B6**: a program that unmaps its own registered alternate stack, i.e. Wasmtime < 48 / Next.js ≤ 16.5.1;
    - **B8 on aarch64 musl** only.
  - Criterion 8 gets the same two.
  - Criterion 6 becomes informational under the blocker rule (§1b), and the rule goes into §10's preamble.
  - `execstack`, F3 and the two §4.5 items are listed as documented limits.
  - Criterion 11 marks arm64-musl best effort.
  - A1/A3/A4/A5 move from "must pass" to "measure reach".
- **The user's decisions** are logged in DECISIONS.md with their quotes.
- **Report:** NEW4 becomes the build under test. B9/B10 are marked "removed with #1106/#1117"; B6/B8 are marked as
  documented limits.
- **Drafted, not applied:** README/changelog lines for B6 and aarch64-musl B8. They need the PR owner's go-ahead.

## 5. Decisions needed from you

1. **Q1, preview repin:** may I push the repin commit to vite-plus PR 3113's branch (pinned to `5a449ad8`), toggle
   `preview-build` and rerun failed jobs? Without it, R7 (criteria 11, A10) can't run on NEW4.
2. **Q2:** resolved by the blocker rule (§1b): `execstack`, F3 and the §4.5 items become documented limits.
3. **Q3, timing:** run Wave 2 (recommended, about 1 h), or rest criterion 9 on NEW3's numbers plus the
   less-work-per-trap argument?
4. **Q4, scope:** run R8 (old kernels, about 40 min on the Mac), and do the full R6 or the reduced one?

## 6. Effort and agents

As in round 2: supervisor at medium, high for verdicts and teardown. Agents:
- R1+R3 (high, triage-heavy);
- R2+R4 (medium);
- R5 (medium);
- R6 (high);
- R7 (medium);
- timing (medium);
- report (high);
- one xhigh check at the end.

Agents report only results, failures or decisions.
