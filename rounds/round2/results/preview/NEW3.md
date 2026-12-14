# Preview build: vite-plus with vite-task pinned to NEW3

All times UTC, 2026-12-13. Written by the P4 agent.

## Result
- **Published.** Version string: **`0.0.0-commit.92f0572ae9505054e5f2c79122dcc8cf4b00108b`**
  (`vite: npm:@voidzero-dev/vite-plus-core@0.0.0-commit.92f0572ae9505054e5f2c79122dcc8cf4b00108b`,
  registry `https://registry-bridge.viteplus.dev`).
- PR voidzero-dev/vite-plus#3113, branch `chore/preview-vite-task-rebuildable-cache-rules`, head **`92f0572ae9505054e5f2c79122dcc8cf4b00108b`**
  (`chore: pin vite-task to fb9b87d8 (fspy stack #1117)`), parent `30d9196d` (the NEW2 preview). One fast-forward
  push. vite-plus main was **not** merged, so the PR is now BEHIND main, but apart from the pin the vite-plus tree is
  the same as the NEW2 preview's.
- vite-task rev: `fb9b87d83d2c9b07dfba21b544e47ce1a172a232` on all 11 `vite-task.git` deps. `cargo update -p fspy`:
  `Cargo.lock` changes only the vite-task crate sources; no other crate moved.
- No code adaptation needed: NEW2 to NEW3 changes only `fspy_elf_loader` (sigsys altstack), `vt_materialized_artifact`
  (Linux write in a forked child), `crates/fspy/tests` and a README. No Cargo manifest changes, and no pub item that
  vite-plus uses.
- Local checks before the push (Mac): `cargo check --workspace --all-targets` pass (34 crates rebuilt at fb9b87d8);
  `cargo test -p vite-plus-cli --lib` 82 passed.

## Timeline
- 08:39:38Z pushed `92f0572a`; 08:39:57Z removed and re-added `preview-build`.
- Publish preview build run 49088288274: Compute preview metadata, Build x 8 (x86_64/aarch64 linux gnu/musl,
  apple-darwin, pc-windows-msvc), Pack preview packages: **all pass**, finished 09:05:49Z. Reruns: **none**.
- 09:07:25Z bridge returns 200 for `vite-plus`, `@voidzero-dev/vite-plus-core` and all four Linux bindings; darwin-arm64,
  darwin-x64, win32-x64-msvc and win32-arm64-msvc also return 200. The published `vite-plus` manifest's
  `optionalDependencies` list exactly those 8 bindings, all at the preview version.
- `@voidzero-dev/vite-plus-test` is still not on the bridge (expected, same as NEW2).

## Evidence
`round2/logs/preview-new3/`: `watch.sh` (poller), `jobs.prev`, `bridge.prev`, `checks.json` (PR checks snapshot 09:10Z).

## CI on 92f0572a (checked 09:50Z)
- CI run 49088288333 (labeled event): **success**, 25 jobs pass and 4 skipped. That includes `Test (namespace-profile-linux-x64-default,
  x86_64-unknown-linux-gnu)`, which failed under NEW2 with `Text file busy` (E1), and the 3 macOS CLI snapshot shards that
  failed under NEW2 and NEW1.
- Later CI runs on the same head at 09:19Z came from a later PR event that I did not make: 49092004534 succeeded, and
  49092003802 and 49092004473 were cancelled by concurrency. Those cancelled jobs are stale.
- `Security Analysis`: FAIL, the same cargo-deny advisory as on NEW2 (optional check, untouched by the pin).
