# Preview build: vite-plus with vite-task pinned to NEW2

All times UTC, 2026-12-12.

## Result
- **Published.** Version string: **`0.0.0-commit.30d9196d72264e125a9e0c0f9ae45c9e80fc9f09`**
- PR: voidzero-dev/vite-plus#3113, branch `chore/preview-vite-task-rebuildable-cache-rules`, head **`30d9196d72264e125a9e0c0f9ae45c9e80fc9f09`**
  (commit `chore: pin vite-task to 03fbfbff (fspy stack #1113)`, parent `0f3dcd277`, a fast-forward push; the branch
  was 0 commits behind vite-plus main, so no merge).
- vite-task rev in `Cargo.toml`: `03fbfbff01b0466cd7bffbfae65dc12c4fc78e9a` on all 11 `vite-task.git` deps (fspy, vt,
  vt_casefold, vt_path, vt_powershell, vt_pty_terminal_test, vt_pty_terminal_test_client, vt_select, vt_snapshot_test,
  vt_str, vt_workspace). `Cargo.lock` diff: vite-task crate sources only, plus `fspy_nostd` now depending on the already
  locked `wincode 0.6.3`. No other crate moved (oxc-node `9030d292` and rolldown `ba05c345` checkouts matched
  `.upstream-versions.json`).
- No code adaptation: NEW1 → NEW2 changes no `pub` item in `crates/fspy/src` (only `linux/mod.rs` internals) and no
  task-config schema, so `crates/vp_command` and `packages/cli/src/run-config.ts` are unchanged.

## Published Linux targets (bridge, all HTTP 200 at 17:15:52Z)
| package | status |
|---|---|
| `@voidzero-dev/vite-plus-linux-x64-gnu` | 200 (os linux, cpu x64, libc glibc) |
| `@voidzero-dev/vite-plus-linux-arm64-gnu` | 200 |
| `@voidzero-dev/vite-plus-linux-x64-musl` | 200 |
| `@voidzero-dev/vite-plus-linux-arm64-musl` | 200 |

That is every Linux package vite-plus publishes: the published `vite-plus` manifest's `optionalDependencies` list
exactly darwin-arm64, darwin-x64, linux-arm64-gnu, linux-arm64-musl, linux-x64-gnu, linux-x64-musl, win32-x64-msvc,
win32-arm64-msvc (all 200), matching `napi.targets` in `packages/cli/package.json` and the 8 build jobs.
**No 32-bit Linux package:** not in the manifest or the napi targets; `vite-plus-linux-ia32-gnu` and
`vite-plus-linux-arm-gnueabihf` return 404.

Also 200: `vite-plus`, `@voidzero-dev/vite-plus-core` (vite-plus depends on it as `vite`).

## Missing packages
- `@voidzero-dev/vite-plus-test`: 404 on the bridge. Expected: it is not a package in this vite-plus tree any more
  (`packages/` = cli, core, create-vite-plus, prompts, tools) and `vite-plus` depends on upstream `vitest@5.1.2`.
- Nothing else expected is missing.

## Local checks before the push (Mac, 16:40–16:49Z)
- `cargo check --workspace --all-targets`: pass.
- `cargo shear`: exit 0; only 7 pre-existing `doctest_disabled_with_doctests` warnings (rolldown*, vp_migration,
  vp_pm_cli); no unused dependency.
- `cargo test -p vite-plus-cli --lib`: 82 passed, including `run_config_types_in_sync`.

## Timeline
- 16:49:27Z pushed `30d9196d`. 16:49:45Z removed and re-added `preview-build`.
- Publish preview build run 48999935084: started 16:49:45Z, all 8 binding builds + Pack succeeded, finished 17:10:10Z.
- Register preview build run 49002038189 (workflow_run): success at 17:15:31Z.
- Bridge 200 for vite-plus and vite-plus-core seen by the poller at ≤17:11:28Z; full package check 17:15:52Z.
- Scratch install on the Mac 17:17Z: `~/scratch/preview-install-new2` (own `pnpm-workspace.yaml` with `packages: ["."]`,
  `mise.local.toml` node 24 + pnpm 12), `pnpm add vite-plus@0.0.0-commit.30d9196d…` with the bridge registry: resolved
  (79 packages); the lockfile lists all 8 platform bindings at the preview version; only the darwin-arm64 binding was
  downloaded. No binary was run.

## CI outcome per job on 30d9196d (checks of the labeled-event runs)
Publish preview build (48999935084): Compute preview metadata, Build × 8 (x86_64/aarch64 linux gnu/musl, x86_64/aarch64
apple-darwin, x86_64/aarch64 pc-windows-msvc), Pack preview packages: **all pass**. Reruns: **none needed**.

CI (48999935088): 22 jobs pass (Lint, Test Windows / macOS / Linux x64 musl, CLI E2E × 4, CLI snapshot Linux × 3 and
Windows × 3, build jobs, Cert-less image E2E, detect-changes). Failures:
- **`Test (namespace-profile-linux-x64-default, x86_64-unknown-linux-gnu)`: FAIL.** `vp_command`
  `test_run_command_with_fspy`: `Text file busy (os error 26)` from the first fspy-traced spawn. Not a pin/API issue:
  a race in the new Linux backend's launcher materialization, reproduced on the VM (NEW2 3–6 %, NEW1 9 %, main 0 %).
  See `round2/findings/E1-etxtbsy-first-launch.md`. Log: `round2/logs/preview/fail-linux-x64-test.log`.
- `CLI snapshot test (aarch64-apple-darwin, shard 1/3, 2/3, 3/3)`: FAIL, pre-existing. They fail in
  `Build upstream TypeScript packages` (`pnpm build-types-roll && pnpm build-types-check`) before any vite-task code
  runs; the previous head 0f3dcd277 (NEW1) failed identically (run 48847596113).
- `done`: FAIL (aggregates the above).

Other workflows: Native Binary Size (8 jobs) pass; Semgrep pass; Socket Security × 2 pass; Workers Builds pass;
**Security Analysis FAIL**: cargo-deny RUSTSEC-2026-0620 on `curve25519-dalek 4.1.3`, which is identical in vite-plus
main's lock and untouched by the repin (optional check).
Ignored: CI run 48999909830 (push event), cancelled by the relabel's run; its `done` failure and 6 cancelled jobs are stale.

Reruns done: none (no transient failures in the publish build; CI failures were not transient).

## Evidence
`round2/logs/preview/`: `check.log`, `clitest.log`, `checks-final.json`/`.tsv`, `fail-*.log`, `scratch-install.log`,
`scripts/watch.sh`. Repro sources: `round2/results/preview/repro/`. VM binaries: `~/exp/r2/tmp/preview/bin/`.
