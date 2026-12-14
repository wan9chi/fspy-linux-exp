# Round-2 differential re-sweep: harness, queues, launch (agent `harness`)

Prepared 2026-12-12, not launched. Everything below waits for the supervisor's GO (after Gate A).

## What is where

- Harness: public repo `wan9chi/fspy-linux-exp`, dir `harness2/` (round 1's `harness/` unchanged), workflow
  `.github/workflows/exp2.yml`. Commits 5350267, f99d7aa, ae66a0b, 8e01eee, 4aabd6f.
  - modes `untracked, main, new1, new2` in that order; `new1` = `fspy-cli-new1` (NEW1 e6699521), `new2` =
    `fspy-cli-new2` (NEW2 03fbfbff), `main` = `fspy-cli-main` (1e28c757).
  - BREAK rerun: if new1 or new2 exits differently from untracked, run untracked_r, new2_r, new1_r once.
    `runs.json` `break_verdict` = NEW2's verdict, `new1_verdict` = NEW1's.
  - `analyze.py`: round 1's rules; BREAK/FLAKY, CRASH_SIG, MAPS, SLOW judged on new2; `result.json["new1"]["classes"]`
    = what NEW1 alone would get (CSV column `n1_classes`). MISS/EXTRA/NOISE unchanged (NOISE = new1 xor new2).
  - per-lane run tags `<lane>-<pid>-<time>-<mode>`, the task's exit status parsed from fspy-cli's summary line,
    TMPDIR `$EXP/tmp/<lane>` cleaned before and after every repo, free-space check before every repo (prune, then
    wait), prune guard `guard.sh` started with the lanes, `MANIFEST` + `verify-copy.sh` (size + sha256; `lane.sh`
    and `start-lanes.sh` refuse to start on a mismatch; `exp2.yml` checks after checkout and after the copy).
  - queue entries may carry `variant` (results dir `<slug>~<variant>`), `node` (Node 26 pass) and `cases` (A5).
  - overrides ship in `harness2/overrides/` and apply on every machine (checked: nothing private).
- Queues (`harness2/queues/`, built by `make-queues.py` from round-1 results + the scans' JSON; summary in
  `queues/queues.json`):

  | file | machine | entries |
  |---|---|---|
  | `vm.jsonl` | VM lanes | 10 A5-only entries (prio -1; 4 ran, 6 retired), then 189 round-1 VM repos (prio 0: 55, 1: 35, 2: 82, setup-failed: 17), Node 26 pass (20) before the setup-failed tail |
  | `a5-x86.jsonl` | (retired, not used) | A5-only: 17 repos, 21 cases |
  | `x86.jsonl` | Actions ubuntu-24.04 | 335 round-1 Actions + codespace repos (prio 0: 93, 1: 77, 2: 132, setup-failed: 33) + Node 26 pass (20) |
  | `arm.jsonl` | Actions ubuntu-24.04-arm | the 189 VM repos (no Node 26 pass): full overlap with the VM |
  | `smoke*.jsonl` | smoke only | cloudflare/cloudflare-os-workshop (+ `~node26`, `~a5`) |

  Prio 0 = Next.js builds (round-1 traces read `next/dist/build`), B6 scan (flagged, next16 strict/broad, next15+swc),
  process-lookup scan (inside/outside-tree/unclear hits, round-1 trace evidence; AReaL-Harness is prio 0 on the VM,
  all its cases); prio 1 = tsgo, builds running esbuild's binary or rolldown/rspack/swc; prio 2 the rest.
  Commits are the SHAs round 1 ran. Rebuild: `python3 -I public/harness2/make-queues.py results public/harness2/queues
  --scans round2/results/scans --signals-cache round2/results/harness/r1-signals.json` (then `manifest.py`, commit).
- Mac helpers (`round2/results/harness/bin/`): `sync-vm2.sh [QUEUE]` (copy + verify harness, install queue),
  `watch-runs.py [--vm-lane-log GLOB] RUN_ID...` (Monitor source: job state changes, failed steps, VM lane events,
  30-min stall line; exits when all finished), `collect-gha.sh RUN_ID MACHINE [DEST]` (download, extract, merge).

## A5 (update 17:15Z): A5-only entries retired

The `~a5` entries ran only the listed cases, so cases needing earlier cases' outputs failed untracked (BlockNote
c5-build-site). The remaining VM `~a5` entries are claimed by lane `retired-a5` in `~/exp/r2/claims.jsonl`; the
`~a5` dirs that ran (dify, BlockNote, kaneo, boardsesh) carry `INVALID_A5` and compare-rounds skips every `~a5` dir.
`a5-x86.jsonl` is not used. A5 comes from the full-repo sweep results (all A5 repos are prio 0 on the VM and x86):
```
python3 -I public/harness2/a5-from-sweep.py round2/results/scans/b6-scan.json results round2/results/harness/a5 vm=$R/vm x86=$R/x86
```
-> `a5/a5.md`, `a5.json`: per case PASS (same classes as round 1, EXTRA/MISS_KIND/SLOW ignored; boardsesh
c1-typecheck must be PASS under NEW2), FAIL, INCONCLUSIVE (ENV_FAIL/skipped), PENDING; overall PASS/FAIL/INCOMPLETE.

