# Moltenship/time c2-a11y: overlap-layout hover failures (round-2 sweep BREAK,MAIN_FAIL)

**Verdict: environment / test-suite artefact (test-order dependency), not a NEW2 behaviour change.** This is round 1's
B3 again (REPORT.md B3, `findings/B3-moltenship-test-order.txt`). The outcome follows Vitest's file order. That order
comes from the previous run's results cache, and the sweep's mode order happens to put NEW2 after a passing run both
times. It does not count against criteria 2 or 3. Suggested explained.json entry: group B3, class BREAK.

Machine: VM `rwo`, aarch64, kernel 7.0, Ubuntu 26.04. Commit 716049050d57. Runs pinned with `taskset -c 4-5`
(2 CPUs → `maxWorkers = 1`, so one Chromium page per project, as in the sweep lanes). The triage copy was re-prepped
with `lane.py prep --lane molten Moltenship__time` after lane v1 had deleted its checkout.

## 1. The sweep record already alternates
`~/exp/r2/results/Moltenship__time/c2-a11y/`, in run order (file mtimes). "Position" is overlap-layout's place among the 54 files.

| # | mode | previous run | position | result |
|---|---|---|---|---|
| 1 | untracked | (prep: no cache) | 6 | 783 passed |
| 2 | main | pass | 15 | 4 failed |
| 3 | new1 | fail | 4 | 783 passed |
| 4 | new2 | pass | 15 | 4 failed |
| 5 | untracked_r | fail | 4 | 783 passed |
| 6 | new2_r | pass | 14 | 4 failed |
| 7 | new1_r | fail | 4 | 783 passed |

Every run after a passing run fails; every run after a failing run passes. The round-2 order is untracked, main, new1,
new2, then reruns untracked_r, new2_r, new1_r. When run 1 passes, this order always lands main, new2 and new2_r in the
"after a pass" slots. So the sweep could not tell builds apart here.

## 2. Reproduction, single file (`vp test run tests/overlap-layout.a11y.tsx` in tools/a11y)
41/41 tests passed in every run, about 6 s each, so the file is deterministic on its own:
untracked 5/5, new1 5/5, new2 5/5, main 5/5, pr13 2/2, pr14 2/2, pr15 2/2.

## 3. Order-controlled full case (`vp run --no-cache a11y`, as the sweep)
Before each run, `tools/a11y/node_modules/.vite/vitest/<hash>/results.json` was restored from a saved copy.
Cache P is the cache after a passing full run; cache F is the cache after a failing one.

| run | cache | position | result |
|---|---|---|---|
| untracked | none (fresh) | 6 | 783 passed → saved as P |
| new2 | P | 14 | 4 failed → saved as F |
| new1 | P | 14 | 4 failed |
| untracked | P | 14 | 4 failed |
| main | P | 14 | 4 failed |
| new2 | F | 4 | 783 passed |
| new1 | F | 4 | 783 passed |
| untracked | F | 4 | 783 passed |

All four modes fail with cache P, with identical assertions:
- `overlap-layout.a11y.tsx:183`: `getComputedStyle(first).zIndex` is `"auto"`, expected `"10"`;
- `:431`: `eventAt(...covered)` is not `talk` after `userEvent.hover`.

All modes pass with cache F. NEW1 fails exactly like NEW2 in the same order, so this is not a NEW1 → NEW2 regression
(criterion 3).

Two extra runs (new1 and untracked with cache F) first aborted in 1 s with `Executable doesn't exist at
…/ms-playwright/chromium_headless_shell-1248/…`. Another session had replaced the shared `~/exp/tools/ms-playwright`
at 06:29 VM time. The runs were repeated with a private `PLAYWRIGHT_BROWSERS_PATH`; the table shows the repeats.

## 4. Bisect
There was nothing to bisect. pr13, pr14 and pr15 pass the single file (2/2 each). In the full case NEW1 and NEW2 behave
identically for the same file order, so no PR in #1111–#1113 changes the outcome. Full-case per-PR runs were skipped
(decisions-moltenship.md).

## 5. Mechanism
Vitest 5.0.5's `BaseSequencer.sort` runs files that failed last time first, then the rest by cached duration, longest
first. After a pass, overlap-layout (about 4 s) runs 14th in the `react (chromium)` page, after parity (82 s),
demo-parity (70 s), the scrolling, demo and registry files and dnd-kit. After a fail it runs first in that page. The
hover tests then see a different hover/z-index state in the reused page. This is suite state that leaks between files,
independent of the tracer.

Access sets, NEW1 vs NEW2 sweep runs (raw.gz, normalised):
- 6 rows appear only in NEW2: the `Mkdir`/`Write` of the 4 failure screenshots under `.vitest/attachments/`;
- 0 rows appear only in NEW1;
- there are no `/proc` rows in any mode;
- font rows: 174 in new1, 174 in new2, 172 in main;
- chrome-headless rows: 15 in new1, 15 in new2.

Chromium and Playwright reach no different `/proc`, font or sandbox path under NEW2.

## 6. Round 1
Round 1 saw the same split in reverse (new1, new2 and new_r failed; untracked and main passed). It was triaged as B3 the
same way: untracked and main after a passing run fail the same 4 tests.

## Evidence
- `round2/results/triage-moltenship/summary.jsonl`: all 37 runs (3 smoke/aborted included);
- `out/full-*.out`: full-case outputs;
- `sweep-order-and-diff.txt`;
- the scripts used: `run.py`, `phaseA/B/C.sh`, `diff.py`, `order.sh`.

The VM copy was deleted after triage.
