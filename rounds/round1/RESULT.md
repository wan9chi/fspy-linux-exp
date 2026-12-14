# fspy Linux real-world round 1: result (2026-12-12)

Full report: `REPORT.md` (decisions in `../DECISIONS.md`, timeline in `LOG.md`, evidence in `findings/`).

Verdict: not ready to ship in `vp run`. Criterion 1 fails: B6 (thread freeing its sigaltstack without SS_DISABLE
crashes at exit; Wasmtime in @next/swc makes `next build` segfault; both arches), B4 (/proc/<pid>/exe and comm show the
launcher), B2 (32-bit ENOEXEC; main also broken). B5 → known incompatibility K1 (Landlock exec; main runs it untracked).
Criteria 2–6 pass: 40 MISS all explained, overhead geomean new/main 1.016 (58 cases, max 1.188), no MAPS growth, P4 0
false hits/misses, 160 aarch64 / 286 x86-64 passing repos.