## Launch (after GO)

All commands from the Mac, cwd `$EXP`.

VM (2 lanes v1 = CPUs 0-1, v2 = CPUs 2-3; driver CPUs 6-7; A5 first, then the sweep):
```
round2/results/harness/bin/sync-vm2.sh                    # copies + verifies harness, installs queues/vm.jsonl
bin/vm 'bash ~/exp/r2/harness/start-lanes.sh'             # verify, prune guard, WANT_LANES, start v1 v2
bin/vm 'bash ~/exp/r2/harness/lanes-ctl.sh status; tail -n 2 ~/exp/r2/logs/lane-v*.log'
bin/vm 'bash ~/exp/r2/harness/lanes-ctl.sh ensure'        # restart dead lanes (put this in the watcher, every 10 min)
```
Raise to 3 lanes (v3 = CPUs 4-5):
```
bin/vm 'cd ~/exp/r2 && python3 -I -c "import json;p=\"machine.json\";d=json.load(open(p));d[\"lanes\"][\"v3\"]=\"4-5\";json.dump(d,open(p,\"w\"))" && bash harness/lanes-ctl.sh ensure'
```
Stop after the current repo: `bin/vm 'touch ~/exp/r2/STOP'`; pause: `touch ~/exp/r2/PAUSE`; kill one lane:
`bin/vm 'bash ~/exp/r2/harness/kill-lane.sh v1'`. Results: VM `~/exp/r2/results/<slug>[~a5|~node26]/`, logs
`~/exp/r2/logs/lane-v*.log`, `guard.log`, `prune-store.log`; TMPDIR `~/exp/r2/tmp/<lane>`, clones
`~/exp/r2/lanes/<lane>/work/`. Tools: `~/exp/tools` (Node 20/22/24/26, bun, corepack, pnpm store).
Thresholds (`~/exp/r2/machine.json`): no new repo below 10 GB free (prune, then wait), guard prunes below 14 GB,
a mode doesn't start below 5 GB and is killed below 2.5 GB (round 1's).

Actions (one lane per shard on CPUs 0-1, lane names x<i> / a<i>; account limit 20 concurrent jobs, extra jobs queue):
```
gh workflow run exp2.yml -R wan9chi/fspy-linux-exp -f runner=ubuntu-24.04-arm -f queue=harness2/queues/arm.jsonl -f shards=6 -f budget_minutes=270
gh workflow run exp2.yml -R wan9chi/fspy-linux-exp -f runner=ubuntu-24.04 -f queue=harness2/queues/x86.jsonl -f shards=12 -f budget_minutes=270
gh run list -R wan9chi/fspy-linux-exp -w exp2.yml -L 3 --json databaseId,createdAt,status
```
Sizes: round 1's x86 repos took ~55 lane-hours (Actions 38.7 + codespace 16.5), the VM list ~22. (A5-only Actions dispatch retired.)

Watch (Monitor): `python3 -u round2/results/harness/bin/watch-runs.py --vm-lane-log '~/exp/r2/logs/lane-v*.log' <RUN_ID>... 2>&1 | grep --line-buffered .`
(re-arm every 30 min). Second wave for unfinished entries:
`python3 -I public/harness2/remaining-queue.py public/harness2/queues/x86.jsonl public/harness2/queues/x86-wave2.jsonl round2/results/harness/r2/x86`
then commit the file and dispatch with `-f queue=harness2/queues/x86-wave2.jsonl`.

## Results, comparison, aggregate

