# Preview build: vite-plus with vite-task pinned to NEW4

All times UTC as GitHub reports them, 2026-12-13. Written by the new4-preview agent.

## Result
- **Published.** Version string: **`vite-plus@0.0.0-commit.c2045d237c147f6c7165fb377edbe42f866923f0`**
  (`vite: npm:@voidzero-dev/vite-plus-core@0.0.0-commit.c2045d237c147f6c7165fb377edbe42f866923f0`,
  registry `https://registry-bridge.viteplus.dev`).
- PR voidzero-dev/vite-plus#3113, branch `chore/preview-vite-task-rebuildable-cache-rules`, head
  **`c2045d237c147f6c7165fb377edbe42f866923f0`** (`chore: pin vite-task to 5a449ad8 (fspy stack #1121)`), parent
  `92f0572a` (the NEW3 preview). One fast-forward push. vite-plus main was **not** merged (the PR stays BEHIND main),
  so apart from the pin the vite-plus tree is the same as the NEW3 and NEW2 previews'.
- vite-task rev: `5a449ad8a2005510ae672eedb297c40a2f83d732` on all 11 `vite-task.git` deps in Cargo.toml.
  `cargo update -p fspy`: `Cargo.lock` changes only the 38 vite-task crate source lines; no other crate moved
  (diff 49+/49-, the same shape as the NEW3 repin).
- No code adaptation needed: fb9b87d8..5a449ad8 changes only `fspy_elf_loader` (sigsys altstack code removed),
  `crates/fspy/tests/altstack.rs` (deleted), a vt_bin e2e fixture, `packages/tools/package.json` and the pnpm lock.
  No Cargo manifest changes and no pub item that vite-plus uses.
- Local check before the push (Mac): `cargo check --workspace --all-targets` pass.

## Timeline
- 17:36:29Z pushed `c2045d23`; 17:36:50Z removed and 17:36:55Z re-added `preview-build`.
- Publish preview build run **49141544595** (attempt 1): Compute preview metadata, Build x 8 (x86_64/aarch64 linux
  gnu/musl, x86_64/aarch64 apple-darwin, x86_64/aarch64 pc-windows-msvc), Pack preview packages: **all pass**, finished
  18:07:07Z. Reruns: **none needed**.
- 18:08:21Z bridge returns 200 for `vite-plus`, `@voidzero-dev/vite-plus-core` and all four Linux bindings; darwin-arm64,
  darwin-x64, win32-x64-msvc and win32-arm64-msvc also return 200. The published `vite-plus` manifest's
  `optionalDependencies` list exactly those 8 bindings, all at the preview version.

## PR CI on c2045d23
- **CI run 49141544608** (labeled event): **success**, 26 jobs pass, 3 skipped (Homebrew release, Docs format check,
  Socket Firewall `vp install` E2E). **Linux CI is green**: `Test (namespace-profile-linux-x64-default,
  x86_64-unknown-linux-gnu)`, `Test (Linux x64 musl)`, `CLI E2E test (Linux x64 musl)`, `CLI E2E test (linux x64 gnu,
  22.18.0)`, the 3 Linux CLI snapshot shards and the Linux CLI test binary build all pass.
- The push event's runs at 17:36:34Z (CI 49141505621, Ecosystem CI 49141505636, Test vp create 49141505558) were
  cancelled by concurrency when the relabel started new runs; their "fail" entries in the checks list are stale.
- **Ecosystem CI 49141544655**: 31 of 32 Linux ecosystem jobs pass, all Windows jobs pass. The one failure,
  `Linux ecosystem / varlet E2E test (ubuntu-24.04)`, is `apt-get update` getting `403 Forbidden` from
  packages.microsoft.com before any vite-plus code runs (infrastructure). Not rerun: the rerun allowance covers only
  the preview build.
- `Security Analysis`: FAIL, the same cargo-deny advisories as on NEW2/NEW3 (RUSTSEC-2026-0620 curve25519-dalek and
  others; optional check, untouched by the pin).

## Evidence
`round2/logs/preview-new4/`: `watch.sh` (publish poller), `ci-watch.sh`, `jobs.prev`, `bridge.prev`, `checks.json`
(PR checks snapshot 18:08Z), `eco/varlet.log`.
