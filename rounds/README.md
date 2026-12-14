# fspy Linux backend: real-world readiness rounds

Records of the two rounds that judged whether the new fspy Linux backend (a freestanding launcher plus a seccomp
`SIGSYS` handler, replacing `LD_PRELOAD`) can ship as `vp run`'s file-access tracker. The stack was
voidzero-dev/vite-task #1103, later #1121, and was merged on 2026-12-14.

| Round | Build under test | Verdict | Start here |
|---|---|---|---|
| 1 (2026-12-11/12) | `e6699521` | not ready: B6, B4, B2 | [`round1/RESULT.md`](round1/RESULT.md), [`round1/REPORT.md`](round1/REPORT.md) |
| 2 (2026-12-13/14) | NEW4 `5a449ad8` | ready to ship; B6 and aarch64-musl B8 as documented limits | [`round2/ROUND-2-REPORT.md`](round2/ROUND-2-REPORT.md) |

- `ROUND-2.md`: round 2's plan, with the NEW4 amendments. `round1/PLAN.md` is round 1's.
- `DECISIONS.md`: every judgement call of both rounds, and the user's decisions. Round 2's per-agent decision logs are
  `round2/decisions-*.md` and `round2/merged-decisions-*.md`.
- `round1/`: report, plan, timeline, explained MISS groups, findings, triage scripts, per-repo overrides, and the
  aggregate tables (`results/agg/`: per-case classes and MISS groups).
- `round2/`: report, NEW4 re-check plan, verdict checks, timeline, findings, repros, probes, scan and environment
  scripts, and per-phase summaries under `results/` (Gate A, Gate B, sweep, environments, integration, P4, timing).

The harness these used is at the repository root (`harness/`, `harness2/`, per-phase directories, `.github/workflows/`).
Raw traces and full logs are not kept here. Paths in these files are rewritten: `$EXP` is the experiment's home on the
driving machine, `$VM_HOME` the home directory in the Linux VM, `$VITE_TASK` a vite-task checkout.
