# P4 extension: t3code cached test tasks (local cache only)

All times UTC, 2026-12-13. Agent `t3code-cached`. Judgement calls: `round2/decisions-t3code-cached.md`.

## Verdict
**PASS on linux-x64-gnu and linux-arm64-gnu.** 1119 cached test groups per target, four runs each:
- no false hit;
- every miss explained;
- `tracking incomplete` never appears, neither in the run output nor as `TrackingIncomplete` in any summary.

No findings file was written.

## What ran
- **Build under test:** the NEW2 preview `vite-plus@0.0.0-commit.30d9196d72264e125a9e0c0f9ae45c9e80fc9f09` (vite-task
  `03fbfbff`) from `https://registry-bridge.viteplus.dev`, pinned the same way as in P4. Every lane recorded that
  installed version and its gnu binding (`vite-plus-linux-{x64,arm64}-gnu`).
- **Local cache only:** `VP_REMOTE_CACHE*` removed from the environment, no credentials file. The config's
  `cache.remote` is only added when `remoteCacheUrl()` finds one, and none was set.
- **Repo:** pingdotgg/t3code `7d13649477b8700a1842f553dd275f12e57017c2`. Toolchain: Node 26, pnpm 12.14.0,
  `libsecret-1-dev` + `pkg-config` installed, Chromium headless shell as in t3code's CI.
- **Where:** GitHub Actions, public `wan9chi/fspy-linux-exp`, workflow `.github/workflows/t3c.yml`, driver
  `t3c/t3c.py`. Runners: `ubuntu-24.04` (x64) and `ubuntu-24.04-arm`. Run **49057592064**: 10 lanes, all succeeded.
  Pilot 49056923990 (x64 packages only) checked the harness and is not counted.