```
R=round2/results/harness/r2
round2/results/harness/bin/collect-gha.sh <A5_RUN> x86      # -> $R/x86/<slug>~a5, meta in $R/x86-meta/<run>/<shard>/
round2/results/harness/bin/collect-gha.sh <X86_RUN> x86
round2/results/harness/bin/collect-gha.sh <ARM_RUN> arm
mkdir -p $R/vm && rsync -a -e "ssh -F $HOME/.lima/rwo/ssh.config" lima-rwo:exp/r2/results/ $R/vm/
python3 -I public/harness2/compare-rounds.py --r1 results --explained explained.json --out round2/results/harness/compare vm=$R/vm x86=$R/x86 arm=$R/arm
python3 -I public/harness2/analyze.py aggregate round2/results/harness/agg $R/vm $R/x86 $R/arm
```
`compare/summary.md`: aggregate table per machine (verdict counts), class counts r1 / r2 NEW2 / r2 NEW1, then lists:
FIX_REGRESSION (round-1 PASS, NEW2 has BREAK/CRASH_SIG/FLAKY/MAPS, NEW1 in the same run doesn't: blocker candidate),
DRIFT (NEW1 shows it too), ENV_FAIL_NEW (drift list, incl. setup failures), MISS_NEW / MISS_CANDIDATE (triage),
MISS_MATCHED (every MISS row has a round-1 shape in the same case, any machine; group from explained.json; G1 =
MISS_KIND), FIXED (e.g. B6 boardsesh: `FIXED:CRASH_SIG(new1 still)`), NOT_RUN. `compare.csv` has one row per case
(variant column for `a5` / `node26`; `~node26` compares with the repo's Node-24 round-1 result).
Round-1 references: vm and arm -> round-1 VM; x86 -> the entry's `r1_machines` (Actions, else codespace).
Self-test: round-1 results compared with themselves give 0 regressions and all 33 MISS cases (VM 10, Actions 23)
MISS_MATCHED to their groups. Before aggregating final numbers, reclassify with the final analyzer
(`python3 -I public/harness2/analyze.py case <slug dir>/<case>`: uses the repo's ctx.json and the stored symlink
sets, which only grow), as round 1 did.

## Smoke (not counted)
Repo cloudflare/cloudflare-os-workshop (pinned 7478a241; c1-build `vp run -r build`, c2-test), all 4 modes, plus
the same repo as `~node26` (Node v26.15.0) and as an A5-style entry (`~a5`, `cases: [c2-test]`). Results in
`round2/results/harness/smoke/{vm,x86,arm}`, comparisons in `smoke/compare-{vm,x86,arm}/`.

| where | run | outcome | compare-rounds |
|---|---|---|---|
| VM rwo (aarch64, kernel 7.0), lane s1, `EXP=~/exp/r2/smoke` | 16:58-17:03Z | repo 17 s, node26 13 s, a5 14 s (c2-test only; the listed unknown case `c9-missing` recorded in `missing_cases`); every case PASS,MISS_KIND,EXTRA; NEW1 PASS | 5 cases `same` |
| Actions ubuntu-24.04 run 49000940685 (AMD EPYC 7763, 4 vCPU, kernel 7.0.0-1020-azure, 89 GB free) | build 2m43s (cold), shard 1m50s | repo 29 s, node26 26 s, all PASS,MISS_KIND,EXTRA | 4 `same` (ref: round-1 Actions) |
| Actions ubuntu-24.04 run 49001518516 (`smoke-a5.jsonl`) | build 15 s (cache hit), shard 1m40s | `~a5` ran c2-test only, PASS,MISS_KIND,EXTRA | `same` |
| Actions ubuntu-24.04-arm run 49000943724 (**Neoverse-N2**, 4 vCPU, `sve sve2 svebf16 svei8mm ...`, kernel 7.0.0-1020-azure, 111 GB free) | build 1m31s, shard 2m09s | repo 23 s, node26 19 s, all PASS,MISS_KIND,EXTRA | 4 `same` (ref: round-1 VM) |

Checked on each machine: verify-copy ok (38-40 files), the three binaries' SHAs in `_machine-<shard>.txt`
(`BUILDS.txt`: new2 03fbfbff, new1 e6699521, main 1e28c757), the guard started and logged its heartbeat, TMPDIR and
clones removed after each repo, artifacts downloaded and merged by `collect-gha.sh`. `ubuntu-24.04-arm` is available
to the public repo (E5: Neoverse-N2 with SVE/SVE2). The prune path itself didn't fire (disk was ample everywhere);
it is round 1's prune-store.py, unchanged.