- **Lanes per arch:**
  - `server-1..4`: t3code CI's own invocation, `test:cached -- --shard i/4 --concurrency 4 --uncached
    apps/server/integration/transferBudgetV2.integration.test.ts apps/server` (568 files, 1 uncached).
  - `packages`: every test under `packages/` (552 files).
  - Not covered: apps/web, apps/mobile and apps/desktop (decision log).
- **Runs** (groupSize 1, so one cached group per test file, with `input: [{auto: true}, !…vite, !…vitest-cache]`,
  `output: []`):
  1. `node scripts/test-cached.ts …`, which is what `pnpm test:cached` runs.
  2. `vp run -vv --concurrency-limit 4 test-cache` with T3_CACHED_TESTS built from run 1's file list. Group names are
     the sha256 of the file list, so they are the same groups.
  3. As run 2, after appending a comment to one test file in the lane.
  4. As run 2, after appending a comment to `packages/shared/src/usageMerge.ts`.
- `VP_RUN_BAIL=false` in every run, so a failing group can't cancel the others. Per-group results come from each run's
  `last-summary.json`. With `-vv`, these carry each entry's recorded inputs.

## Per-target results (cached groups)
| target | run 1 miss | run 2 hit / miss | run 3: only the edited group missed | run 4 misses = recorded readers | false hits | tracking incomplete |
|---|---|---|---|---|---|---|
| linux-x64-gnu | 1119 / 1119 | 1051 / 68 | yes, 5 of 5 lanes | 9 = 9 | 0 | 0 |
| linux-arm64-gnu | 1119 (1 failed) | 1049 / 70 | yes, 5 of 5 lanes | 9 = 9 | 0 | 0 |

Per lane (x64 | arm64, identical except where shown):

| lane | files | run 1 | run 2 | run 3 | run 4 |
|---|---|---|---|---|---|
| packages | 552 | 552 miss | 552 hit | 1 miss | 3 miss |
| server-1 | 141 | 141 miss | 141 hit | 1 miss | 0 miss |
| server-2 | 142 (1 uncached) | 141 miss | 141 hit | 1 miss | 3 miss |
| server-3 | 142 | 142 miss | 142 hit | 1 miss | 2 miss |
| server-4 | 143 | 143 miss / 142 + 1 failed | 68 / 70 miss | 1 miss | 1 miss |

Wall times: run 1 took 177–462 s per lane; runs 2–4 took 2–108 s.

## Every miss explained
- **Run 1:** all `NotFound`.
  - On arm64, `apps/server/src/orchestration-v2/CheckpointRollbackService.taskFolder.test.ts` failed one case
    (`CheckpointRollbackExecutionError`). It is not cached, so it missed (`NotFound`) in run 2, passed, and hit in
    runs 3–4. It passed on x64. Treated as a test flake.
- **Run 2, server-4** (68 misses on x64, 69 + the flake on arm64): every one has the single change
  `apps/server/tmp` **added**.
  - `src/provider/acp/AcpSessionRuntime.processTree.test.ts` creates `process.cwd()/tmp` (= `apps/server/tmp`, which
    is gitignored) during run 1.
  - The groups that ran before it recorded the path as missing. The ~70 that ran after it recorded an empty folder,
    and those hit.
  - This is a correct invalidation caused by a test writing into the checkout. Run 3 hits all of them.
- **Run 3:** in each lane, exactly the edited test's group missed. Its only change was `ContentModified` on that file:
  - packages: `packages/client-runtime/src/errors/errorTrace.test.ts`;
  - server-1: `src/mcp/toolkits/worktree/handlers.test.ts`;
  - server-2: `src/persistence/RepositoryErrorCorrelation.test.ts`;
  - server-3: `src/environment/DirectEndpoints.test.ts`;
  - server-4: `src/orchestration-v2/NativeChildWorkQuery.test.ts`.
- **Run 4:** the misses are exactly the 9 groups whose recorded inputs list `usageMerge.ts`, the same on both arches.
  Each changed only `packages/shared/src/usageMerge.ts`, plus its `apps/server/node_modules/@t3tools/shared/…` symlink
  path in two groups.
  - packages: `usageFormat.test.ts`, `usageMerge.test.ts`, `client-runtime/src/work-log/presentation.test.ts`;
  - server: `usage/UsageService.test.ts`, `cli/app.test.ts`, `peer/PeerThreadRelay.test.ts`, `ws.test.ts`,
    `orchestration-v2/boundedSnapshotTransport.test.ts`, `observability/DefectReporter.test.ts`.

## False-hit check against the import graph
A static value-import closure (`t3code-cached/scripts/importgraph.py`, `closures-static.json`) finds 19 tests that
reach `usageMerge.ts`:
- **9** are the recorded readers above, and all of them missed.
- **1** is the uncached `transferBudgetV2.integration.test.ts`.
- **9** hit in run 4, which made them false-hit candidates:
  - `cli/pair`, `triage`, `connect`, `environment`, `policy`, `project`, `theme` and `feedback` reach the file only
    through `cli/server.ts` → `` yield* Effect.promise(() => import("../server.ts")) ``. That `import()` only runs
    when the server command starts.
  - `cli/deferredImports` replaces `../server.ts` with a `vi.mock` factory.

**Strace oracle.** Workflow `t3c-strace.yml`, runs 49058853536 (arm64) and 49058856590 (x64). It runs each of the 9
tests with plain `vp test run`, so no `vp run` and no fspy, under `strace -f -e trace=%file,%desc`.
- **On both arches, none of the 9 touches** `usageMerge.ts`, `usageFormat.ts` or `usage/UsageService.ts`: 0 syscalls.
- **Positive control:** `usage/UsageService.test.ts` opens all three.

So the 9 hits are correct, and **0 false hits** remain.

## Evidence
`round2/results/p4/t3code-cached/`:
- `raw/49057592064/t3c-<arch>-<lane>/t3c-out/<lane>/`: `record.json`, `run{1..4}.summary.json[.gz]`, `run*.txt[.gz]`,
  `install.log`;
- `raw/strace/<run>/…/strace.json` and the traces;
- `raw/49056923990/` (pilot);
- `analysis.json`;
- `scripts/` (`analyze.py`, `importgraph.py`, `closures.py`, `path.py`).
