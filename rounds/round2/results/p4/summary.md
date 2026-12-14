# P4 round 2: cache end to end with the preview build, every published Linux target

ROUND-2.md section 8, criterion 11. All times UTC, 2026-12-12. Agent name `p4`. Judgement calls: `round2/decisions-p4.md`.

## Result against the pass rule

| target | valid repos | false hits | false misses unexplained | tracking incomplete |
|---|---|---|---|---|
| linux-arm64-gnu (Actions ubuntu-24.04-arm + VM rwo) | **152** (Actions 152, VM 15, VM repos also on Actions) | 0 | 0 | 0 |
| linux-x64-gnu (Actions ubuntu-24.04) | **150** | 0 | 0 | 0 |
| linux-arm64-musl (node:24-alpine on ubuntu-24.04-arm) | **142** | 0 | 0 | 0 |
| linux-x64-musl (node:24-alpine on ubuntu-24.04) | **142** | 0 | 0 | 0 |

Per architecture: arm64 has 152 valid repos on gnu and 142 on musl (153 distinct, 141 valid on both); x64 has 150 on gnu
and 142 on musl (154 distinct, 138 on both). Each target on its own is above the 40-repo floor, so the criterion holds per
target and per architecture. **PASS** on all four targets: no false hit, every false miss explained, no "tracking incomplete".

One run-3 hit on an edited file was flagged by the round-1 rule (Koutaro-Hanabusa/myslides, x64 gnu, and the same again on
arm64 gnu). It is not a false hit: `server#prebuild` and `server#cf-typegen` run the same `cf workers types` in the same
dir, vite-task's cache key is cwd + program + args + env + input/output config (not the task name), and in run 3
`server#cf-typegen` ran first, missed on the edit and stored a fresh entry that `server#prebuild` then hit. On arm64 gnu
(run 3 at `-vv`) the hit lists `apps/server/cloudflare.config.ts` among the matched entry's inputs, i.e. the entry
recorded the edited file. Rechecked by hand twice on the VM (check-myslides/hand/: edit 1 → miss; edit 2 → cf-typegen
miss, prebuild hit listing the edited file). Counted in the "fresh-entry hits" column, not as a false hit. No findings
file: no false hit remains.

## What ran

- **Build under test:** `vite-plus@0.0.0-commit.30d9196d72264e125a9e0c0f9ae45c9e80fc9f09` with
  `vite: npm:@voidzero-dev/vite-plus-core@0.0.0-commit.30d9196d…` from `https://registry-bridge.viteplus.dev` (every
  vite-task crate at NEW2 `03fbfbff`). `@voidzero-dev/vite-plus-test` isn't on the bridge; repos depending on it kept
  their version. Each repo records `vp --version` and the installed `vite-plus` version (must equal the preview) and the
  installed platform binding (`bindings` in the raw records, e.g. `vite-plus-linux-x64-musl`).
- **Harness:** public `wan9chi/fspy-linux-exp` `p4/p4.py` (adapted from round 1's `harness/p4.py`; harness2 modules
  vendored in `p4/vendor`), workflow `.github/workflows/p4.yml`. Per repo: shallow clone at the round-1 pinned commit,
  preview install (pnpm/npm/yarn/bun overrides as in round 1), then `vp run --cache <case>`:
  run 1 `-v` cold; run 2 `-vv` unchanged; append a comment to a source file a run-2 task read (preferring one no task
  writes), run 3 `-vv`; create `p4-unrelated-new-file.txt` in a directory no task read, listed or writes to, run 4 `-vv`.
  Budget 25 min per repo. Valid = run 1 has at least one cacheable task that succeeded (status "Cache miss" and ✓).
- **Verdicts:** run-3 false hit = a task that read the edited file with no run-3 miss, where readers are grouped by
  cache key (package + command); a hit on an entry that a same-key task stored earlier in run 3 is a "fresh-entry hit"
  (round 1's kaneo rule generalised). Every run-2 not-hit and run-4 miss is classified from its "Cache miss: '<path>'
  <added|modified|removed>" status against the outputs that tasks of the same run wrote (`-vv` Outputs lists) and the
  previous run's statuses (scripts/explain.py); 0 left unexplained.
- **Candidates:** 211 = round 1's 33 P4 repos (same case) plus every round-1 caching repo with a PASS case of ≤ 300 s,
  minus ubugeeei-prod/vize (17 GB clone), cheapest first. All 211 ran on every target.
- **Where:** GitHub Actions, public repo: gnu on the host runner (Ubuntu 24.04, kernel 7.0.0-1020-azure, per-repo Node
  20/22/24/26), musl in `node:24-alpine` (Alpine 3.25, musl, Node 24.24.0, Bun 1.4.5 musl) via `docker run` with
  Docker's default seccomp profile (`Seccomp: 2`, one filter) as an unprivileged user. VM `rwo` (aarch64, Ubuntu 26.04,
  kernel 7.0, glibc 2.43): round 1's 15 valid repos on `taskset -c 6-7`, TMPDIR `~/exp/r2/tmp/p4`, memory-gated.
- **Runs:** pilot 49004148739 (4 repos × 4 targets, kept apart in pilot-49004148739/); 49004518482 (cancelled when
  only 2 of 24 jobs got runners; 2 partial gnu shards kept); 49006795476 (gnu kept; its musl results discarded, see
  below); 49015599053 (remaining gnu shards + all musl, run 3 at `-vv`); 49026733277 and 49026743350 (x64 shards 3-4 gnu
  and musl, re-dispatched once after that job's runner died without an artifact).
- **Discarded:** every musl result of run 49006795476 (discarded-musl-reaper/): harness bug, the host's gnu lane and the
  container's musl lane shared a run tag and the host lane's leftover-process reaper killed container processes (rc -9).
  Musl lanes were renamed and rerun in full.

## Round 1 comparison

Round 1's 15 valid repos on the VM (arm64 gnu, same machine as round 1): 15 valid, 130 cacheable tasks, run 2 all hit,
run 3 0 false hits, run 4 0 misses (12 repos had a new-file dir) — the same as round 1. Of round 1's 33 P4 repos, 23 are
valid on each gnu target and 21 on each musl target (round 1: 15), mostly thanks to `--cache` and `vp migrate`.
Round 1's preview-specific failures are still there: `vp pack`'s tsgo still needs TypeScript ≥ 7.1 beta (videojs) and
a vite.config still fails to load in the preview (tiptap: now "Cannot find package 'std-env'" instead of round 1's `vite`); the preview is the same vite-plus main plus the NEW2 repin, so these stay invalid on every target.

## Musl-only invalid repos (ENV_FAIL, missing musl support)

Repos valid on gnu but not on musl of the same arch, with the package that has no musl build:
- `tsrs` ("musl is not supported by the packaged tsrs integration; built for darwin-arm64, darwin-x64, linux-x64-gnu,
  linux-arm64-gnu, win32-x64"): AnnaSuSu/Cadro, raylee-ai/lancer (both arches).
- `workerd` (miniflare / wrangler / `cf`; EPIPE or a hung `cf workers types` postinstall): uinaf/design,
  yielded-dev/agent, cloudflare/vinext (both arches).
- `@opentui/core` (Bun native lib): Quackzoer/nix-homelab-tui-manager (x64).
- No Rust toolchain in the container (`cargo` not found): aybinv7/capubridge, ubugeeei-prod/oxlint-plugins.
- vite-plugin-solid build error on musl: everton-dgn/boilerplate_solidjs; repo budget (25 min) hit: joeblew999/remy-auth,
  KOU050223/animeishi (arm64); bridge 504: akshat-OwO/flaggy (arm64), jsnanigans/blac (x64).

Other invalid reasons are the same on every target (table below): preview/repo mismatches (effect-tsgo patch scripts,
configs the preview rejects even after `vp migrate`, pnpm rewriting `pnpm-workspace.yaml` with a mis-indented
`minimumReleaseAgeExclude` list that vite-task then can't parse), caching disabled, and tasks that fail with the preview.

## Notes

- Exit code 137 on some tasks is `vp run` bailing (the first failing task makes it kill the others), not fspy; a killed
  task stores no entry, which the miss classifier names.
- No "Text file busy" (E1 race) and no seccomp / "couldn't record everything" / "task communication failed" message in
  any run output (grep over every run*.txt).

## Counts per target

| target | machine | repos tried | valid | cacheable tasks (run 1) | run-2 not hit | run-3 repos probed | run-3 readers | run-3 false hits | suspects | fresh-entry hits | run-4 repos | run-4 misses | tracking incomplete |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| linux-arm64-gnu | gha | 211 | 152 | 1041 | 127 | 148 | 329 | 0 | 0 | 1 | 140 | 68 | 0 |
| linux-arm64-gnu | vm | 15 | 15 | 130 | 0 | 15 | 44 | 0 | 0 | 0 | 12 | 0 | 0 |
| linux-x64-gnu | gha | 211 | 150 | 1031 | 105 | 147 | 307 | 0 | 0 | 1 | 136 | 49 | 0 |
| linux-arm64-musl | gha | 211 | 142 | 865 | 109 | 138 | 309 | 0 | 0 | 0 | 130 | 42 | 0 |
| linux-x64-musl | gha | 210 | 142 | 858 | 107 | 138 | 311 | 0 | 0 | 0 | 129 | 53 | 0 |

## Valid repos per target and per architecture

| | gnu | musl | either libc (distinct repos) | both libcs |
|---|---|---|---|---|
| arm64 | 152 | 142 | 153 | 141 |
| x64 | 150 | 142 | 154 | 138 |

## Why repos were not valid

- **linux-arm64-gnu (gha)**: cacheable tasks failed with the preview / environment: 19; install: other: 8; install: repo prepare script (effect-tsgo patch) fails with the preview: 8; task graph: pnpm-workspace.yaml parse error: 7; nothing cacheable (cache disabled in task config): 5; task graph/plan load error (config format, after `vp migrate`): 4; preview: repo's vite-plus-test (removed in the preview) has no vitest bin: 2; no task summary (vp exited early): 2; install: registry bridge 504: 2; install: pnpm minimumReleaseAge: 1; prep:clone: 1
- **linux-x64-gnu (gha)**: cacheable tasks failed with the preview / environment: 19; install: registry bridge 504: 8; install: repo prepare script (effect-tsgo patch) fails with the preview: 8; task graph: pnpm-workspace.yaml parse error: 7; install: other: 6; nothing cacheable (cache disabled in task config): 5; task graph/plan load error (config format, after `vp migrate`): 4; no task summary (vp exited early): 2; install: pnpm minimumReleaseAge: 1; prep:clone: 1
- **linux-arm64-musl (gha)**: cacheable tasks failed with the preview / environment: 21; install: other: 11; install: repo prepare script (effect-tsgo patch) fails with the preview: 8; task graph: pnpm-workspace.yaml parse error: 6; task graph/plan load error (config format, after `vp migrate`): 5; nothing cacheable (cache disabled in task config): 4; install: registry bridge 504: 3; preview: repo's vite-plus-test (removed in the preview) has no vitest bin: 2; budget: 2; no task summary (vp exited early): 2; prep:override-pre-install: 2; install: pnpm minimumReleaseAge: 1; prep:clone: 1; preview: `vp pack` tsgo needs TypeScript >= 7.1 beta: 1
- **linux-x64-musl (gha)**: cacheable tasks failed with the preview / environment: 23; install: other: 11; install: repo prepare script (effect-tsgo patch) fails with the preview: 8; task graph: pnpm-workspace.yaml parse error: 6; task graph/plan load error (config format, after `vp migrate`): 5; nothing cacheable (cache disabled in task config): 4; preview: repo's vite-plus-test (removed in the preview) has no vitest bin: 2; no task summary (vp exited early): 2; prep:override-pre-install: 2; budget: 1; install: registry bridge 504: 1; install: pnpm minimumReleaseAge: 1; prep:clone: 1; preview: `vp pack` tsgo needs TypeScript >= 7.1 beta: 1

## Every false miss (run-2 not hit, run-4 miss), explained

Classes: *written-by-run*: the changed path is (inside) an output that a task of the same `vp run` wrote, so a task that read or listed it before the writer ran sees a different state next time (read-write overlap between tasks, or a task that rewrites its own input); *build-dir*: a build/temp dir created during the run; *tool-state*: a tool's own lock/marker files under node_modules written during the run; *not-cached-before*: the task failed or didn't run in the previous run, so it had no entry.

| target | machine | repo | run | class | n | example |
|---|---|---|---|---|---|---|
| linux-arm64-gnu | gha | FDFZers/ffhub-frontend-monorepo | run2 | written-by-run | 1 | [1] ffhub-auth#build: tsc -b: Cache miss: 'dist' added in 'apps/auth' |
| linux-arm64-gnu | gha | JunaYa/ddu | run2 | written-by-run | 1 | [4] desktop#build: tsc --noEmit: Cache miss: 'dist' added in 'apps/desktop' |
| linux-arm64-gnu | gha | Koutaro-Hanabusa/myslides | run2 | written-by-run | 7 | [1] @mySlides/db#build: vp pack: Cache miss: 'types' added in 'apps/server/.cloudflare' |
| linux-arm64-gnu | gha | Koutaro-Hanabusa/myslides | run4 | written-by-run | 7 | [2] @mySlides/api#build: vp pack: Cache miss: 'apps/server/.cloudflare/types/index.d.ts' modified |
| linux-arm64-gnu | gha | Moltenship/time | run2 | written-by-run | 2 | [13] @moltenship/calendar#build: vp pack: Cache miss: 'docs' added in 'packages/calendar' |
| linux-arm64-gnu | gha | PluxelJS/pluxel | run2 | build-dir | 1 | [6] @pluxel/rolldown#compile: vp pack: Cache miss: '.tmp' added in workspace root |
| linux-arm64-gnu | gha | alexgaudon/tallyo | run2 | written-by-run | 1 | [3] server#build: tsc-alias: Cache miss: 'apps/server/dist/src/db/index.d.ts' modified |
| linux-arm64-gnu | gha | allure-framework/allure-js | run2 | build-dir | 1 | [2] allure-js#build: yarn workspaces foreach -Avvp --topolog: Cache miss: 'dist' removed from 'node_modules/allure-js-commons' |
| linux-arm64-gnu | gha | allure-framework/allure-js | run2 | written-by-run | 1 | [1] allure-js#build: yarn run clean: Cache miss: 'dist' added in 'packages/allure-ava' |
| linux-arm64-gnu | gha | allure-framework/allure-js | run4 | build-dir | 1 | [2] allure-js#build: yarn workspaces foreach -Avvp --topolog: Cache miss: 'dist' removed from 'node_modules/allure-js-commons' |
| linux-arm64-gnu | gha | allure-framework/allure-js | run4 | written-by-run | 1 | [1] allure-js#build: yarn run clean: Cache miss: 'dist' added in 'packages/allure-ava' |
| linux-arm64-gnu | gha | antdv-next/vue-vapor-component | run2 | written-by-run | 29 | [1] @vapor-component/steps#build: vp pack: Cache miss: 'dist' added in 'apps/playground' |
| linux-arm64-gnu | gha | antdv-next/vue-vapor-component | run4 | written-by-run | 26 | [11] @vapor-component/pagination#build: vp pack: Cache miss: 'index.cjs' added in 'packages/slider/dist' |
| linux-arm64-gnu | gha | aybinv7/capubridge | run2 | written-by-run | 3 | [1] @capubridge/cladd#test: vp test -- --run: Cache miss: 'target' added in 'apps/desktop/src-tauri' |
| linux-arm64-gnu | gha | binbianlong/vibe-coding-game | run2 | written-by-run | 1 | [3] website#build: tsc: Cache miss: 'dist' added in 'apps/website' |
| linux-arm64-gnu | gha | boringContributor/inb.sh | run2 | written-by-run | 1 | [2] @inb/web#build: tsc --noEmit: Cache miss: 'dist' added in 'apps/web' |
| linux-arm64-gnu | gha | brandhaug/b2b-saas-starter | run2 | not-cached-before | 1 | [7] @b2b-saas-starter/rate-limit#build: tsrs --noEmit: Cache miss: no previous cache entry found |
| linux-arm64-gnu | gha | brandhaug/b2b-saas-starter | run2 | written-by-run | 1 | [1] b2b-saas-starter#build: pnpm run infra:check: Cache miss: '.generated' added in 'packages/i18n' |
| linux-arm64-gnu | gha | buildlucid/lucid-client | run2 | written-by-run | 5 | [1] @lucidclient/speculate#build: tsc --noEmit: Cache miss: 'dist' added in 'packages/speculate' |
| linux-arm64-gnu | gha | cabinet-fe/ultra-ui | run2 | build-dir | 4 | [1] @veltra/sheet#build: vp pack: Cache miss: 'colorful.d.ts' added in 'packages/sheet/node_modules/@veltra/icons/dist' |
| linux-arm64-gnu | gha | cabinet-fe/ultra-ui | run2 | written-by-run | 1 | [9] @veltra/icons#build: bun run icons:gen: Cache miss: 'dist' added in 'packages/icons' |
| linux-arm64-gnu | gha | cloudflare/kumo | run2 | written-by-run | 1 | [4] kumo-workspace#build:docs: pnpm --filter @cloudflare/kum: Cache miss: 'node_modules/.pnpm-task-run-state-v1/latest.json' modified |
| linux-arm64-gnu | gha | cloudflare/kumo | run4 | written-by-run | 1 | [4] kumo-workspace#build:docs: pnpm --filter @cloudflare/kum: Cache miss: 'node_modules/.pnpm-task-run-state-v1/latest.json' modified |
| linux-arm64-gnu | gha | discordkit/discordkit | run2 | written-by-run | 6 | [1] @discordkit/core#build: vp pack: Cache miss: '.wrangler' added in 'examples/with-cloudflare' |
| linux-arm64-gnu | gha | discordkit/discordkit | run4 | written-by-run | 5 | [1] @discordkit/native#build: vp pack: Cache miss: 'index.d.mts' added in 'packages/client/dist' |
| linux-arm64-gnu | gha | frontsail-ai/aspicio | run2 | written-by-run | 7 | [7] @aspicio/vanilla-example#build: tsc: Cache miss: 'dist' added in 'apps/vanilla-example' |
| linux-arm64-gnu | gha | hamedniroomand/nuxt-layerscope | run2 | written-by-run | 1 | [1] nuxt-layerscope#build: node -e "require('node:fs').rmSyn: Cache miss: 'dist' added in 'packages/devtools-client' |
| linux-arm64-gnu | gha | hamedniroomand/nuxt-layerscope | run4 | written-by-run | 1 | [1] nuxt-layerscope#build: node -e "require('node:fs').rmSyn: Cache miss: 'dist' added in 'packages/devtools-client' |
| linux-arm64-gnu | gha | hwkd/neditor | run2 | written-by-run | 1 | [2] @neditor/core#build: node scripts/emit-css.mjs: Cache miss: 'packages/neditor/dist/model.d.cts' modified |
| linux-arm64-gnu | gha | hwkd/neditor | run4 | written-by-run | 1 | [2] @neditor/core#build: node scripts/emit-css.mjs: Cache miss: 'packages/neditor/dist/model.d.cts' modified |
| linux-arm64-gnu | gha | jamiedavenport/stet | run2 | not-cached-before | 1 | [28] @repo/seed#build: tsc --noEmit: Cache miss: no previous cache entry found |
| linux-arm64-gnu | gha | jamiedavenport/stet | run4 | not-cached-before | 2 | [29] @repo/import#build: tsc --noEmit: Cache miss: no previous cache entry found |
| linux-arm64-gnu | gha | k0chiii/Refine-demo | run2 | written-by-run | 2 | [1] @mf100/convex#generate-convex: node scripts/codegen.mjs: Cache miss: 'CGATS001Compat-v2-micro.icc' added in 'apps/web/public/pdfjs/iccs' |
| linux-arm64-gnu | gha | lmarkmann/proofbox | run2 | written-by-run | 1 | [1] web#build: tsc -b: Cache miss: 'dist' added in 'apps/web' |
| linux-arm64-gnu | gha | paperboytm/spool | run2 | written-by-run | 7 | [1] @spool-lab/session-kit#build: pnpm run clean: Cache miss: 'dist' added in 'apps/cli' |
| linux-arm64-gnu | gha | paperboytm/spool | run4 | written-by-run | 1 | [14] @spool-lab/session-view#build: pnpm run clean: Cache miss: 'dist' added in 'packages/session-kit' |
| linux-arm64-gnu | gha | phthalo-dev/typestyles | run2 | written-by-run | 1 | [2] typestyles#build: node scripts/rewrite-sheet-imports.mjs: Cache miss: 'packages/typestyles/dist/build.cjs' modified |
| linux-arm64-gnu | gha | phthalo-dev/typestyles | run4 | written-by-run | 1 | [2] typestyles#build: node scripts/rewrite-sheet-imports.mjs: Cache miss: 'packages/typestyles/dist/build.cjs' modified |
| linux-arm64-gnu | gha | pondorasti/pondorasti | run2 | written-by-run | 1 | [4] pondorasti#build: bun run clean: Cache miss: 'dist' added in 'packages/cli' |
| linux-arm64-gnu | gha | pondorasti/pondorasti | run4 | written-by-run | 1 | [1] pondorasti#build: bun run clean: Cache miss: 'dist' added in 'packages/cli' |
| linux-arm64-gnu | gha | qntx/nostr | run2 | build-dir | 2 | [2] @qntx/nostr-native#build: vp pack: Cache miss: 'dist' added in 'packages/nostr-native/node_modules/@qntx/nostr' |
| linux-arm64-gnu | gha | soybeanjs/vean-ui | run2 | written-by-run | 2 | [1] vean#build:aria: pnpm --filter @vean/aria build: Cache miss: '5f05ac2ccc0176064f5065752937e440e3b26de44d183b0d5a71c0ee16be7628.01a26c3cfdc4-116509-1.finished'  |
| linux-arm64-gnu | gha | soybeanjs/vean-ui | run4 | written-by-run | 2 | [1] vean#build:aria: pnpm --filter @vean/aria build: Cache miss: '5f05ac2ccc0176064f5065752937e440e3b26de44d183b0d5a71c0ee16be7628.01a26c3cfdc4-116509-1.finished'  |
| linux-arm64-gnu | gha | spinualexandru/sourceshot | run2 | written-by-run | 1 | [3] website#build: tsc: Cache miss: 'dist' added in 'apps/website' |
| linux-arm64-gnu | gha | stefvw93/weft | run2 | build-dir | 2 | [2] @weftui/router#pack: vp pack: Cache miss: 'dist' added in 'packages/router/node_modules/@weftui/core' |
| linux-arm64-gnu | gha | stefvw93/weft | run4 | build-dir | 1 | [3] @weftui/router#pack: vp pack: Cache miss: 'index.d.ts' added in 'packages/dom/node_modules/@weftui/core/dist' |
| linux-arm64-gnu | gha | tedix-hq/tedix | run2 | not-cached-before | 12 | [55] @tedix/cms-runtime#type-check: bun install --frozen-loc: Cache miss: no previous cache entry found |
| linux-arm64-gnu | gha | telemetry-dev/telemetry | run2 | written-by-run | 16 | [1] @telemetry-dev/cli#build: pnpm exec vp pack: Cache miss: '.vite-hooks' added in workspace root |
| linux-arm64-gnu | gha | telemetry-dev/telemetry | run4 | build-dir | 16 | [1] @telemetry-dev/cli#build: pnpm exec vp pack: Cache miss: 'dist' added in 'packages/anthropic' |
| linux-arm64-gnu | gha | tinas/formtree | run2 | written-by-run | 2 | [7] vue-playground#build: vue-tsc --noEmit: Cache miss: 'dist' added in 'apps/vue-playground' |
| linux-arm64-gnu | gha | tinas/formtree | run4 | written-by-run | 1 | [9] docs#build: vue-tsc --noEmit: Cache miss: 'style.D3SZcGpt.css' removed from 'apps/docs/.vitepress/dist/assets' |
| linux-arm64-musl | gha | FDFZers/ffhub-frontend-monorepo | run2 | written-by-run | 1 | [1] ffhub-auth#build: tsc -b: Cache miss: 'dist' added in 'apps/auth' |
| linux-arm64-musl | gha | JunaYa/ddu | run2 | written-by-run | 1 | [4] desktop#build: tsc --noEmit: Cache miss: 'dist' added in 'apps/desktop' |
| linux-arm64-musl | gha | Koutaro-Hanabusa/myslides | run2 | not-cached-before | 1 | [2] @mySlides/api#build: vp pack: Cache miss: no previous cache entry found |
| linux-arm64-musl | gha | Koutaro-Hanabusa/myslides | run4 | probe-edit-not-stored | 1 | [1] @mySlides/db#build: vp pack: Cache miss: 'packages/db/src/index.ts' modified |
| linux-arm64-musl | gha | Moltenship/time | run2 | written-by-run | 2 | [13] @moltenship/calendar#build: vp pack: Cache miss: 'docs' added in 'packages/calendar' |
| linux-arm64-musl | gha | PluxelJS/pluxel | run2 | build-dir | 1 | [6] @pluxel/rolldown#compile: vp pack: Cache miss: '.tmp' added in workspace root |
| linux-arm64-musl | gha | Quackzoer/nix-homelab-tui-manager | run2 | tool-state | 1 | [2] @homelab/opentui-accordion#test: bun test: Cache miss: '.vitest-cache' added in 'node_modules' |
| linux-arm64-musl | gha | alexgaudon/tallyo | run2 | written-by-run | 1 | [3] server#build: tsc-alias: Cache miss: 'apps/server/dist/src/db/index.d.ts' modified |
| linux-arm64-musl | gha | allure-framework/allure-js | run2 | build-dir | 1 | [2] allure-js#build: yarn workspaces foreach -Avvp --topolog: Cache miss: 'dist' removed from 'node_modules/allure-js-commons' |
| linux-arm64-musl | gha | allure-framework/allure-js | run2 | written-by-run | 1 | [1] allure-js#build: yarn run clean: Cache miss: 'dist' added in 'packages/allure-ava' |
| linux-arm64-musl | gha | allure-framework/allure-js | run4 | build-dir | 1 | [2] allure-js#build: yarn workspaces foreach -Avvp --topolog: Cache miss: 'dist' removed from 'node_modules/allure-js-commons' |
| linux-arm64-musl | gha | allure-framework/allure-js | run4 | written-by-run | 1 | [1] allure-js#build: yarn run clean: Cache miss: 'dist' added in 'packages/allure-ava' |
| linux-arm64-musl | gha | antdv-next/vue-vapor-component | run2 | written-by-run | 29 | [1] @vapor-component/collapse#build: vp pack: Cache miss: 'dist' added in 'apps/playground' |
| linux-arm64-musl | gha | antdv-next/vue-vapor-component | run4 | written-by-run | 24 | [16] @vapor-component/steps#build: vp pack: Cache miss: 'index.cjs' removed from 'packages/rate/dist' |
| linux-arm64-musl | gha | binbianlong/vibe-coding-game | run2 | written-by-run | 1 | [3] website#build: tsc: Cache miss: 'dist' added in 'apps/website' |
| linux-arm64-musl | gha | boringContributor/inb.sh | run2 | written-by-run | 1 | [2] @inb/web#build: tsc --noEmit: Cache miss: 'dist' added in 'apps/web' |
| linux-arm64-musl | gha | brandhaug/b2b-saas-starter | run2 | not-cached-before | 2 | [5] @b2b-saas-starter/rate-limit#build: tsrs --noEmit: Cache miss: no previous cache entry found |
| linux-arm64-musl | gha | brandhaug/b2b-saas-starter | run2 | written-by-run | 1 | [1] b2b-saas-starter#build: pnpm run infra:check: Cache miss: '.generated' added in 'packages/i18n' |
| linux-arm64-musl | gha | buildlucid/lucid-client | run2 | written-by-run | 5 | [3] @lucidclient/speculate#build: tsc --noEmit: Cache miss: 'dist' added in 'packages/speculate' |
| linux-arm64-musl | gha | cabinet-fe/ultra-ui | run2 | build-dir | 4 | [1] @veltra/sheet#build: vp pack: Cache miss: 'colorful.d.ts' added in 'packages/sheet/node_modules/@veltra/icons/dist' |
| linux-arm64-musl | gha | cabinet-fe/ultra-ui | run2 | written-by-run | 1 | [9] @veltra/icons#build: bun run icons:gen: Cache miss: 'dist' added in 'packages/icons' |
| linux-arm64-musl | gha | cabinet-fe/ultra-ui | run4 | written-by-run | 1 | [12] @veltra/desktop#build: vp pack: Cache miss: 'packages/icons/dist/vue/normal/rollback.vue.js' modified |
| linux-arm64-musl | gha | cloudflare/kumo | run2 | written-by-run | 1 | [4] kumo-workspace#build:docs: pnpm --filter @cloudflare/kum: Cache miss: 'node_modules/.pnpm-task-run-state-v1/latest.json' modified |
| linux-arm64-musl | gha | cloudflare/kumo | run4 | written-by-run | 1 | [4] kumo-workspace#build:docs: pnpm --filter @cloudflare/kum: Cache miss: 'node_modules/.pnpm-task-run-state-v1/latest.json' modified |
| linux-arm64-musl | gha | discordkit/discordkit | run2 | written-by-run | 6 | [1] @discordkit/core#build: vp pack: Cache miss: '.wrangler' added in 'examples/with-cloudflare' |
| linux-arm64-musl | gha | discordkit/discordkit | run4 | written-by-run | 3 | [3] @discordkit/electron#build: vp pack: Cache miss: 'index.d.mts' added in 'packages/core/dist' |
| linux-arm64-musl | gha | frontsail-ai/aspicio | run2 | written-by-run | 7 | [7] @aspicio/vanilla-example#build: tsc: Cache miss: 'dist' added in 'apps/vanilla-example' |
| linux-arm64-musl | gha | hamedniroomand/nuxt-layerscope | run2 | written-by-run | 1 | [1] nuxt-layerscope#build: node -e "require('node:fs').rmSyn: Cache miss: 'dist' added in 'packages/devtools-client' |
| linux-arm64-musl | gha | hamedniroomand/nuxt-layerscope | run4 | written-by-run | 1 | [1] nuxt-layerscope#build: node -e "require('node:fs').rmSyn: Cache miss: 'dist' added in 'packages/devtools-client' |
| linux-arm64-musl | gha | hwkd/neditor | run2 | written-by-run | 1 | [2] @neditor/core#build: node scripts/emit-css.mjs: Cache miss: 'packages/neditor/dist/model.d.cts' modified |
| linux-arm64-musl | gha | hwkd/neditor | run4 | written-by-run | 1 | [2] @neditor/core#build: node scripts/emit-css.mjs: Cache miss: 'packages/neditor/dist/model.d.cts' modified |
| linux-arm64-musl | gha | jamiedavenport/stet | run2 | not-cached-before | 2 | [27] @repo/seed#build: tsc --noEmit: Cache miss: no previous cache entry found |
| linux-arm64-musl | gha | k0chiii/Refine-demo | run2 | written-by-run | 2 | [1] @mf100/convex#generate-convex: node scripts/codegen.mjs: Cache miss: 'CGATS001Compat-v2-micro.icc' added in 'apps/web/public/pdfjs/iccs' |
| linux-arm64-musl | gha | lmarkmann/proofbox | run2 | written-by-run | 1 | [1] web#build: tsc -b: Cache miss: 'dist' added in 'apps/web' |
| linux-arm64-musl | gha | paperboytm/spool | run2 | build-dir | 1 | [15] @spool-lab/cli#build: pnpm run clean: Cache miss: '.wrangler' added in 'apps/web' |
| linux-arm64-musl | gha | paperboytm/spool | run2 | written-by-run | 6 | [1] @spool-lab/session-kit#build: pnpm run clean: Cache miss: 'dist' added in 'apps/cli' |
| linux-arm64-musl | gha | paperboytm/spool | run4 | written-by-run | 2 | [5] @spool-lab/redact#build: pnpm run clean: Cache miss: 'dist' added in 'packages/session-kit' |
| linux-arm64-musl | gha | phthalo-dev/typestyles | run2 | written-by-run | 1 | [2] typestyles#build: node scripts/rewrite-sheet-imports.mjs: Cache miss: 'packages/typestyles/dist/build.cjs' modified |
| linux-arm64-musl | gha | phthalo-dev/typestyles | run4 | written-by-run | 1 | [2] typestyles#build: node scripts/rewrite-sheet-imports.mjs: Cache miss: 'packages/typestyles/dist/build.cjs' modified |
| linux-arm64-musl | gha | pondorasti/pondorasti | run2 | written-by-run | 1 | [4] pondorasti#build: bun run clean: Cache miss: 'dist' added in 'packages/cli' |
| linux-arm64-musl | gha | pondorasti/pondorasti | run4 | written-by-run | 1 | [4] pondorasti#build: bun run clean: Cache miss: 'dist' added in 'packages/cli' |
| linux-arm64-musl | gha | qntx/nostr | run2 | build-dir | 2 | [2] @qntx/nostr-native#build: vp pack: Cache miss: 'dist' added in 'packages/nostr-native/node_modules/@qntx/nostr' |
| linux-arm64-musl | gha | samebase/samebase | run4 | probe-edit-not-stored | 1 | [7] @samebase/identity-broker#check: node scripts/generate-c: Cache miss: 'packages/identity-broker/scripts/generate-convex-functions.ts' modified |
| linux-arm64-musl | gha | soybeanjs/vean-ui | run2 | written-by-run | 2 | [1] vean#build:aria: pnpm --filter @vean/aria build: Cache miss: '06b68870dad67ecccf3d7a2769ad3f60eb5ad6991fb2328f64d43754c2a42c43.01a26c305a84-36028-1.finished' a |
| linux-arm64-musl | gha | soybeanjs/vean-ui | run4 | written-by-run | 2 | [1] vean#build:aria: pnpm --filter @vean/aria build: Cache miss: '06b68870dad67ecccf3d7a2769ad3f60eb5ad6991fb2328f64d43754c2a42c43.01a26c305a84-36028-1.finished' r |
| linux-arm64-musl | gha | spinualexandru/sourceshot | run2 | written-by-run | 1 | [3] website#build: tsc: Cache miss: 'dist' added in 'apps/website' |
| linux-arm64-musl | gha | stefvw93/weft | run2 | build-dir | 2 | [2] @weftui/router#pack: vp pack: Cache miss: 'dist' added in 'packages/router/node_modules/@weftui/core' |
| linux-arm64-musl | gha | telemetry-dev/telemetry | run2 | written-by-run | 16 | [1] @telemetry-dev/cli#build: pnpm exec vp pack: Cache miss: '.vite-hooks' added in workspace root |
| linux-arm64-musl | gha | tinas/formtree | run2 | written-by-run | 2 | [7] vue-playground#build: vue-tsc --noEmit: Cache miss: 'dist' added in 'apps/vue-playground' |
| linux-arm64-musl | gha | tinas/formtree | run4 | written-by-run | 1 | [9] docs#build: vue-tsc --noEmit: Cache miss: 'style.BP_QusyC.css' removed from 'apps/docs/.vitepress/dist/assets' |
| linux-x64-gnu | gha | FDFZers/ffhub-frontend-monorepo | run2 | written-by-run | 1 | [1] ffhub-auth#build: tsc -b: Cache miss: 'dist' added in 'apps/auth' |
| linux-x64-gnu | gha | JunaYa/ddu | run2 | written-by-run | 1 | [4] desktop#build: tsc --noEmit: Cache miss: 'dist' added in 'apps/desktop' |
| linux-x64-gnu | gha | Koutaro-Hanabusa/myslides | run2 | written-by-run | 7 | [1] @mySlides/db#build: vp pack: Cache miss: 'types' added in 'apps/server/.cloudflare' |
| linux-x64-gnu | gha | Koutaro-Hanabusa/myslides | run4 | written-by-run | 7 | [2] @mySlides/api#build: vp pack: Cache miss: 'apps/server/.cloudflare/types/index.d.ts' modified |
| linux-x64-gnu | gha | Moltenship/time | run2 | written-by-run | 2 | [13] @moltenship/calendar#build: vp pack: Cache miss: 'docs' added in 'packages/calendar' |
| linux-x64-gnu | gha | PluxelJS/pluxel | run2 | build-dir | 1 | [6] @pluxel/rolldown#compile: vp pack: Cache miss: '.tmp' added in workspace root |
| linux-x64-gnu | gha | alexgaudon/tallyo | run2 | written-by-run | 1 | [3] server#build: tsc-alias: Cache miss: 'apps/server/dist/src/db/index.d.ts' modified |
| linux-x64-gnu | gha | allure-framework/allure-js | run2 | build-dir | 1 | [2] allure-js#build: yarn workspaces foreach -Avvp --topolog: Cache miss: 'dist' removed from 'node_modules/allure-js-commons' |
| linux-x64-gnu | gha | allure-framework/allure-js | run2 | written-by-run | 1 | [1] allure-js#build: yarn run clean: Cache miss: 'dist' added in 'packages/allure-ava' |
| linux-x64-gnu | gha | allure-framework/allure-js | run4 | build-dir | 1 | [2] allure-js#build: yarn workspaces foreach -Avvp --topolog: Cache miss: 'dist' removed from 'node_modules/allure-js-commons' |
| linux-x64-gnu | gha | allure-framework/allure-js | run4 | written-by-run | 1 | [1] allure-js#build: yarn run clean: Cache miss: 'dist' added in 'packages/allure-ava' |
| linux-x64-gnu | gha | antdv-next/vue-vapor-component | run2 | written-by-run | 29 | [1] @vapor-component/collapse#build: vp pack: Cache miss: 'dist' added in 'apps/playground' |
| linux-x64-gnu | gha | antdv-next/vue-vapor-component | run4 | written-by-run | 28 | [5] @vapor-component/rate#build: vp pack: Cache miss: 'index.d.cts' added in 'packages/collapse/dist' |
| linux-x64-gnu | gha | aybinv7/capubridge | run2 | written-by-run | 3 | [1] @capubridge/cladd#test: vp test -- --run: Cache miss: 'target' added in 'apps/desktop/src-tauri' |
| linux-x64-gnu | gha | binbianlong/vibe-coding-game | run2 | written-by-run | 1 | [3] website#build: tsc: Cache miss: 'dist' added in 'apps/website' |
| linux-x64-gnu | gha | boringContributor/inb.sh | run2 | written-by-run | 1 | [2] @inb/web#build: tsc --noEmit: Cache miss: 'dist' added in 'apps/web' |
| linux-x64-gnu | gha | brandhaug/b2b-saas-starter | run2 | not-cached-before | 1 | [7] @b2b-saas-starter/rate-limit#build: tsrs --noEmit: Cache miss: no previous cache entry found |
| linux-x64-gnu | gha | brandhaug/b2b-saas-starter | run2 | written-by-run | 1 | [1] b2b-saas-starter#build: pnpm run infra:check: Cache miss: '.generated' added in 'packages/i18n' |
| linux-x64-gnu | gha | brandhaug/b2b-saas-starter | run4 | not-cached-before | 1 | [8] @b2b-saas-starter/logger#build: tsrs --noEmit: Cache miss: no previous cache entry found |
| linux-x64-gnu | gha | buildlucid/lucid-client | run2 | written-by-run | 5 | [3] @lucidclient/speculate#build: tsc --noEmit: Cache miss: 'dist' added in 'packages/speculate' |
| linux-x64-gnu | gha | cabinet-fe/ultra-ui | run2 | build-dir | 4 | [1] @veltra/sheet#build: vp pack: Cache miss: 'colorful.d.ts' added in 'packages/sheet/node_modules/@veltra/icons/dist' |
| linux-x64-gnu | gha | cabinet-fe/ultra-ui | run2 | written-by-run | 1 | [9] @veltra/icons#build: bun run icons:gen: Cache miss: 'dist' added in 'packages/icons' |
| linux-x64-gnu | gha | cloudflare/kumo | run2 | written-by-run | 1 | [4] kumo-workspace#build:docs: pnpm --filter @cloudflare/kum: Cache miss: 'node_modules/.pnpm-task-run-state-v1/latest.json' modified |
| linux-x64-gnu | gha | cloudflare/kumo | run4 | written-by-run | 1 | [4] kumo-workspace#build:docs: pnpm --filter @cloudflare/kum: Cache miss: 'node_modules/.pnpm-task-run-state-v1/latest.json' modified |
| linux-x64-gnu | gha | discordkit/discordkit | run2 | written-by-run | 6 | [1] @discordkit/native#build: vp pack: Cache miss: '.wrangler' added in 'examples/with-cloudflare' |
| linux-x64-gnu | gha | discordkit/discordkit | run4 | written-by-run | 3 | [6] @discordkit/oauth#build: vp pack: Cache miss: 'application' added in 'packages/client/dist' |
| linux-x64-gnu | gha | frontsail-ai/aspicio | run2 | written-by-run | 7 | [7] @aspicio/vanilla-example#build: tsc: Cache miss: 'dist' added in 'apps/vanilla-example' |
| linux-x64-gnu | gha | hamedniroomand/nuxt-layerscope | run2 | written-by-run | 1 | [1] nuxt-layerscope#build: node -e "require('node:fs').rmSyn: Cache miss: 'dist' added in 'packages/devtools-client' |
| linux-x64-gnu | gha | hamedniroomand/nuxt-layerscope | run4 | written-by-run | 1 | [1] nuxt-layerscope#build: node -e "require('node:fs').rmSyn: Cache miss: 'dist' added in 'packages/devtools-client' |
| linux-x64-gnu | gha | hwkd/neditor | run2 | written-by-run | 1 | [2] @neditor/core#build: node scripts/emit-css.mjs: Cache miss: 'packages/neditor/dist/model.d.cts' modified |
| linux-x64-gnu | gha | hwkd/neditor | run4 | written-by-run | 1 | [2] @neditor/core#build: node scripts/emit-css.mjs: Cache miss: 'packages/neditor/dist/model.d.cts' modified |
| linux-x64-gnu | gha | jamiedavenport/stet | run2 | not-cached-before | 3 | [22] @repo/seed#build: tsc --noEmit: Cache miss: no previous cache entry found |
| linux-x64-gnu | gha | jeffnyman/quendor | run2 | not-cached-before | 1 | [2] player#test: vp test: Cache miss: no previous cache entry found |
| linux-x64-gnu | gha | k0chiii/Refine-demo | run2 | written-by-run | 2 | [1] @mf100/convex#generate-convex: node scripts/codegen.mjs: Cache miss: 'CGATS001Compat-v2-micro.icc' added in 'apps/web/public/pdfjs/iccs' |
| linux-x64-gnu | gha | lmarkmann/proofbox | run2 | written-by-run | 1 | [1] web#build: tsc -b: Cache miss: 'dist' added in 'apps/web' |
| linux-x64-gnu | gha | paperboytm/spool | run2 | written-by-run | 7 | [1] @spool-lab/session-view#build: pnpm run clean: Cache miss: 'dist' added in 'apps/cli' |
| linux-x64-gnu | gha | phthalo-dev/typestyles | run2 | written-by-run | 1 | [2] typestyles#build: node scripts/rewrite-sheet-imports.mjs: Cache miss: 'packages/typestyles/dist/build.cjs' modified |
| linux-x64-gnu | gha | phthalo-dev/typestyles | run4 | written-by-run | 1 | [2] typestyles#build: node scripts/rewrite-sheet-imports.mjs: Cache miss: 'packages/typestyles/dist/build.cjs' modified |
| linux-x64-gnu | gha | pondorasti/pondorasti | run2 | written-by-run | 1 | [1] pondorasti#build: bun run clean: Cache miss: 'dist' added in 'packages/cli' |
| linux-x64-gnu | gha | pondorasti/pondorasti | run4 | written-by-run | 1 | [1] pondorasti#build: bun run clean: Cache miss: 'dist' added in 'packages/cli' |
| linux-x64-gnu | gha | qntx/nostr | run2 | build-dir | 2 | [2] @qntx/nostr-native#build: vp pack: Cache miss: 'dist' added in 'packages/nostr-native/node_modules/@qntx/nostr' |
| linux-x64-gnu | gha | soybeanjs/vean-ui | run2 | written-by-run | 2 | [1] vean#build:aria: pnpm --filter @vean/aria build: Cache miss: '33f2a2cb9084a67700d62965d19d2271477c2b0e023dec9d9c081e79f40e8800.01a26b9ee29f-97104-1.finished' a |
| linux-x64-gnu | gha | soybeanjs/vean-ui | run4 | written-by-run | 2 | [1] vean#build:aria: pnpm --filter @vean/aria build: Cache miss: '33f2a2cb9084a67700d62965d19d2271477c2b0e023dec9d9c081e79f40e8800.01a26b9ee29f-97104-1.finished' r |
| linux-x64-gnu | gha | spinualexandru/sourceshot | run2 | written-by-run | 1 | [3] website#build: tsc: Cache miss: 'dist' added in 'apps/website' |
| linux-x64-gnu | gha | stefvw93/weft | run2 | build-dir | 2 | [2] @weftui/router#pack: vp pack: Cache miss: 'dist' added in 'packages/router/node_modules/@weftui/core' |
| linux-x64-gnu | gha | stefvw93/weft | run2 | tool-state | 1 | [5] website#build:server: vp build --config vite.ssr.config.: Cache miss: 'e36e07fcb802eb07.json' removed from 'website/node_modules/.vite/lock' |
| linux-x64-gnu | gha | tedix-hq/tedix | run2 | written-by-run | 2 | [54] @tedix/cms#type-check: bun run snapshot:check: Cache miss: '.cloudflare' added in 'apps/cms' |
| linux-x64-gnu | gha | tinas/formtree | run2 | written-by-run | 2 | [7] vue-playground#build: vue-tsc --noEmit: Cache miss: 'dist' added in 'apps/vue-playground' |
| linux-x64-gnu | gha | tinas/formtree | run4 | written-by-run | 1 | [9] docs#build: vue-tsc --noEmit: Cache miss: 'style.DMdM-ti8.css' added in 'apps/docs/.vitepress/dist/assets' |
| linux-x64-musl | gha | FDFZers/ffhub-frontend-monorepo | run2 | written-by-run | 1 | [1] ffhub-auth#build: tsc -b: Cache miss: 'dist' added in 'apps/auth' |
| linux-x64-musl | gha | JunaYa/ddu | run2 | written-by-run | 1 | [4] desktop#build: tsc --noEmit: Cache miss: 'dist' added in 'apps/desktop' |
| linux-x64-musl | gha | Koutaro-Hanabusa/myslides | run2 | not-cached-before | 1 | [2] @mySlides/api#build: vp pack: Cache miss: no previous cache entry found |
| linux-x64-musl | gha | Koutaro-Hanabusa/myslides | run4 | probe-edit-not-stored | 1 | [2] @mySlides/api#build: vp pack: Cache miss: 'packages/api/node_modules/@mySlides/db/src/index.ts' modified |
| linux-x64-musl | gha | Moltenship/time | run2 | written-by-run | 2 | [13] @moltenship/calendar#build: vp pack: Cache miss: 'docs' added in 'packages/calendar' |
| linux-x64-musl | gha | PluxelJS/pluxel | run2 | build-dir | 1 | [6] @pluxel/rolldown#compile: vp pack: Cache miss: '.tmp' added in workspace root |
| linux-x64-musl | gha | alexgaudon/tallyo | run2 | written-by-run | 1 | [3] server#build: tsc-alias: Cache miss: 'apps/server/dist/src/db/index.d.ts' modified |
| linux-x64-musl | gha | allure-framework/allure-js | run2 | build-dir | 1 | [2] allure-js#build: yarn workspaces foreach -Avvp --topolog: Cache miss: 'dist' removed from 'node_modules/allure-js-commons' |
| linux-x64-musl | gha | allure-framework/allure-js | run2 | written-by-run | 1 | [1] allure-js#build: yarn run clean: Cache miss: 'dist' added in 'packages/allure-ava' |
| linux-x64-musl | gha | allure-framework/allure-js | run4 | build-dir | 1 | [2] allure-js#build: yarn workspaces foreach -Avvp --topolog: Cache miss: 'dist' removed from 'node_modules/allure-js-commons' |
| linux-x64-musl | gha | allure-framework/allure-js | run4 | written-by-run | 1 | [1] allure-js#build: yarn run clean: Cache miss: 'dist' added in 'packages/allure-ava' |
| linux-x64-musl | gha | antdv-next/vue-vapor-component | run2 | written-by-run | 29 | [1] @vapor-component/collapse#build: vp pack: Cache miss: 'dist' added in 'apps/playground' |
| linux-x64-musl | gha | antdv-next/vue-vapor-component | run4 | written-by-run | 24 | [16] @vapor-component/rate#build: vp pack: Cache miss: 'index.d.cts' added in 'packages/collapse/dist' |
| linux-x64-musl | gha | binbianlong/vibe-coding-game | run2 | written-by-run | 1 | [3] website#build: tsc: Cache miss: 'dist' added in 'apps/website' |
| linux-x64-musl | gha | boringContributor/inb.sh | run2 | written-by-run | 1 | [2] @inb/web#build: tsc --noEmit: Cache miss: 'dist' added in 'apps/web' |
| linux-x64-musl | gha | brandhaug/b2b-saas-starter | run2 | not-cached-before | 1 | [5] @b2b-saas-starter/rate-limit#build: tsrs --noEmit: Cache miss: no previous cache entry found |
| linux-x64-musl | gha | brandhaug/b2b-saas-starter | run2 | written-by-run | 1 | [1] b2b-saas-starter#build: pnpm run infra:check: Cache miss: '.generated' added in 'packages/i18n' |
| linux-x64-musl | gha | brandhaug/b2b-saas-starter | run4 | not-cached-before | 1 | [6] @b2b-saas-starter/logger#build: tsrs --noEmit: Cache miss: no previous cache entry found |
| linux-x64-musl | gha | buildlucid/lucid-client | run2 | written-by-run | 5 | [3] @lucidclient/speculate#build: tsc --noEmit: Cache miss: 'dist' added in 'packages/speculate' |
| linux-x64-musl | gha | cabinet-fe/ultra-ui | run2 | build-dir | 4 | [1] @veltra/sheet#build: vp pack: Cache miss: 'colorful.d.ts' added in 'packages/sheet/node_modules/@veltra/icons/dist' |
| linux-x64-musl | gha | cabinet-fe/ultra-ui | run2 | written-by-run | 1 | [9] @veltra/icons#build: bun run icons:gen: Cache miss: 'dist' added in 'packages/icons' |
| linux-x64-musl | gha | cloudflare/kumo | run2 | written-by-run | 1 | [4] kumo-workspace#build:docs: pnpm --filter @cloudflare/kum: Cache miss: 'node_modules/.pnpm-task-run-state-v1/latest.json' modified |
| linux-x64-musl | gha | cloudflare/kumo | run4 | written-by-run | 1 | [4] kumo-workspace#build:docs: pnpm --filter @cloudflare/kum: Cache miss: 'node_modules/.pnpm-task-run-state-v1/latest.json' modified |
| linux-x64-musl | gha | discordkit/discordkit | run2 | written-by-run | 6 | [1] @discordkit/core#build: vp pack: Cache miss: '.wrangler' added in 'examples/with-cloudflare' |
| linux-x64-musl | gha | discordkit/discordkit | run4 | written-by-run | 1 | [8] @discordkit/oauth#build: vp pack: Cache miss: 'application' added in 'packages/client/dist' |
| linux-x64-musl | gha | frontsail-ai/aspicio | run2 | written-by-run | 7 | [7] @aspicio/vanilla-example#build: tsc: Cache miss: 'dist' added in 'apps/vanilla-example' |
| linux-x64-musl | gha | hamedniroomand/nuxt-layerscope | run2 | written-by-run | 1 | [1] nuxt-layerscope#build: node -e "require('node:fs').rmSyn: Cache miss: 'dist' added in 'packages/devtools-client' |
| linux-x64-musl | gha | hamedniroomand/nuxt-layerscope | run4 | written-by-run | 1 | [1] nuxt-layerscope#build: node -e "require('node:fs').rmSyn: Cache miss: 'dist' added in 'packages/devtools-client' |
| linux-x64-musl | gha | hwkd/neditor | run2 | written-by-run | 1 | [2] @neditor/core#build: node scripts/emit-css.mjs: Cache miss: 'packages/neditor/dist/model.d.cts' modified |
| linux-x64-musl | gha | hwkd/neditor | run4 | written-by-run | 1 | [2] @neditor/core#build: node scripts/emit-css.mjs: Cache miss: 'packages/neditor/dist/model.d.cts' modified |
| linux-x64-musl | gha | jamiedavenport/stet | run2 | not-cached-before | 1 | [26] @repo/seed#build: tsc --noEmit: Cache miss: no previous cache entry found |
| linux-x64-musl | gha | k0chiii/Refine-demo | run2 | written-by-run | 2 | [1] @mf100/convex#generate-convex: node scripts/codegen.mjs: Cache miss: 'CGATS001Compat-v2-micro.icc' added in 'apps/web/public/pdfjs/iccs' |
| linux-x64-musl | gha | lmarkmann/proofbox | run2 | written-by-run | 1 | [1] web#build: tsc -b: Cache miss: 'dist' added in 'apps/web' |
| linux-x64-musl | gha | paperboytm/spool | run2 | build-dir | 1 | [15] @spool-lab/cli#build: pnpm run clean: Cache miss: '.wrangler' added in 'apps/web' |
| linux-x64-musl | gha | paperboytm/spool | run2 | written-by-run | 6 | [1] @spool-lab/session-view#build: pnpm run clean: Cache miss: 'dist' added in 'apps/cli' |
| linux-x64-musl | gha | phthalo-dev/typestyles | run2 | written-by-run | 1 | [2] typestyles#build: node scripts/rewrite-sheet-imports.mjs: Cache miss: 'packages/typestyles/dist/build.cjs' modified |
| linux-x64-musl | gha | phthalo-dev/typestyles | run4 | written-by-run | 1 | [2] typestyles#build: node scripts/rewrite-sheet-imports.mjs: Cache miss: 'packages/typestyles/dist/build.cjs' modified |
| linux-x64-musl | gha | pondorasti/pondorasti | run2 | written-by-run | 1 | [4] pondorasti#build: bun run clean: Cache miss: 'dist' added in 'packages/cli' |
| linux-x64-musl | gha | pondorasti/pondorasti | run4 | written-by-run | 1 | [1] pondorasti#build: bun run clean: Cache miss: 'dist' added in 'packages/cli' |
| linux-x64-musl | gha | qntx/nostr | run2 | build-dir | 2 | [2] @qntx/nostr-native#build: vp pack: Cache miss: 'dist' added in 'packages/nostr-native/node_modules/@qntx/nostr' |
| linux-x64-musl | gha | soybeanjs/vean-ui | run2 | written-by-run | 2 | [1] vean#build:aria: pnpm --filter @vean/aria build: Cache miss: '96ae7637658f578c66eef8fc11b6550d850a1ae2afc574709c06259c907c4303.01a26c23fc56-32873-1.finished' a |
| linux-x64-musl | gha | soybeanjs/vean-ui | run4 | written-by-run | 2 | [1] vean#build:aria: pnpm --filter @vean/aria build: Cache miss: '96ae7637658f578c66eef8fc11b6550d850a1ae2afc574709c06259c907c4303.01a26c23fc56-32873-1.finished' r |
| linux-x64-musl | gha | spinualexandru/sourceshot | run2 | written-by-run | 1 | [3] website#build: tsc: Cache miss: 'dist' added in 'apps/website' |
| linux-x64-musl | gha | stefvw93/weft | run2 | build-dir | 2 | [2] @weftui/dom#pack: vp pack: Cache miss: 'dist' added in 'packages/dom/node_modules/@weftui/core' |
| linux-x64-musl | gha | stefvw93/weft | run2 | tool-state | 1 | [5] website#build:server: vp build --config vite.ssr.config.: Cache miss: 'a138ed1e4f0ac7c4.json' removed from 'website/node_modules/.vite/lock' |
| linux-x64-musl | gha | telemetry-dev/telemetry | run2 | written-by-run | 16 | [1] @telemetry-dev/cli#build: pnpm exec vp pack: Cache miss: '.vite-hooks' added in workspace root |
| linux-x64-musl | gha | telemetry-dev/telemetry | run4 | build-dir | 16 | [1] @telemetry-dev/cli#build: pnpm exec vp pack: Cache miss: 'dist' added in 'packages/anthropic' |
| linux-x64-musl | gha | tinas/formtree | run2 | written-by-run | 2 | [7] vue-playground#build: vue-tsc --noEmit: Cache miss: 'dist' added in 'apps/vue-playground' |
| linux-x64-musl | gha | tinas/formtree | run4 | written-by-run | 1 | [9] docs#build: vue-tsc --noEmit: Cache miss: 'style.CXBtrU34.css' removed from 'apps/docs/.vitepress/dist/assets' |

Unexplained by the classifier: 0.

## Tracking incomplete and other markers

- No task status "Not cached: automatic file tracking couldn't record everything" (tracking incomplete) or "task communication failed" on any target.

## Per-repo results (valid repos)

H hit, M miss, N not cached, F failed, I tracking incomplete, one letter per task in summary order (completion order).

| target | machine | repo | case | run1 | run2 | run3 (edit) | run4 (new file) | edited file | new-file dir | false hits | fresh-entry hits | run4 misses | run2 not hit |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| linux-arm64-gnu | gha | 0xethen/bogey | c3-web-build | M | H | M | H | apps/web/README.md | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | 2234839/silkpulse | c1-build | MMMMM | HHHHH | HMMMM |  | packages/feature-detect/src/checks.ts | – | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | 851-labs/tokenmaxxing | c1-build | MMM | HHH | HMH | HHH | apps/cli/src/api-failure.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | actions-marketplace-validations/ocaml_setup-ocaml | c1-build | MMMMM | HHHHH | HHHMM | HHHHH | lint-opam/README.md | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | agritheory/stonecrop | c1-build | MMMMMMMMMM | HHHHHHHHHH | MMMHHHHHHH | HHHHHHHHHH | schema/src/badge.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | akshat-OwO/flaggy | c2-build | MM | HH | MM | HH | packages/ui/src/components/ui/accordion.tsx | .vscode | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | aletheics/zeno | c3-zeno-desktop-build | MMMM | HHHH | MHHH | HHHH | apps/desktop/src/renderer/SessionContentDemoApp.tsx | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | alexgaudon/tallyo | c3-build | MMMMM | HHMHH | HMMHH | HHHHH | apps/server/drizzle.config.ts | .github | none | 0 | 0 | 1 |
| linux-arm64-gnu | gha | allure-framework/allure-js | c1-build | MM | MM |  | MM | – | .github | none | 0 | 2 | 2 |
| linux-arm64-gnu | gha | allure-framework/allure3 | c1-vp-build | MMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMM | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHH | MHMHMHMHMHMHMHMHMHMHMHMHMHMHMHMHMHMHMHMHMHMHMHMMHHMMHMMMMMMMMHHMHHMMHHMMHHMMHHMHMHM | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHH | .yarn/releases/yarn-4.18.1.cjs | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | AndersCan/mantaq | c4-docs-build | M | H | M | H | apps/docs/astro.config.mjs | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | AndrewIngram/tupl | c3-tupl-example-basic-build | M | H | M | H | examples/basic/src/index.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | AnnaSuSu/Cadro | c3-typecheck | MMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMF | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHF | HHHHHHHHHHHHHHHHHHHHHHHHHHHHMHHHHHHHF | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHF | packages/effect-acp/scripts/generate.ts | .vscode | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | antdv-next/vue-vapor-component | c1-build | MMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMM | MMHMHHHHHHMHHMHMMMMMMMMMMMMMMMMMMMMMMMMH | HMMHMHMHHHHHHMMMHMMMMMMMMMMMMMMMMMMMMMMM | HHHHHHHHHHMHHMHMMMMMMMMMMMMMMMMMMMMMMMMH | packages/qrcode/src/QRCodeCanvas.vue | .github | none | 0 | 26 | 29 |
| linux-arm64-gnu | gha | awaiden/dialex | c1-build | MMMMMM | HHHHHH | MHHHHH | HHHHHH | packages/core/src/client/angular.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | aybinv7/capubridge | c6-test-all | MMMMF | MHMMF | HMMMF |  | packages/cdp-protocol/src/cdp/client.ts | – | none | 0 | 0 | 3 |
| linux-arm64-gnu | gha | aybinv7/capuchoo | c4-capuchoo-cli-build | MM | HH | MH | HH | packages/core/src/app-identity.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | aybinv7/cladd-vue | c3-cladd-vue-build | M | H | M | H | packages/ui/src/calendar/Calendar.vue | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | baxyz/folioscope | c2-build | MMM | HHH | HHM | HHH | scripts/ensure-wasm.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | besscroft/etf | c3-website-build | M | H | M | H | apps/website/README.md | .agents | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | beyland-dev/sprue | c1-build | MMMMMMMMMMMM | HHHHHHHHHHHH | MHMHHHHHHHHM | HHHHHHHHHHHH | apps/review/index.html | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | binbianlong/vibe-coding-game | c2-build | MMMM | HHMH | HHHM | HHHH | packages/utils/src/index.ts | .github | none | 0 | 0 | 1 |
| linux-arm64-gnu | gha | boringContributor/inb.sh | c2-build | MMM | HMH | HHM | HHH | packages/cli/src/index.ts | .github | none | 0 | 0 | 1 |
| linux-arm64-gnu | gha | botiverse/raft-design | c1-botiverse-raft-ui-build | M | H | M | H | packages/ui/AGENTS.md | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | braintrustdata/braintrust-sdk-javascript | c1-build | MMHHHHMHMMMMM | HHHHHHHHHHHHH | HMHHHHHHHHHHH | HHHHHHHHHHHHH | js/src/agent-assertions.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | brandhaug/b2b-saas-starter | c4-build | MMMMMMF | MHHHHHMFFF | MMHHHHHFFFF | HHHHHHHFFFF | AGENTS.md | .github | none | 0 | 0 | 2 |
| linux-arm64-gnu | gha | buildlucid/lucid-client | c1-build | MMMMMMMMMMMM | MHMMHHHHMMHH | HHHHHHHHHHMM |  | apps/playground/astro.config.mjs | – | none | 0 | 0 | 5 |
| linux-arm64-gnu | gha | builtbystef/better-screenshots | c1-build | M | H | M | H | apps/web/src/components/ui/button.tsx | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | cabinet-fe/ultra-ui | c3-build | MMMMMMMMMMMM | MHMHHMHHMHHM | HHHHHHHHHHHM | HHHHHHHHHHHH | packages/sheet/scripts/build-workers.ts | .github | none | 0 | 0 | 5 |
| linux-arm64-gnu | gha | chenxin-yan/crust | c3-build-task | MMMMMMMMMMMMMMMMMMMMMMN | HHHHHHHHHHHHHHHHHHHHHHN | HHHHHHHHHHHHHHHHHHMHHHN | HHHHHHHHHHHHHHHHHHHHHHN | packages/tui/README.md | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | ches3/anideck | c1-build | M | H | M | H | packages/api/src/app.ts | .vscode | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | chlbri/new-package | c5-ci | M | H | M |  | .agents/skills/analyze-tests/SKILL.md | – | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | cloudflare/cloudflare-os | c2-build-app | NM | NH | NM |  | packages/error-reporting/src/index.ts | – | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | cloudflare/kumo | c1-build-docs | MMMM | HHHM | MMMM | HHHM | packages/kumo-docs-astro/scripts/extract-demo-examples.ts | .github | none | 0 | 1 | 1 |
| linux-arm64-gnu | gha | cloudflare/vinext | c1-build | MMMM | HHHH | MHHH | HHHH | packages/workers-response-store/example/service-binding/user-worker.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | CoKoii/vite-plus-monorepo | c1-build | MM | HH | HM | HH | apps/server/src/app.module.ts | docker | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | danieljvdm/effect-cf | c4-effect-cf-build | M | H | M | H | packages/effect-cf/src/AiGateway.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | deathemperor/infinitus | c2-knip-check | MMN | HHN | MMN | HHN | .coderabbit.config.ts | .vscode | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | diegoavalon/pulse | c4-frontend-build | M | H | M | H | apps/frontend/AGENTS.md | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | dimaggi-ai/d4research | c2-build | MN | HN | MN | HN | apps/web/e2e/PodcastPlayerFixture.tsx | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | dineug/erd-editor | c4-build | MMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMM | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHH | MMMMMMMMMMMMMMMMMMMMMMMMMMMMHHHH | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHH | build-target.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | discordkit/discordkit | c5-build | MMMMMMMM | MMMMMMHH | MMMMMMMH | MMHHHMMM | packages/client/src/application-commands/types/ApplicationCommandOptionType.ts | .github | none | 0 | 5 | 6 |
| linux-arm64-gnu | gha | dmmulroy/cf-workflow-pool | c1-test | MMMMMM | HHHHHH | HHHMHH | HHHHHH | packages/shared-infrastructure/vite.config.ts | docs | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | dr1tch/grove | c3-build | MM | HH | MH | HH | electron.vite.config.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | Effect-TS/slopcop | c3-build-web | M | H | M | H | apps/web/index.html | docs | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | elecdeer/tsuke | c4-build | MM | HH | MH | HH | apps/ledger/.void/db.d.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | evcc-io/evcc | c1-lint-format | MM | HH | MH | HH | assets/css/app.css | .vscode | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | everton-dgn/boilerplate_solidjs | c6-build | M | H | M | H | env.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | Fausto95/lucent | c1-build | M | H | M | H | packages/bindgen/src/android.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | FDFZers/ffhub-frontend-monorepo | c1-build | MM | MH | HM | HH | apps/auth/index.html | .github | none | 0 | 0 | 1 |
| linux-arm64-gnu | gha | fossamagna/react-router-amplify | c1-pack | MM | HH | HM | HH | packages/vite-plugin-react-router-amplify-hosting/src/determineRuntimeVersion.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | freecorps/freecorpsNFE | c4-test-packages | M | H | M | H | apps/console/api-proxy.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | frontsail-ai/aspicio | c2-build | MMMMMMMMMMMMMMMMMMMMM | HHHHHHMHMHMHMHHMMHHMH | MHHHHMMMMMMMMMMMHHMMM | HHHHHHHHHHHHHHHHHHHHH | packages/core/src/camera/camera2d.ts | .github | none | 0 | 0 | 7 |
| linux-arm64-gnu | gha | goat-si/goat | c1-build | M | H | M | H | apps/desktop/src/cua/notices/LICENSE.md | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | hamedniroomand/nuxt-layerscope | c2-nuxt-layerscope-build | MMM | MHH | MMM | MHH | packages/devtools-client/src/App.vue | .github | none | 0 | 1 | 1 |
| linux-arm64-gnu | gha | hehehai/x-hiring | c1-build-all | M | H | M | H | apps/web/src/components/features/app/auth/auth-layout.tsx | docs | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | hwkd/neditor | c2-build | MMF | HMF | MMF | HMF | packages/neditor/src/editor.ts | .github | none | 0 | 1 | 1 |
| linux-arm64-gnu | gha | ian-pascoe/pi-extensions | c3-test-root | M | H | M | H | packages/pi-context-management/src/checkpoint-adapter.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | is3a-org/site | c2-build | MMM | HHH | HMH | HHH | packages/one-time-password-fragment/src/client/react.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | jacobragsdale/basis-ui | c6-basis-gallery-build | M | H | M | H | packages/gallery/index.html | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | jamiedavenport/stet | c4-build | MMMMMMMMMMMMMMMMMMMMMMMMMMMFFF | HHHHHHHHHHHHHHHHHHHHHHHHHHHMFFFF | HHHHHHHHHHHHHHHHMHHHHHHHHHHHFMFF | HHHHHHHHHHHHHHHHHHHHHHHHHHHHMMFFF | internal/logging/src/index.test.ts | .github | none | 0 | 2 | 1 |
| linux-arm64-gnu | gha | jamiedavenport/tanstack | c1-build | MM | HH | MH | HH | packages/tanstack/src/index.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | jeffnyman/quendor | c3-test | MMFF | HHFF | MHFF | HHFF | packages/quendor/src/aiff.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | joeblew999/remy-auth | c3-remy-auth-build | NMMNM | NHHNH | NNMHM | NHHNH | packages/remy-ui/paraglide.mjs | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | jsnanigans/blac | c1-build | MMMMMMM | HHHHHHH | MHHHHHH | HHHHHHH | packages/blac-core/src/config.ts | scripts | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | JunaYa/ddu | c4-build | MMMMM | HHHMH | HHMHM | HHHHH | packages/iconography/src/icons/icons.tsx | .github | none | 0 | 0 | 1 |
| linux-arm64-gnu | gha | k0chiii/Refine-demo | c3-build | MM | MM |  | HH | – | .github | none | 0 | 0 | 2 |
| linux-arm64-gnu | gha | klink-ing/squircle | c4-klinking-squircle-build | M | H | M | H | package/scripts/build.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | KOU050223/animeishi | c1-test | MMMMMM | HHHHHH | HMHMHH | HHHHHH | packages/observability/src/cspReport.test.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | Koutaro-Hanabusa/myslides | c3-build | MMMMMMMMMMMMMMMMMMMMMMMMMMMM | MMMHMMHHHHHHHHHHHHMHHHHHHHHM | MMMHMMHHHHHHHHHHHHHHHMHHHHHM | HMMMMMHHHHHHHHHHHHHHHHHHHHMM | apps/server/cloudflare.config.ts | .github | none | 1 | 7 | 7 |
| linux-arm64-gnu | gha | kyu-rong/webview-ts | c3-build | MMMMMMMMMMMM | HHHHHHHHHHHH | HMHMMHHMMHMH | HHHHHHHHHHHH | packages/shared/src/connection/ConnectionRegistry.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | langgenius/dify | c6-e2e-web-build | M | H | M | H | e2e/scripts/common.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | lcweden/loudness-worklet | c4-application-build | M | H | M | H | packages/application/src/app.d.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | libondev/pxd | c1-typecheck | M | H | M | H | env.d.ts | .vscode | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | lmarkmann/proofbox | c2-web-build | MM | MH | HM | HH | apps/web/CHANGELOG.md | .github | none | 0 | 0 | 1 |
| linux-arm64-gnu | gha | load-game/gamedev | c3-viewer-build | M | H | M | H | packages/core/World.js | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | mangowm/mangowm.github.io | c4-build | MHHHMMMMMM | HHHHHHHHHH | HHHHHHHHHM | HHHHHHHHHH | packages/config/scripts/build.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | marimo-team/marimo-lens | c1-build | MMM | HHH | MHH | HHH | packages/protocol/src/bounded-text.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | marimo-team/marimohub | c5-build | MMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMM | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHH | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHMM | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHH | packages/iac/src/generated.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | marimo-team/mdx-marimo | c3-marimo-team-mdx-marimo-docs-b | MMMM | HHHH | MMHH | HHHH | packages/islands-bridge/src/browser/assets.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | MatesEngineer/fastqr | c4-playground-build | MMMMMMM | HHHHHHH | HHHHMMH | HHHHHHH | npm/fastqr/README.md | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | Michael-Obele/svelte-motion | c6-studio-build | M | H | M | H | apps/studio/README.md | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | mikesandoval10creator/Guardian-Praeventio | c1-typecheck | M | H | M | H | capacitor.config.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | Moltenship/time | c4-build | MMMMMMMMMMMMMMMMMMM | HHHHHHHHHHHHMMHHHHH | HMHHHHHHHHHHHHHMMMM | HHHHHHHHHHHHHHHHHHH | packages/calendar-temporal/src/clock/calendar-clock.ts | .github | none | 0 | 0 | 2 |
| linux-arm64-gnu | gha | Mr-Dark-debug/Moonfold | c2-knip-check | MMN | HHN | MMN | HHN | .coderabbit.config.ts | .vscode | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | MrHacker26/viteplus-playground | c1-test | M | H | M | H | packages/utils/src/index.ts | .vscode | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | mrpiotr-dev/shortcutter | c1-build | MMMMMMF | HHHHHHF | MHHHHHF | HHHHHHF | packages/core/src/format.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | mst-mkt/serenity-emoji | c1-test-ci | M | H | M | H | packages/emoji/src/attribution.test.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | Muatasim-Aswad/job-tracker | c2-test | MMM | HHH | MMM |  | packages/shared/src/api/client.test.ts | – | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | Ngineer101/turbodiff | c1-build-app | M | H | M |  | .agents/skills/high-value-tests/SKILL.md | – | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | nightire/ainotation | c1-build-packages | MMMM | HHHH | MMMM | HHHH | packages/schema/src/images.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | num-scope/pix | c3-pix-desktop-build | MMMM | HHHH | MHHH | HHHH | apps/desktop/src/renderer/SessionContentDemoApp.tsx | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | ocaml/setup-ocaml | c1-build | MMMMM | HHHHH | HHHHM | HHHHH | packages/lint-doc/src/index.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | onmax/comark-ui | c1-packages-build | M | H | M | H | packages/annotate/README.md | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | paperboytm/spool | c5-build | MMMMMMMMMMMMMMMMMMM | MMHHMHMHMHHMHHHHMHH | HHHHHHMMHMHHHHHHHMM | HHHHHHHHHHHHHMHHHHH | packages/session-kit/src/crypto.ts | .github | none | 0 | 1 | 7 |
| linux-arm64-gnu | gha | patryksztuczka/boberstack | c3-build | MMF | HHF | HMF | HHF | apps/web/index.html | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | pdfme/pdfme | c1-lint | MMMMMMMMM | HHHHHHHHH | HHHHHHHHM | HHHHHHHHH | packages/schemas/src/barcodes/constants.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | peter-gy/anywidget-mcp | c3-build | MMMM | HHHH | HMMM | HHHH | packages/app/src/abort.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | peter-gy/pyobservablejs | c1-build | MMMMMM | HHHHHH | MMMMMH | HHHHHH | packages/runtime/src/arrow.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | phthalo-dev/typestyles | c2-build | MMM | HMH | MMH | HMH | packages/typestyles/src/at-property.ts | .github | none | 0 | 1 | 1 |
| linux-arm64-gnu | gha | pingdotgg/t3code | c2-knip-check | MMN | HHN | MMN | HHN | .coderabbit.config.ts | .vscode | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | pkc918/mpc-plus | c4-docs-build | M | H | M | H | docs/README.md | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | PluxelJS/pluxel | c1-pluxel-internal-plugin-market | MMMMMMMN | HHHHHMHN | MMMMMMMN | HHHHHHHN | scripts/pack.mjs | .github | none | 0 | 0 | 1 |
| linux-arm64-gnu | gha | pondorasti/pondorasti | c2-build | MMMMMMM | HHHMHHH | MHHHHHM | MHHHHHH | apps/supply/README.md | .github | none | 0 | 1 | 1 |
| linux-arm64-gnu | gha | pradel/esbuild-node-externals | c1-build | MM | HH | MH | HH | esbuild-node-externals/README.md | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | pradel/stackspulse | c1-build | M | H | M | H | AGENTS.md | .vscode | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | qntx/nostr | c2-build | MMM | HMM | HHM | HHH | packages/nostr/bench/memory-index.bench.ts | .github | none | 0 | 0 | 2 |
| linux-arm64-gnu | gha | Quackzoer/nix-homelab-tui-manager | c1-test | MMM | HHH | HMM | HHH | packages/opentui-accordion/src/accordion.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | raylee-ai/lancer | c4-typecheck | MMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMF | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHF | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHMHHHHHF | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHF | oxlint-plugin-lancer/index.ts | .vscode | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | release-drafter/release-drafter | c3-test-package-readiness | MMNM | HHNH | MHNH | HHNH | packages/cli/src/index.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | samebase/samebase | c4-check | MMMMMMMMFFFF | HHHHHHHHFFFF | HHHHHMMMMMMFFFF | HHHHHHHHHHHFFFF | packages/dependent/src/array.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | saminnet/flarewatch | c4-build | M | H | M | H | apps/status-page/README.md | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | ScobarDen/family-hub | c4-build | MM | HH | HM | HH | apps/web/AGENTS.md | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | ScoreSaber/encore | c2-encore-daemon-build | MM | HH | MM | HH | apps/daemon/build.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | SegaraRai/lingui-for | c3-build-plugin | MM | HH | MH | HH | packages/unplugin-markup-import/README.md | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | SegaraRai/stillwind | c4-stillwind-native-build-bindin | MMMM | HHHH | HHMH | HHHH | tools/webref/webref.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | shenghaoc/localcut | c6-check-build | M | H | M |  | .github/pull_request_template.md | – | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | silen-z/fiveway | c1-preparePublish | MMMMM | HHHHH | HHHMM | HHHHH | packages/fiveway-react/src/context.tsx | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | soybeanjs/vean-ui | c1-build-ui | MM | MM |  | MM | – | .github | none | 0 | 2 | 2 |
| linux-arm64-gnu | gha | Specy/asm-editor | c1-asm-editor-monorepo-build-exam | MM | HH | MM | HH | packages/examples/README.md | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | spinualexandru/sourceshot | c2-build | MMMM | HHMH | MHMM | HHHH | packages/sourceshot-core/src/code-highlight.ts | .github | none | 0 | 0 | 1 |
| linux-arm64-gnu | gha | stefvw93/weft | c5-build-static | MMMMMNM | HMMHHNH | HMMHHNH | HHMHHNH | packages/core/src/boundary/__type-tests__/boundary.tst.ts | .github | none | 0 | 1 | 2 |
| linux-arm64-gnu | gha | stefvw93/wych | c1-build | MHM | HHH | MHH | HHH | packages/react/src/__fixtures__/devtools.ts | .claude | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | syumai/void-docs-ja-unofficial | c4-build-core | MMMMMMMM | HHHHHHHH | HHHHMMHH |  | packages/platform/src/access-policy.ts | – | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | tedix-hq/tedix | c3-type-check | MMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMFFFF | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHMMMMMMMMMMMM | HHHHHHHHHMHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHMHHHHMHMM | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHH | packages/worker-kit/src/artifacts-git-push.ts | .github | none | 0 | 0 | 12 |
| linux-arm64-gnu | gha | telemetry-dev/telemetry | c1-build | MMMMMMMMMMMMMMMMMFF | MMMMMMMMMMMMMMMMFFF |  | MMMMMMMMMMMMMMMMFFF | – | .github | none | 0 | 16 | 16 |
| linux-arm64-gnu | gha | Tencent/cherry-markdown | c4-typecheck | MMMMMM | HHHHHH | MMHHHH | HHHHHH | packages/cherry-markdown/src/Cherry.config.js | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | thedannywahl/cssdoc | c1-build | MMMMMMMMMMMMMMMMMMMMMMMMMMM | HHHHHHHHHHHHHHHHHHHHHHHHHHH | MMMMMMMMMMMMMMMMMMMMMMMHMMM | HHHHHHHHHHHHHHHHHHHHHHHHHHH | packages/spec/src/index.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | theogmiguel/houston | c4-build | MNNNN | HNNNN | MNNNN | HNNNN | apps/web/index.html | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | ThinkEx-OSS/thinkex | c4-ciBuild | M | H | M | H | .content-collections/cache/content-collection-config.mjs | .wrangler | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | Thisisjuke/skills-benchmark | c2-thisisjuke-skillbench-web-bui | MMMMMMMMMMMM | HHHHHHHHHHHH | MHHHHHHHHHHH | HHHHHHHHHHHH | packages/invocation-contract/README.md | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | Threadlines/threadlines | c3-build | M | H | M | H | apps/marketing/astro.config.mjs | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | tinas/formtree | c3-build | MMMMMMMMMM | HHHHHHMHMH | MHHMMMMMMM | HHHHHHHHMH | packages/core/src/definitions/array-of.ts | .github | none | 0 | 1 | 2 |
| linux-arm64-gnu | gha | TituxMetal/FORK-ardoise | c1-prisma-generate | M | H | M | H | apps/api/prisma.config.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | tyler-mitchell/type-atlas | c3-build | MMMM | HHHH | HMHH | HHHH | atlascii/README.md | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | TypeCellOS/BlockNote | c5-build-site | MNMF | HNHF | MNHF | HNHF | examples/01-basic/01-minimal/README.md | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | ubugeeei-prod/oxlint-plugins | c2-build-rust | M | H | M | H | npm/angular-eslint/README.md | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | uinaf/design | c2-verifyPure | MF | HF | MF | HF | src/worker.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | usekaneo/kaneo | c1-build | MMMHMMHMHHHHMHHMMN | HHHHHHHHHHHHHHHHHN | HHHHHHHMHHHHHHHHMN | HHHHHHHHHHHHHHHHHN | packages/importers/src/http.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | Vaalley/pokemouille | c2-test | MMM | HHH | HMM | HHH | packages/pokemon-data/src/games.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | vite-hub/vitehub | c2-build | MMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMM | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHH | HMHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHH | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHH | packages/icons/scripts/build.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | Vulcio/Oneverse | c3-build | MMMM | HHHH | HHHM | HHHH | packages/secret-crypto/src/index.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | wobsoriano/lexical-vue | c1-ready | MMF | HHF | MMF | HHF | packages/lexical-vue/src/LexicalAutoEmbedPlugin.tsx | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | wobsoriano/trpc-nuxt | c1-build-lib | M | H | M | H | src/client/create-trpc-nuxt-client.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | xaviergonz/mobx-keystone | c2-mobx-keystone-build-docs | NNNNNMNF | NNNNNHNF | NNNNNMNF | NNNNNHNF | packages/lib/src/action/CallKind.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | xcvzmoon/pdfcn-vue | c3-test | M | H | M |  | apps/website/app/lib/block-sample.test.ts | – | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | yielded-dev/agent | c5-test | M | H | M | H | examples/browser-speed/index.html | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | yielded-dev/sync | c5-build | MMMMMMMMMM | HHHHHHHHHH | HHHHHHHHHM | HHHHHHHHHH | docs/PUBLIC_API.md | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | yuichkun/unworklet | c3-build | M | H | M | H | packages/core/src/client.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | ZelinZhu-Richard/z9code | c2-i18n-check | M | H | M |  | apps/desktop/scripts/i18n-generate.mjs | – | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | Zhangdroid/drever | c6-build-packages | MMMMMMMMMMMMMMMMMM | HHHHHHHHHHHHHHHHHH | HHMHHHHHHHHHHHHHHH | HHHHHHHHHHHHHHHHHH | packages/brand/scripts/generate-tokens.mjs | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | gha | zyyyyynnn/Prelude | c2-build | M | H | M |  | index.html | – | none | 0 | 0 | 0 |
| linux-arm64-gnu | vm | chenxin-yan/crust | c3-build-task | MMMMMMMMMMMMMMMMMMMMMMN | HHHHHHHHHHHHHHHHHHHHHHN | HHHHHHHHHHHHHHHHHMHHHHN | HHHHHHHHHHHHHHHHHHHHHHN | packages/tui/README.md | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | vm | cloudflare/cloudflare-os | c2-build-app | NM | NH | NM |  | packages/error-reporting/src/index.ts | – | none | 0 | 0 | 0 |
| linux-arm64-gnu | vm | dineug/erd-editor | c4-build | MMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMM | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHH | MMMMMMMMMMMMMMMMMMMMMMMMMMMMHHHH | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHH | build-target.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | vm | evcc-io/evcc | c1-lint-format | MM | HH | MH | HH | assets/css/app.css | .vscode | none | 0 | 0 | 0 |
| linux-arm64-gnu | vm | Ngineer101/turbodiff | c1-build-app | M | H | M |  | .agents/skills/high-value-tests/SKILL.md | – | none | 0 | 0 | 0 |
| linux-arm64-gnu | vm | ocaml/setup-ocaml | c1-build | MMMMM | HHHHH | HHHHM | HHHHH | packages/lint-opam/src/index.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | vm | raylee-ai/lancer | c4-typecheck | MMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMF | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHF | HHHHHHHHHHHHHHHHHHHHHHHHHMHHHHHHHHHHHHF | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHF | oxlint-plugin-lancer/index.ts | .vscode | none | 0 | 0 | 0 |
| linux-arm64-gnu | vm | release-drafter/release-drafter | c3-test-package-readiness | MMNM | HHNH | MHNH | HHNH | packages/cli/src/index.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | vm | Specy/asm-editor | c1-asm-editor-monorepo-build-exam | MM | HH | MM | HH | packages/examples/README.md | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | vm | TypeCellOS/BlockNote | c5-build-site | MNMF | HNHF | MNHF | HNHF | examples/01-basic/01-minimal/README.md | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | vm | usekaneo/kaneo | c1-build | MMMHMHMMHHHHMMHHMN | HHHHHHHHHHHHHHHHHN | HHHHHHHMHHHHHHHHHN | HHHHHHHHHHHHHHHHHN | packages/mcp/src/auth/auth-service.test.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | vm | wobsoriano/lexical-vue | c1-ready | MMF | HHF | MMF | HHF | packages/lexical-vue/src/LexicalAutoEmbedPlugin.tsx | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | vm | wobsoriano/trpc-nuxt | c1-build-lib | M | H | M | H | src/client/create-trpc-nuxt-client.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | vm | xaviergonz/mobx-keystone | c2-mobx-keystone-build-docs | NNNNNMNF | NNNNNHNF | NNNNNMNF | NNNNNHNF | packages/lib/src/action/CallKind.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-gnu | vm | zyyyyynnn/Prelude | c2-build | M | H | M |  | index.html | – | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | 0xethen/bogey | c3-web-build | M | H | M | H | apps/web/README.md | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | 2234839/silkpulse | c1-build | MMMMM | HHHHH | HMMMM |  | packages/feature-detect/src/checks.ts | – | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | 851-labs/tokenmaxxing | c1-build | MMM | HHH | HHM | HHH | apps/www/src/components/animated-value.tsx | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | actions-marketplace-validations/ocaml_setup-ocaml | c1-build | MMMMM | HHHHH | HHHMM | HHHHH | lint-opam/README.md | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | agritheory/stonecrop | c1-build | MMMMMMMMMM | HHHHHHHHHH | MMMHHHHHHH | HHHHHHHHHH | schema/src/badge.ts | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | aletheics/zeno | c3-zeno-desktop-build | MMMM | HHHH | MHHH | HHHH | apps/desktop/src/renderer/SessionContentDemoApp.tsx | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | alexgaudon/tallyo | c3-build | MMMMM | HHMHH | HMMHH | HHHHH | apps/server/drizzle.config.ts | .github | none | 0 | 0 | 1 |
| linux-x64-gnu | gha | allure-framework/allure-js | c1-build | MM | MM |  | MM | – | .github | none | 0 | 2 | 2 |
| linux-x64-gnu | gha | allure-framework/allure3 | c1-vp-build | MMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMM | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHH | MMHHMHMMMMHHHHMHMHMHMHMHMHMHMHMHMMHHMHMHMHMHMHMHMHMMHMMMMMMMMHHMHHMMHHMMHHMMHHMHMHM | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHH | .yarn/releases/yarn-4.18.1.cjs | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | AndersCan/mantaq | c4-docs-build | M | H | M | H | apps/docs/astro.config.mjs | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | AndrewIngram/tupl | c3-tupl-example-basic-build | M | H | M | H | examples/basic/src/index.ts | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | AnnaSuSu/Cadro | c3-typecheck | MMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMF | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHF | HHHMHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHF | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHF | packages/contracts/src/acpRegistry.test.ts | .vscode | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | antdv-next/vue-vapor-component | c1-build | MMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMM | MHMHMHHMHHHHHMHMMMMMMMMMMMMMMMMMMMMMMMMH | HMMMHHHHHHMHHMHMMMMMMMMMMMMMMMMMMMMMMMMM | HHHHMHMMHHHHHMHMMMMMMMMMMMMMMMMMMMMMMMMH | packages/qrcode/src/QRCodeCanvas.vue | .github | none | 0 | 28 | 29 |
| linux-x64-gnu | gha | awaiden/dialex | c1-build | MMMMMM | HHHHHH | MHHHHH | HHHHHH | packages/core/src/client/angular.ts | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | aybinv7/capubridge | c6-test-all | MMMMF | MHMMF | HMMMF |  | packages/cdp-protocol/src/cdp/client.ts | – | none | 0 | 0 | 3 |
| linux-x64-gnu | gha | aybinv7/capuchoo | c4-capuchoo-cli-build | MM | HH | MM | HH | packages/core/src/app-identity.ts | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | aybinv7/cladd-vue | c3-cladd-vue-build | M | H | M | H | packages/ui/src/calendar/Calendar.vue | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | baxyz/folioscope | c2-build | MMM | HHH | HMM | HHH | apps/site/data/features.ts | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | besscroft/etf | c3-website-build | M | H | M | H | apps/website/README.md | .agents | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | beyland-dev/sprue | c1-build | MMMMMMMMMMMM | HHHHHHHHHHHH | MHMHHHHHHHHM | HHHHHHHHHHHH | apps/review/index.html | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | binbianlong/vibe-coding-game | c2-build | MMMM | HHMH | HHHM | HHHH | packages/utils/src/index.ts | .github | none | 0 | 0 | 1 |
| linux-x64-gnu | gha | boringContributor/inb.sh | c2-build | MMM | HMH | HHM | HHH | packages/cli/src/index.ts | .github | none | 0 | 0 | 1 |
| linux-x64-gnu | gha | botiverse/raft-design | c1-botiverse-raft-ui-build | M | H | M | H | packages/ui/AGENTS.md | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | braintrustdata/braintrust-sdk-javascript | c1-build | MMHHHHMHMMMMM | HHHHHHHHHHHHH | HHHHHHHHHHMHH | HHHHHHHHHHHHH | dev-packages/seinfeld/src/cassette.ts | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | brandhaug/b2b-saas-starter | c4-build | MMMMMMF | MHHHHHMFFF | MMHHHHHFFFF | HHHHHHHMFFF | AGENTS.md | .github | none | 0 | 1 | 2 |
| linux-x64-gnu | gha | buildlucid/lucid-client | c1-build | MMMMMMMMMMMM | HHMHMMHHMHMH | HHHHHHHHHHMM |  | apps/playground/astro.config.mjs | – | none | 0 | 0 | 5 |
| linux-x64-gnu | gha | builtbystef/better-screenshots | c1-build | M | H | M | H | apps/web/src/components/ui/button.tsx | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | cabinet-fe/ultra-ui | c3-build | MMMMMMMMMMMM | MHMHHMHHMHHM | HHHHHHHHHHHM | HHHHHHHHHHHH | packages/sheet/scripts/build-workers.ts | .github | none | 0 | 0 | 5 |
| linux-x64-gnu | gha | chenxin-yan/crust | c3-build-task | MMMMMMMMMMMMMMMMMMMMMMN | HHHHHHHHHHHHHHHHHHHHHHN | HHMHHHHHHHHHHHHHHHHHHHN | HHHHHHHHHHHHHHHHHHHHHHN | packages/utils/README.md | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | ches3/anideck | c1-build | M | H | M | H | packages/api/src/app.ts | .vscode | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | chlbri/new-package | c5-ci | M | H | M |  | .agents/skills/analyze-tests/SKILL.md | – | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | cloudflare/cloudflare-os | c2-build-app | NM | NH | NM |  | packages/error-reporting/src/index.ts | – | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | cloudflare/kumo | c1-build-docs | MMMM | HHHM | MMMM | HHHM | packages/kumo-docs-astro/scripts/extract-demo-examples.ts | .github | none | 0 | 1 | 1 |
| linux-x64-gnu | gha | cloudflare/vinext | c1-build | MMMM | HHHH | MHHH | HHHH | packages/workers-response-store/example/service-binding/user-worker.ts | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | CoKoii/vite-plus-monorepo | c1-build | MM | HH | HM | HH | apps/web/index.html | docker | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | danieljvdm/effect-cf | c4-effect-cf-build | M | H | M | H | packages/effect-cf/src/AiGateway.ts | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | deathemperor/infinitus | c2-knip-check | MMN | HHN | MMN | HHN | .coderabbit.config.ts | .vscode | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | diegoavalon/pulse | c4-frontend-build | M | H | M | H | apps/frontend/AGENTS.md | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | dimaggi-ai/d4research | c2-build | MN | HN | MN | HN | apps/web/e2e/PodcastPlayerFixture.tsx | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | dineug/erd-editor | c4-build | MMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMM | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHH | MMMMMMMMMMMMMMMMMMMMMMMMMMMMHHHH | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHH | build-target.ts | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | discordkit/discordkit | c5-build | MMMMMMMM | MMMMMMHH | HHMMMMMH | HHHHHMMM | packages/client/src/application-commands/types/ApplicationCommandOptionType.ts | .github | none | 0 | 3 | 6 |
| linux-x64-gnu | gha | dmmulroy/cf-workflow-pool | c1-test | MMMMMM | HHHHHH | HHHMHH | HHHHHH | packages/shared-infrastructure/vite.config.ts | docs | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | dr1tch/grove | c3-build | MM | HH | MH | HH | electron.vite.config.ts | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | Effect-TS/slopcop | c3-build-web | M | H | M | H | apps/web/index.html | docs | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | elecdeer/tsuke | c4-build | MM | HH | MH | HH | apps/ledger/.void/db.d.ts | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | evcc-io/evcc | c1-lint-format | MM | HH | MH | HH | assets/css/app.css | .vscode | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | everton-dgn/boilerplate_solidjs | c6-build | M | H | M | H | env.ts | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | Fausto95/lucent | c1-build | M | H | M | H | packages/bindgen/src/android.ts | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | FDFZers/ffhub-frontend-monorepo | c1-build | MM | MH | HM | HH | apps/auth/index.html | .github | none | 0 | 0 | 1 |
| linux-x64-gnu | gha | fossamagna/react-router-amplify | c1-pack | MM | HH | HM | HH | packages/amplify-adapter-react-router/src/adapter.ts | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | freecorps/freecorpsNFE | c4-test-packages | M | H | M | H | apps/console/api-proxy.ts | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | frontsail-ai/aspicio | c2-build | MMMMMMMMMMMMMMMMMMMMM | HHHHHHMHMHHMMHHMMHHMH | MHHHHMMMMMMMMMMMHHMMM | HHHHHHHHHHHHHHHHHHHHH | packages/core/src/camera/camera2d.ts | .github | none | 0 | 0 | 7 |
| linux-x64-gnu | gha | goat-si/goat | c1-build | M | H | M | H | apps/desktop/src/cua/notices/LICENSE.md | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | hamedniroomand/nuxt-layerscope | c2-nuxt-layerscope-build | MMM | MHH | MMM | MHH | packages/devtools-client/src/App.vue | .github | none | 0 | 1 | 1 |
| linux-x64-gnu | gha | hehehai/x-hiring | c1-build-all | M | H | M | H | apps/web/src/components/features/app/auth/auth-layout.tsx | docs | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | hwkd/neditor | c2-build | MMF | HMF | MMF | HMF | packages/neditor/src/editor.ts | .github | none | 0 | 1 | 1 |
| linux-x64-gnu | gha | ian-pascoe/pi-extensions | c3-test-root | M | H | M | H | packages/pi-context-management/src/checkpoint-adapter.ts | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | is3a-org/site | c2-build | MMM | HHH | HMH | HHH | packages/one-time-password-fragment/src/client/react.ts | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | jacobragsdale/basis-ui | c6-basis-gallery-build | M | H | M | H | packages/gallery/index.html | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | jamiedavenport/stet | c4-build | MMMMMMMMMMMMMMMMMMMMMMMMMMFFFF | HHHHHHHHHHHHHHHHHHHHHMMHHHMHHFFFF | HHHHHHHHHHHHHHHHHHHHHMHHHHHHFFFF | HHHHHHHHHHHHHHHHHHHHHHHHHHHHFFFF | internal/logging/src/index.test.ts | .github | none | 0 | 0 | 3 |
| linux-x64-gnu | gha | jeffnyman/quendor | c3-test | MFFF | HMFF | MHFF | HHFF | packages/quendor/src/aiff.ts | .github | none | 0 | 0 | 1 |
| linux-x64-gnu | gha | joeblew999/remy-auth | c3-remy-auth-build | NMMNM | HNHNH | NNMHM | HNHNH | packages/remy-ui/paraglide.mjs | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | jsnanigans/blac | c1-build | MMMMMMM | HHHHHHH | MHHHHHH | HHHHHHH | packages/blac-core/src/config.ts | scripts | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | JunaYa/ddu | c4-build | MMMMM | HHHMH | HHMHM | HHHHH | packages/iconography/src/icons/icons.tsx | .github | none | 0 | 0 | 1 |
| linux-x64-gnu | gha | k0chiii/Refine-demo | c3-build | MM | MM |  | HH | – | .github | none | 0 | 0 | 2 |
| linux-x64-gnu | gha | klink-ing/squircle | c4-klinking-squircle-build | M | H | M | H | package/scripts/build.ts | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | KOU050223/animeishi | c1-test | MMMMMM | HHHHHH | HHMHMH | HHHHHH | apps/api/src/app.ts | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | Koutaro-Hanabusa/myslides | c3-build | MMMMMMMMMMMMMMMMMMMMMMMMMMMM | MMHMMHHMHHHHHHHHHMHHHHHHHHHM | MMMHMMHHHHHHHHHHHHHMHHHHHHHM | HMMMMHHHHHHHHHHHHHHHHHHHHMMM | apps/server/cloudflare.config.ts | .github | none | 1 | 7 | 7 |
| linux-x64-gnu | gha | kyu-rong/webview-ts | c3-build | MMMMMMMMMMMM | HHHHHHHHHHHH | HMHMMHHMMHMH | HHHHHHHHHHHH | packages/shared/src/connection/ConnectionRegistry.ts | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | langgenius/dify | c6-e2e-web-build | M | H | M | H | e2e/scripts/common.ts | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | lcweden/loudness-worklet | c4-application-build | M | H | M | H | packages/application/src/app.d.ts | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | libondev/pxd | c1-typecheck | M | H | M | H | env.d.ts | .vscode | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | lmarkmann/proofbox | c2-web-build | MM | MH | HM | HH | apps/web/CHANGELOG.md | .github | none | 0 | 0 | 1 |
| linux-x64-gnu | gha | load-game/gamedev | c3-viewer-build | M | H | M | H | packages/core/World.js | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | mangowm/mangowm.github.io | c4-build | MMHHHMMMMM | HHHHHHHHHH | HMHHHHHHHH | HHHHHHHHHH | packages/og/src/index.ts | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | marimo-team/marimo-lens | c1-build | MMM | HHH | MHH | HHH | packages/protocol/src/bounded-text.ts | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | marimo-team/marimohub | c5-build | MMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMM | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHH | HHHHMHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHMMHM | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHH | packages/host-protocol/src/async.ts | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | marimo-team/mdx-marimo | c3-marimo-team-mdx-marimo-docs-b | MMMM | HHHH | MMHH | HHHH | packages/islands-bridge/src/browser/assets.ts | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | MatesEngineer/fastqr | c4-playground-build | MMMMMMM | HHHHHHH | HHMMMMH | HHHHHHH | npm/fastqr_vue/README.md | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | Michael-Obele/svelte-motion | c6-studio-build | M | H | M | H | apps/studio/README.md | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | mikesandoval10creator/Guardian-Praeventio | c1-typecheck | M | H | M | H | capacitor.config.ts | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | Moltenship/time | c4-build | MMMMMMMMMMMMMMMMMMM | HHHHHHHHHHHHMMHHHHH | HMHHHHHHHHHHHHHMMMM | HHHHHHHHHHHHHHHHHHH | packages/calendar-temporal/src/clock/calendar-clock.ts | .github | none | 0 | 0 | 2 |
| linux-x64-gnu | gha | Mr-Dark-debug/Moonfold | c2-knip-check | MMN | HHN | MMN | HHN | .coderabbit.config.ts | .vscode | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | MrHacker26/viteplus-playground | c1-test | M | H | M | H | packages/utils/src/index.ts | .vscode | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | mrpiotr-dev/shortcutter | c1-build | MMMMMMF | HHHHHHF | MHHHHHF | HHHHHHF | packages/core/src/format.ts | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | mst-mkt/serenity-emoji | c1-test-ci | M | H | M | H | packages/emoji/src/attribution.test.ts | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | Muatasim-Aswad/job-tracker | c2-test | MMM | HHH | MMM |  | packages/shared/src/api/client.test.ts | – | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | Ngineer101/turbodiff | c1-build-app | M | H | M |  | .agents/skills/high-value-tests/SKILL.md | – | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | nightire/ainotation | c1-build-packages | MMMM | HHHH | MMMM | HHHH | packages/schema/src/images.ts | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | num-scope/pix | c3-pix-desktop-build | MMMM | HHHH | MHHH | HHHH | apps/desktop/src/renderer/SessionContentDemoApp.tsx | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | ocaml/setup-ocaml | c1-build | MMMMM | HHHHH | HHHHM | HHHHH | packages/setup-ocaml/src/cache.ts | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | onmax/comark-ui | c1-packages-build | M | H | M | H | packages/annotate/README.md | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | paperboytm/spool | c5-build | MMMMMMMMMMMMMMMMMMM | MHMMHHMHMHMHHHHHMHH | HHHMHHHMHHHHHHMHHMM | HHHHHHHHHHHHHHHHHHH | packages/session-view/src/build-output.test.ts | .github | none | 0 | 0 | 7 |
| linux-x64-gnu | gha | patryksztuczka/boberstack | c3-build | MMM | HHH | HHM |  | apps/desktop/src/desktop.errors.ts | – | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | pdfme/pdfme | c1-lint | MMMMMMMMM | HHHHHHHHH | HHHHHHHHM | HHHHHHHHH | packages/cli/src/cjk-detect.ts | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | peter-gy/anywidget-mcp | c3-build | MMMM | HHHH | HMMM | HHHH | packages/app/src/abort.ts | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | peter-gy/pyobservablejs | c1-build | MMMMMM | HHHHHH | MMMMMH | HHHHHH | packages/runtime/src/arrow.ts | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | phthalo-dev/typestyles | c2-build | MMM | HMH | MMH | HMH | packages/typestyles/src/at-property.ts | .github | none | 0 | 1 | 1 |
| linux-x64-gnu | gha | pingdotgg/t3code | c2-knip-check | MMN | HHN | MMN | HHN | .coderabbit.config.ts | .vscode | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | pkc918/mpc-plus | c4-docs-build | M | H | M | H | docs/README.md | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | PluxelJS/pluxel | c1-pluxel-internal-plugin-market | MMMMMMMN | HHHHHMHN | MMMMMMMN | HHHHHHHN | scripts/pack.mjs | .github | none | 0 | 0 | 1 |
| linux-x64-gnu | gha | pondorasti/pondorasti | c2-build | MMMMMMM | MHHHHHH | MHHHHHM | MHHHHHH | apps/buff/docs/history/codevisor-build-transcript.md | .github | none | 0 | 1 | 1 |
| linux-x64-gnu | gha | pradel/esbuild-node-externals | c1-build | MM | HH | MH | HH | esbuild-node-externals/README.md | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | pradel/stackspulse | c1-build | M | H | M | H | AGENTS.md | .vscode | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | qntx/nostr | c2-build | MMM | HMM | HHM | HHH | packages/nostr/bench/memory-index.bench.ts | .github | none | 0 | 0 | 2 |
| linux-x64-gnu | gha | Quackzoer/nix-homelab-tui-manager | c1-test | MMM | HHH | HMM | HHH | packages/opentui-accordion/src/accordion.ts | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | raylee-ai/lancer | c4-typecheck | MMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMF | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHF | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHMHF | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHF | oxlint-plugin-lancer/index.ts | .vscode | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | release-drafter/release-drafter | c3-test-package-readiness | MMNM | HHNH | MHNH | HHNH | packages/cli/src/index.ts | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | samebase/samebase | c4-check | MMMMMMFFFF | HHHHHHFFFF | HHHHHMFFFF | HHHHHHFFFF | packages/identity-broker/scripts/generate-convex-functions.ts | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | saminnet/flarewatch | c4-build | M | H | M | H | apps/status-page/README.md | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | scatool/cli | c3-test | MM | HH | MH |  | packages/sdk/src/generated/client.gen.ts | – | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | ScobarDen/family-hub | c4-build | MM | HH | HM | HH | apps/web/AGENTS.md | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | ScoreSaber/encore | c2-encore-daemon-build | MM | HH | MM | HH | apps/daemon/build.ts | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | Sdju/projector | c4-build-app | M | H | M | H | feod.config.mjs | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | SegaraRai/lingui-for | c3-build-plugin | MM | HH | MH | HH | packages/unplugin-markup-import/README.md | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | SegaraRai/stillwind | c4-stillwind-native-build-bindin | MMMM | HHHH | HHMH | HHHH | tools/tailwind/utility-order.ts | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | shenghaoc/localcut | c6-check-build | M | H | M |  | .github/pull_request_template.md | – | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | silen-z/fiveway | c1-preparePublish | MMMMM | HHHHH | HHHMM | HHHHH | packages/fiveway-react/src/context.tsx | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | soybeanjs/vean-ui | c1-build-ui | MM | MM |  | MM | – | .github | none | 0 | 2 | 2 |
| linux-x64-gnu | gha | Specy/asm-editor | c1-asm-editor-monorepo-build-exam | MM | HH | MM | HH | packages/examples/README.md | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | spinualexandru/sourceshot | c2-build | MMMM | HHMH | MHMM | HHHH | packages/sourceshot-core/src/code-highlight.ts | .github | none | 0 | 0 | 1 |
| linux-x64-gnu | gha | stefvw93/weft | c5-build-static | MMMMMNM | HMMHMNH | HHMHHNH | HHHHHNH | packages/core/src/boundary/__type-tests__/boundary.tst.ts | .github | none | 0 | 0 | 3 |
| linux-x64-gnu | gha | stefvw93/wych | c1-build | MHM | HHH | MHH | HHH | packages/react/src/__fixtures__/devtools.ts | .claude | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | syumai/void-docs-ja-unofficial | c4-build-core | MMMMMMMM | HHHHHHHH | HMHHHMHH |  | packages/deploy-core/src/artifact-digest.ts | – | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | tedix-hq/tedix | c3-type-check | MMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMM | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHMHHHHHHHHHMHH | HHHHHHHHHHHHHHHHHHMHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHMM | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHH | packages/worker-kit/src/artifacts-git-push.ts | .github | none | 0 | 0 | 2 |
| linux-x64-gnu | gha | Tencent/cherry-markdown | c4-typecheck | MMMMMM | HHHHHH | MMHHHH | HHHHHH | packages/cherry-markdown/src/Cherry.config.js | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | thedannywahl/cssdoc | c1-build | MMMMMMMMMMMMMMMMMMMMMMMMMMM | HHHHHHHHHHHHHHHHHHHHHHHHHHH | HMHHHHHHHHHHHHHHHHHHHHHHHHH | HHHHHHHHHHHHHHHHHHHHHHHHHHH | packages/regex/src/definitions.ts | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | theogmiguel/houston | c4-build | MNNNN | HNNNN | MNNNN | HNNNN | apps/web/index.html | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | ThinkEx-OSS/thinkex | c4-ciBuild | M | H | M | H | .content-collections/cache/content-collection-config.mjs | .wrangler | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | Thisisjuke/skills-benchmark | c2-thisisjuke-skillbench-web-bui | MMMMMMMMMMMM | HHHHHHHHHHHH | MHHHHHHHHHHH | HHHHHHHHHHHH | packages/invocation-contract/README.md | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | Threadlines/threadlines | c3-build | M | H | M | H | apps/marketing/astro.config.mjs | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | tinas/formtree | c3-build | MMMMMMMMMM | HHHHHHMHMH | MHHMMMMMMM | HHHHHHHHMH | packages/core/src/definitions/array-of.ts | .github | none | 0 | 1 | 2 |
| linux-x64-gnu | gha | TituxMetal/FORK-ardoise | c1-prisma-generate | M | H | M | H | apps/api/prisma.config.ts | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | tyler-mitchell/type-atlas | c3-build | MMMM | HHHH | HMHH | HHHH | packages/language-server/CHANGELOG.md | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | TypeCellOS/BlockNote | c5-build-site | MNMF | HNHF | MNHF | HNHF | examples/01-basic/01-minimal/README.md | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | ubugeeei-prod/oxlint-plugins | c2-build-rust | M | H | M | H | npm/angular-eslint/README.md | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | uinaf/design | c2-verifyPure | MF | HF | MF | HF | src/worker.ts | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | usekaneo/kaneo | c1-build | MMMHMMMHHHHHMHHMMN | HHHHHHHHHHHHHHHHHN | HHHMHHHHHHHHHHHHMN | HHHHHHHHHHHHHHHHHN | packages/importers/src/http.ts | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | Vaalley/pokemouille | c2-test | MMM | HHH | HHM | HHH | tools/sprites/src/item-icons.ts | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | vite-hub/vitehub | c2-build | MMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMM | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHH | HMHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHH | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHH | packages/icons/scripts/build.ts | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | Vulcio/Oneverse | c3-build | MMMM | HHHH | HHHM | HHHH | packages/secret-crypto/src/index.ts | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | wobsoriano/lexical-vue | c1-ready | MMF | HHF | MMF | HHF | packages/lexical-vue/src/LexicalAutoEmbedPlugin.tsx | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | wobsoriano/trpc-nuxt | c1-build-lib | M | H | M | H | src/client/create-trpc-nuxt-client.ts | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | xaviergonz/mobx-keystone | c2-mobx-keystone-build-docs | NNNNNMNF | NNNNNHNF | NNNNNMNF | NNNNNHNF | packages/lib/src/action/CallKind.ts | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | xcvzmoon/pdfcn-vue | c3-test | M | H | M |  | apps/website/app/lib/block-sample.test.ts | – | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | yielded-dev/agent | c5-test | M | H | M | H | examples/browser-speed/index.html | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | yielded-dev/sync | c5-build | MMMMMMMMMM | HHHHHHHHHH | HHHHHHHHHM | HHHHHHHHHH | docs/PUBLIC_API.md | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | ZelinZhu-Richard/z9code | c2-i18n-check | M | H | M |  | apps/desktop/scripts/i18n-generate.mjs | – | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | Zhangdroid/drever | c6-build-packages | MMMMMMMMMMMMMMMMMM | HHHHHHHHHHHHHHHHHH | HHHHMHHHHHHHHHHHHH | HHHHHHHHHHHHHHHHHH | packages/brand/scripts/generate-tokens.mjs | .github | none | 0 | 0 | 0 |
| linux-x64-gnu | gha | zyyyyynnn/Prelude | c2-build | M | H | M |  | index.html | – | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | 0xethen/bogey | c3-web-build | M | H | M | H | apps/web/README.md | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | 2234839/silkpulse | c1-build | MMMMM | HHHHH | HHHMM |  | packages/sdk/src/bridge-socket.ts | – | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | 851-labs/tokenmaxxing | c1-build | MMM | HHH | HMH | HHH | apps/cli/src/api-failure.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | actions-marketplace-validations/ocaml_setup-ocaml | c1-build | MMMMM | HHHHH | HHHMM | HHHHH | lint-opam/README.md | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | agritheory/stonecrop | c1-build | MMMMMMMMMM | HHHHHHHHHH | MMMHHHHHHH | HHHHHHHHHH | schema/src/badge.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | aletheics/zeno | c3-zeno-desktop-build | MMMM | HHHH | MHHH | HHHH | apps/desktop/src/renderer/SessionContentDemoApp.tsx | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | alexgaudon/tallyo | c3-build | MMMMM | HHMHH | HMMHH | HHHHH | apps/server/drizzle.config.ts | .github | none | 0 | 0 | 1 |
| linux-arm64-musl | gha | allure-framework/allure-js | c1-build | MM | MM |  | MM | – | .github | none | 0 | 2 | 2 |
| linux-arm64-musl | gha | allure-framework/allure3 | c1-vp-build | MMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMM | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHH | MHMHMHMHMHMHMHMHMHMHMHMMMHHHMHMHMHMMHHMMHHMHMHMMHHMMHMMMMMMMMHHMHHMMHHMMHHMMHHMHMHM | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHH | .yarn/releases/yarn-4.18.1.cjs | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | AndersCan/mantaq | c4-docs-build | M | H | M | H | apps/docs/astro.config.mjs | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | AndrewIngram/tupl | c3-tupl-example-basic-build | M | H | M | H | examples/basic/src/index.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | antdv-next/vue-vapor-component | c1-build | MMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMM | MMMHHHHHHHMHHMHMMMMMMMMMMMMMMMMMMMMMMMMH | HHMMMMHHHHHHHMMHMMMMMMMMMMMMMMMMMMMMMMMM | HHHHHHHHHHHHHHHMMMMMMMMMMMMMMMMMMMMMMMMH | packages/checkbox/src/Checkbox.vue | .github | none | 0 | 24 | 29 |
| linux-arm64-musl | gha | awaiden/dialex | c1-build | MMMMMM | HHHHHH | MHHHHH | HHHHHH | packages/core/src/client/angular.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | aybinv7/capuchoo | c4-capuchoo-cli-build | MM | HH | MH | HH | packages/core/src/app-identity.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | aybinv7/cladd-vue | c3-cladd-vue-build | M | H | M | H | packages/ui/src/calendar/Calendar.vue | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | baxyz/folioscope | c2-build | MMM | HHH | HHM | HHH | scripts/ensure-wasm.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | besscroft/etf | c3-website-build | M | H | M | H | apps/website/README.md | .agents | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | beyland-dev/sprue | c1-build | MMMMMMMMMMMM | HHHHHHHHHHHH | MHMHHHHHHHHM | HHHHHHHHHHHH | apps/review/index.html | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | binbianlong/vibe-coding-game | c2-build | MMMM | HHMH | HHHM | HHHH | packages/utils/src/index.ts | .github | none | 0 | 0 | 1 |
| linux-arm64-musl | gha | boringContributor/inb.sh | c2-build | MMM | HMH | HHM | HHH | packages/cli/src/index.ts | .github | none | 0 | 0 | 1 |
| linux-arm64-musl | gha | botiverse/raft-design | c1-botiverse-raft-ui-build | M | H | M | H | packages/ui/AGENTS.md | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | braintrustdata/braintrust-sdk-javascript | c1-build | MMHHHHMHMMMMM | HHHHHHHHHHHHH | HHHHHHHHHHMHH | HHHHHHHHHHHHH | dev-packages/seinfeld/src/cassette.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | brandhaug/b2b-saas-starter | c4-build | MMMMFFFF | MHHHMFFMF | MMHHHMFFF | HHHHHHFFFF | AGENTS.md | .github | none | 0 | 0 | 3 |
| linux-arm64-musl | gha | buildlucid/lucid-client | c1-build | MMMMMMMMMMMM | HHMMHHMHMHMH | HHHHHHHHHHMM |  | apps/playground/astro.config.mjs | – | none | 0 | 0 | 5 |
| linux-arm64-musl | gha | builtbystef/better-screenshots | c1-build | M | H | M | H | apps/web/src/components/ui/button.tsx | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | cabinet-fe/ultra-ui | c3-build | MMMMMMMMMMMM | MHMHHMHHMHHM | HHHHHHHHHHHM | HHHHHHHHHHHM | packages/sheet/scripts/build-workers.ts | .github | none | 0 | 1 | 5 |
| linux-arm64-musl | gha | chenxin-yan/crust | c3-build-task | MMMMMMMMMMMMMMMMMMMMMMF | HHHHHHHHHHHHHHHHHHHHHHF | HHHHHHMHHHHHHHHHHHHHHHF | HHHHHHHHHHHHHHHHHHHHHHF | packages/style/README.md | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | ches3/anideck | c1-build | M | H | M | H | packages/api/src/app.ts | .vscode | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | chlbri/new-package | c5-ci | M | H | M |  | .agents/skills/analyze-tests/SKILL.md | – | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | cloudflare/cloudflare-os | c2-build-app | NM | NH | NM |  | packages/error-reporting/src/index.ts | – | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | cloudflare/kumo | c1-build-docs | MMMM | HHHM | MMMM | HHHM | packages/kumo-docs-astro/scripts/extract-demo-examples.ts | .github | none | 0 | 1 | 1 |
| linux-arm64-musl | gha | CoKoii/vite-plus-monorepo | c1-build | MM | HH | HM | HH | apps/web/index.html | docker | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | danieljvdm/effect-cf | c4-effect-cf-build | M | H | M | H | packages/effect-cf/src/AiGateway.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | deathemperor/infinitus | c2-knip-check | MMN | HHN | MMN | HHN | .coderabbit.config.ts | .vscode | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | diegoavalon/pulse | c4-frontend-build | M | H | M | H | apps/frontend/AGENTS.md | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | dimaggi-ai/d4research | c2-build | MN | HN | MN | HN | apps/web/e2e/PodcastPlayerFixture.tsx | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | dineug/erd-editor | c4-build | MMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMM | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHH | MMMMMMMMMMMMMMMMMMMMMMMMMMMMHHHH | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHH | build-target.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | discordkit/discordkit | c5-build | MMMMMMMM | MMMMMMHH | HMMMMMMH | HHMMHHHM | packages/client/src/application-commands/types/ApplicationCommandOptionType.ts | .github | none | 0 | 3 | 6 |
| linux-arm64-musl | gha | dmmulroy/cf-workflow-pool | c1-test | MMMMMM | HHHHHH | HHHHHM | HHHHHH | apps/site/vite.config.ts | docs | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | dr1tch/grove | c3-build | MM | HH | MH | HH | electron.vite.config.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | Effect-TS/slopcop | c3-build-web | M | H | M | H | apps/web/index.html | docs | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | elecdeer/tsuke | c4-build | MM | HH | MH | HH | apps/ledger/.void/db.d.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | evcc-io/evcc | c1-lint-format | MM | HH | MH | HH | assets/css/app.css | .vscode | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | Fausto95/lucent | c1-build | M | H | M | H | packages/bindgen/src/android.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | FDFZers/ffhub-frontend-monorepo | c1-build | MM | MH | HM | HH | apps/auth/index.html | .github | none | 0 | 0 | 1 |
| linux-arm64-musl | gha | fossamagna/react-router-amplify | c1-pack | MM | HH | HM | HH | packages/amplify-adapter-react-router/src/adapter.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | freecorps/freecorpsNFE | c4-test-packages | M | H | M | H | apps/console/api-proxy.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | frontsail-ai/aspicio | c2-build | MMMMMMMMMMMMMMMMMMMMM | HHHHHHMHMMHHHMHMMHHMH | MHHHHMMMMMMMMMMMMHHMM | HHHHHHHHHHHHHHHHHHHHH | packages/core/src/camera/camera2d.ts | .github | none | 0 | 0 | 7 |
| linux-arm64-musl | gha | goat-si/goat | c1-build | M | H | M | H | apps/desktop/src/cua/notices/LICENSE.md | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | hamedniroomand/nuxt-layerscope | c2-nuxt-layerscope-build | MMM | MHH | MMM | MHH | packages/devtools-client/src/App.vue | .github | none | 0 | 1 | 1 |
| linux-arm64-musl | gha | hehehai/x-hiring | c1-build-all | M | H | M | H | apps/web/src/components/features/app/auth/auth-layout.tsx | docs | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | hwkd/neditor | c2-build | MMF | HMF | MMF | HMF | packages/neditor/src/editor.ts | .github | none | 0 | 1 | 1 |
| linux-arm64-musl | gha | ian-pascoe/pi-extensions | c3-test-root | M | H | M | H | packages/pi-context-management/src/checkpoint-adapter.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | is3a-org/site | c2-build | MMM | HHH | HMH | HHH | packages/one-time-password-fragment/src/client/react.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | jacobragsdale/basis-ui | c6-basis-gallery-build | M | H | M | H | packages/gallery/index.html | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | jamiedavenport/stet | c4-build | MMMMMMMMMMMMMMMMMMMMMMMMMMMFFFF | HHHHHHHHHHHHHHHHHHHHHHHHHHMMHFFFF | HHHHHHHHHMHHHHHHHHHHHHHHHHHHHMFFF | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHFFF | internal/brand/src/author-mark.tsx | .github | none | 0 | 0 | 2 |
| linux-arm64-musl | gha | jamiedavenport/tanstack | c1-build | MM | HH | MH | HH | packages/tanstack/src/index.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | jeffnyman/quendor | c3-test | MMFF | HHFF | MHFF | HHFF | packages/quendor/src/aiff.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | jsnanigans/blac | c1-build | MMMMMMM | HHHHHHH | MHHHHHH | HHHHHHH | packages/blac-core/src/config.ts | scripts | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | JunaYa/ddu | c4-build | MMMMM | HHHMH | HHMHM | HHHHH | packages/iconography/src/icons/icons.tsx | .github | none | 0 | 0 | 1 |
| linux-arm64-musl | gha | k0chiii/Refine-demo | c3-build | MM | MM |  | HH | – | .github | none | 0 | 0 | 2 |
| linux-arm64-musl | gha | klink-ing/squircle | c4-klinking-squircle-build | M | H | M | H | package/scripts/build.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | Koutaro-Hanabusa/myslides | c3-build | MFF | HMFFF | FF | MFF | packages/db/src/index.ts | .github | none | 0 | 1 | 1 |
| linux-arm64-musl | gha | kyu-rong/webview-ts | c3-build | MMMMMMMMMMMM | HHHHHHHHHHHH | HMHMHMHMMMHH | HHHHHHHHHHHH | packages/shared/src/connection/ConnectionRegistry.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | langgenius/dify | c6-e2e-web-build | M | H | M | H | e2e/scripts/common.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | lcweden/loudness-worklet | c4-application-build | M | H | M | H | packages/application/src/app.d.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | libondev/pxd | c1-typecheck | M | H | M | H | env.d.ts | .vscode | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | lmarkmann/proofbox | c2-web-build | MM | MH | HM | HH | apps/web/CHANGELOG.md | .github | none | 0 | 0 | 1 |
| linux-arm64-musl | gha | load-game/gamedev | c3-viewer-build | M | H | M | H | packages/core/World.js | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | mangowm/mangowm.github.io | c4-build | MMHHHMMMMM | HHHHHHHHHH | HMHHHHHHHH | HHHHHHHHHH | packages/og/src/index.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | marimo-team/marimo-lens | c1-build | MMM | HHH | MHH | HHH | packages/protocol/src/bounded-text.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | marimo-team/marimohub | c5-build | MMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMM | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHH | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHMM | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHH | packages/iac/src/generated.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | marimo-team/mdx-marimo | c3-marimo-team-mdx-marimo-docs-b | MMF | HHF | MMF | HHF | packages/islands-bridge/src/browser/assets.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | MatesEngineer/fastqr | c4-playground-build | MFF | HFF | MFM | HFF | npm/fastqr/README.md | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | Michael-Obele/svelte-motion | c6-studio-build | M | H | M | H | apps/studio/README.md | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | mikesandoval10creator/Guardian-Praeventio | c1-typecheck | M | H | M | H | capacitor.config.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | Moltenship/time | c4-build | MMMMMMMMMMMMMMMMMMM | HHHHHHHHHHHHMMHHHHH | HHHHHHHHHHMHHHHMMMM | HHHHHHHHHHHHHHHHHHH | packages/ics/src/index.ts | .github | none | 0 | 0 | 2 |
| linux-arm64-musl | gha | Mr-Dark-debug/Moonfold | c2-knip-check | MMN | HHN | MMN | HHN | .coderabbit.config.ts | .vscode | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | MrHacker26/viteplus-playground | c1-test | M | H | M | H | packages/utils/src/index.ts | .vscode | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | mrpiotr-dev/shortcutter | c1-build | MMMMMMF | HHHHHHF | MHHHHHF | HHHHHHF | packages/core/src/format.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | mst-mkt/serenity-emoji | c1-test-ci | M | H | M | H | packages/emoji/src/attribution.test.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | Muatasim-Aswad/job-tracker | c2-test | MMM | HHH | MMM |  | packages/shared/src/api/client.test.ts | – | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | Ngineer101/turbodiff | c1-build-app | M | H | M |  | .agents/skills/high-value-tests/SKILL.md | – | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | nightire/ainotation | c1-build-packages | MMMM | HHHH | MMMM | HHHH | packages/schema/src/images.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | num-scope/pix | c3-pix-desktop-build | MMMM | HHHH | MHHH | HHHH | apps/desktop/src/renderer/SessionContentDemoApp.tsx | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | ocaml/setup-ocaml | c1-build | MMMMM | HHHHH | HHHHM | HHHHH | packages/lint-opam/src/index.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | onmax/comark-ui | c1-packages-build | M | H | M | H | packages/annotate/README.md | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | paperboytm/spool | c5-build | MMMMMMMMMMMMMMMMMF | MHMMMHHHMHHHMHMHHF | HHMHMMHMHHHHHMHHHF | HHHHMHHHMHHHHHHHHF | packages/session-kit/src/crypto.ts | .github | none | 0 | 2 | 7 |
| linux-arm64-musl | gha | patryksztuczka/boberstack | c3-build | MMF | HHF | HMF | HHF | apps/desktop/src/desktop.errors.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | pdfme/pdfme | c1-lint | MMMMMMMMM | HHHHHHHHH | HHHHHHHHM | HHHHHHHHH | packages/generator/src/acroForm.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | peter-gy/anywidget-mcp | c3-build | MMMM | HHHH | HMMM | HHHH | packages/app/src/abort.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | peter-gy/pyobservablejs | c1-build | MMMMMM | HHHHHH | MMMMMH | HHHHHH | packages/runtime/src/arrow.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | phthalo-dev/typestyles | c2-build | MMM | HMH | MMH | HMH | packages/typestyles/src/at-property.ts | .github | none | 0 | 1 | 1 |
| linux-arm64-musl | gha | pingdotgg/t3code | c2-knip-check | MMN | HHN | MMN | HHN | .coderabbit.config.ts | .vscode | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | pkc918/mpc-plus | c4-docs-build | M | H | M | H | docs/README.md | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | PluxelJS/pluxel | c1-pluxel-internal-plugin-market | MMMMMMMF | HHHHHMHF | MMMMMMMF | HHHHHHHF | scripts/pack.mjs | .github | none | 0 | 0 | 1 |
| linux-arm64-musl | gha | pondorasti/pondorasti | c2-build | MMMMMMM | HHHMHHH | MHHHHHM | HHHMHHH | apps/buff/docs/history/codevisor-build-transcript.md | .github | none | 0 | 1 | 1 |
| linux-arm64-musl | gha | pradel/esbuild-node-externals | c1-build | MM | HH | MH | HH | esbuild-node-externals/README.md | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | pradel/stackspulse | c1-build | M | H | M | H | AGENTS.md | .vscode | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | qntx/nostr | c2-build | MMM | HMM | HHM | HHH | packages/nostr/bench/memory-index.bench.ts | .github | none | 0 | 0 | 2 |
| linux-arm64-musl | gha | Quackzoer/nix-homelab-tui-manager | c1-test | MMM | HMH | HMM | HHH | packages/core/src/actions.ts | .github | none | 0 | 0 | 1 |
| linux-arm64-musl | gha | release-drafter/release-drafter | c3-test-package-readiness | MMNM | HHNH | MHNH | HHNH | packages/cli/src/index.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | samebase/samebase | c4-check | MMMMMMMMFFFF | HHHHHHHHFFFF | HHHHHHFFFF | HHHHHHMFFFF | packages/identity-broker/scripts/generate-convex-functions.ts | .github | none | 0 | 1 | 0 |
| linux-arm64-musl | gha | saminnet/flarewatch | c4-build | M | H | M | H | apps/status-page/README.md | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | scatool/cli | c3-test | MM | HH | MH |  | packages/sdk/src/generated/client.gen.ts | – | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | ScobarDen/family-hub | c4-build | MM | HH | HM | HH | apps/web/AGENTS.md | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | ScoreSaber/encore | c2-encore-daemon-build | MM | HH | MM | HH | apps/daemon/build.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | SegaraRai/lingui-for | c3-build-plugin | MM | HH | MH | HH | packages/unplugin-markup-import/README.md | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | SegaraRai/stillwind | c4-stillwind-native-build-bindin | MMMF | HHHF | HHMF | HHHF | tools/webref/webref.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | shenghaoc/localcut | c6-check-build | M | H | M |  | .github/pull_request_template.md | – | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | silen-z/fiveway | c1-preparePublish | MMMMM | HHHHH | HHHMM | HHHHH | packages/fiveway-react/src/context.tsx | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | soybeanjs/vean-ui | c1-build-ui | MM | MM |  | MM | – | .github | none | 0 | 2 | 2 |
| linux-arm64-musl | gha | Specy/asm-editor | c1-asm-editor-monorepo-build-exam | MM | HH | MM | HH | packages/examples/README.md | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | spinualexandru/sourceshot | c2-build | MMMM | HHMH | MHMM | HHHH | packages/sourceshot-core/src/code-highlight.ts | .github | none | 0 | 0 | 1 |
| linux-arm64-musl | gha | stefvw93/weft | c5-build-static | MMMMMNM | HMMHHNH | HHMHHNH | HHHHHNH | packages/core/src/boundary/__type-tests__/boundary.tst.ts | .github | none | 0 | 0 | 2 |
| linux-arm64-musl | gha | stefvw93/wych | c1-build | MHM | HHH | MHH | HHH | packages/react/src/__fixtures__/devtools.ts | .claude | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | syumai/void-docs-ja-unofficial | c4-build-core | MMMMMMMM | HHHHHHHH | HMHHHMHH |  | packages/deploy-core/src/artifact-digest.ts | – | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | tedix-hq/tedix | c3-type-check | MMMMMMMMMMMMMFF | HHHHHHHHHHHHHFF | HHHHHHHHHHHMHFF | HHHHHHHHHHHHHFF | packages/worker-kit/src/artifacts-git-push.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | telemetry-dev/telemetry | c1-build | MMMMMMMMMMMMMMMMMFF | MMMMMMMMMMMMMMMMFFF |  | HHHHHHHHHHHHHHHHFFF | – | .github | none | 0 | 0 | 16 |
| linux-arm64-musl | gha | Tencent/cherry-markdown | c4-typecheck | MMMMMM | HHHHHH | MMHHHH | HHHHHH | packages/cherry-markdown/src/Cherry.config.js | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | thedannywahl/cssdoc | c1-build | MMMMMMMMMMMMMMMMMMMMMMMMMMM | HHHHHHHHHHHHHHHHHHHHHHHHHHH | MMMMMMMMMMMMMMMMMMMMMMMHMMM | HHHHHHHHHHHHHHHHHHHHHHHHHHH | packages/spec/src/index.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | theogmiguel/houston | c4-build | MNNNN | HNNNN | MNNNN | HNNNN | apps/web/index.html | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | ThinkEx-OSS/thinkex | c4-ciBuild | M | H | M | H | .content-collections/cache/content-collection-config.mjs | .wrangler | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | Thisisjuke/skills-benchmark | c2-thisisjuke-skillbench-web-bui | MMMMMMMMMMMM | HHHHHHHHHHHH | MHHHHHHHHHHH | HHHHHHHHHHHH | packages/invocation-contract/README.md | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | Threadlines/threadlines | c3-build | M | H | M | H | apps/marketing/astro.config.mjs | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | tinas/formtree | c3-build | MMMMMMMMMM | HHHHHHMHMH | MHHMMMMMMM | HHHHHHHHMH | packages/core/src/definitions/array-of.ts | .github | none | 0 | 1 | 2 |
| linux-arm64-musl | gha | TituxMetal/FORK-ardoise | c1-prisma-generate | M | H | M | H | apps/api/prisma.config.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | tyler-mitchell/type-atlas | c3-build | MMMM | HHHH | HMHH | HHHH | atlascii/README.md | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | TypeCellOS/BlockNote | c5-build-site | MNMF | HNHF | MNHF | HNHF | examples/01-basic/01-minimal/README.md | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | usekaneo/kaneo | c1-build | MMMHMMHMHHHHMHHMMN | HHHHHHHHHHHHHHHHHN | HHHMHHHHHHHHHHHHMN | HHHHHHHHHHHHHHHHHN | packages/importers/src/http.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | Vaalley/pokemouille | c2-test | MMM | HHH | HMM | HHH | packages/pokemon-data/src/games.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | vite-hub/vitehub | c2-build | MMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMM | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHH | HMHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHH | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHH | packages/icons/scripts/build.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | Vulcio/Oneverse | c3-build | MMMM | HHHH | HHHM | HHHH | packages/secret-crypto/src/index.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | wobsoriano/lexical-vue | c1-ready | MMF | HHF | MMF | HHF | packages/lexical-vue/src/LexicalAutoEmbedPlugin.tsx | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | wobsoriano/trpc-nuxt | c1-build-lib | M | H | M | H | src/client/create-trpc-nuxt-client.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | xaviergonz/mobx-keystone | c2-mobx-keystone-build-docs | NNNNNMNF | NNNNNHNF | NNNNNMNF | NNNNNHNF | packages/lib/src/action/CallKind.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | xcvzmoon/pdfcn-vue | c3-test | M | H | M |  | apps/website/app/lib/block-sample.test.ts | – | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | yielded-dev/sync | c5-build | MMMMMMMMMM | HHHHHHHHHH | HHHHHHHHHM | HHHHHHHHHH | docs/PUBLIC_API.md | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | yuichkun/unworklet | c3-build | M | H | M | H | packages/core/src/client.ts | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | ZelinZhu-Richard/z9code | c2-i18n-check | M | H | M |  | apps/desktop/scripts/i18n-generate.mjs | – | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | Zhangdroid/drever | c6-build-packages | MMMMMMMMMMMMMMMMMM | HHHHHHHHHHHHHHHHHH | HHHHHMHHHHHHHHHHHH | HHHHHHHHHHHHHHHHHH | packages/brand/scripts/generate-tokens.mjs | .github | none | 0 | 0 | 0 |
| linux-arm64-musl | gha | zyyyyynnn/Prelude | c2-build | M | H | M |  | index.html | – | none | 0 | 0 | 0 |
| linux-x64-musl | gha | 0xethen/bogey | c3-web-build | M | H | M | H | apps/web/README.md | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | 2234839/silkpulse | c1-build | MMMMM | HHHHH | HHHMM |  | packages/sdk/src/bridge-socket.ts | – | none | 0 | 0 | 0 |
| linux-x64-musl | gha | 851-labs/tokenmaxxing | c1-build | MMM | HHH | HHM | HHH | apps/www/src/components/animated-value.tsx | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | actions-marketplace-validations/ocaml_setup-ocaml | c1-build | MMMMM | HHHHH | HHHMM | HHHHH | lint-opam/README.md | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | agritheory/stonecrop | c1-build | MMMMMMMMMM | HHHHHHHHHH | MMMHHHHHHH | HHHHHHHHHH | schema/src/badge.ts | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | akshat-OwO/flaggy | c2-build | MM | HH | MM | HH | packages/ui/src/components/ui/accordion.tsx | .vscode | none | 0 | 0 | 0 |
| linux-x64-musl | gha | aletheics/zeno | c3-zeno-desktop-build | MMMM | HHHH | MHHH | HHHH | apps/desktop/src/renderer/SessionContentDemoApp.tsx | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | alexgaudon/tallyo | c3-build | MMMMM | HHMHH | MMHHM | HHHHH | apps/server/src/lib/merchant-matching.ts | .github | none | 0 | 0 | 1 |
| linux-x64-musl | gha | allure-framework/allure-js | c1-build | MM | MM |  | MM | – | .github | none | 0 | 2 | 2 |
| linux-x64-musl | gha | allure-framework/allure3 | c1-vp-build | MMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMM | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHH | MHMHMHMHMMHHMHMHMMHHMHMHMHMHMHMHMHMHMHMHMHMHMHMHMHMMHMMMMMMMMHHMHHMMHHMMHHMMHHMHMHM | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHH | .yarn/releases/yarn-4.18.1.cjs | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | AndersCan/mantaq | c4-docs-build | M | H | M | H | apps/docs/astro.config.mjs | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | AndrewIngram/tupl | c3-tupl-example-basic-build | M | H | M | H | examples/basic/src/index.ts | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | antdv-next/vue-vapor-component | c1-build | MMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMM | MMHHMHHHHHMHHMHMMMMMMMMMMMMMMMMMMMMMMMMH | HHMMMHHMHHHHHHHHMMMMMMMMMMMMMMMMMMMMMMMM | HHHHHHHHHHHHHHHMMMMMMMMMMMMMMMMMMMMMMMMH | packages/checkbox/src/Checkbox.vue | .github | none | 0 | 24 | 29 |
| linux-x64-musl | gha | awaiden/dialex | c1-build | MMMMMM | HHHHHH | MHHHHH | HHHHHH | packages/core/src/client/angular.ts | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | aybinv7/capuchoo | c4-capuchoo-cli-build | MM | HH | MM | HH | packages/core/src/app-identity.ts | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | aybinv7/cladd-vue | c3-cladd-vue-build | M | H | M | H | packages/ui/src/calendar/Calendar.vue | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | baxyz/folioscope | c2-build | MMM | HHH | HHM | HHH | scripts/ensure-wasm.ts | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | besscroft/etf | c3-website-build | M | H | M | H | apps/website/README.md | .agents | none | 0 | 0 | 0 |
| linux-x64-musl | gha | beyland-dev/sprue | c1-build | MMMMMMMMMMMM | HHHHHHHHHHHH | MHMHHHHHHHHM | HHHHHHHHHHHH | apps/review/index.html | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | binbianlong/vibe-coding-game | c2-build | MMMM | HHMH | HMMH | HHHH | apps/api/src/app.ts | .github | none | 0 | 0 | 1 |
| linux-x64-musl | gha | boringContributor/inb.sh | c2-build | MMM | HMH | HHM | HHH | packages/cli/src/index.ts | .github | none | 0 | 0 | 1 |
| linux-x64-musl | gha | botiverse/raft-design | c1-botiverse-raft-ui-build | M | H | M | H | packages/ui/AGENTS.md | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | braintrustdata/braintrust-sdk-javascript | c1-build | MMHHHHMHMMMMM | HHHHHHHHHHHHH | HHHHHHHHHHMHH | HHHHHHHHHHHHH | dev-packages/seinfeld/src/cassette.ts | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | brandhaug/b2b-saas-starter | c4-build | MMMMFF | MHHHMFFFF | MMHHHFMFF | HHHHHMFFFF | AGENTS.md | .github | none | 0 | 1 | 2 |
| linux-x64-musl | gha | buildlucid/lucid-client | c1-build | MMMMMMMMMMMM | HHMHMMHHMHMH | HHHHHHHHHHMM |  | apps/playground/astro.config.mjs | – | none | 0 | 0 | 5 |
| linux-x64-musl | gha | builtbystef/better-screenshots | c1-build | M | H | M | H | apps/web/src/components/ui/button.tsx | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | cabinet-fe/ultra-ui | c3-build | MMMMMMMMMMMM | MHMHHMHHMHHM | HHHHHHHHHHHM | HHHHHHHHHHHH | packages/sheet/scripts/build-workers.ts | .github | none | 0 | 0 | 5 |
| linux-x64-musl | gha | chenxin-yan/crust | c3-build-task | MMMMMMMMMMMMMMMMMMMMMMF | HHHHHHHHHHHHHHHHHHHHHHF | HHMHHHHHHHHHHHHHHHHHHHF | HHHHHHHHHHHHHHHHHHHHHHF | packages/utils/README.md | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | ches3/anideck | c1-build | M | H | M | H | packages/api/src/app.ts | .vscode | none | 0 | 0 | 0 |
| linux-x64-musl | gha | chlbri/new-package | c5-ci | M | H | M |  | .agents/skills/analyze-tests/SKILL.md | – | none | 0 | 0 | 0 |
| linux-x64-musl | gha | cloudflare/cloudflare-os | c2-build-app | NM | NH | NM |  | packages/error-reporting/src/index.ts | – | none | 0 | 0 | 0 |
| linux-x64-musl | gha | cloudflare/kumo | c1-build-docs | MMMM | HHHM | MMMM | HHHM | packages/kumo-docs-astro/scripts/extract-demo-examples.ts | .github | none | 0 | 1 | 1 |
| linux-x64-musl | gha | CoKoii/vite-plus-monorepo | c1-build | MM | HH | HM | HH | apps/web/index.html | docker | none | 0 | 0 | 0 |
| linux-x64-musl | gha | danieljvdm/effect-cf | c4-effect-cf-build | M | H | M | H | packages/effect-cf/src/AiGateway.ts | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | deathemperor/infinitus | c2-knip-check | MMN | HHN | MMN | HHN | .coderabbit.config.ts | .vscode | none | 0 | 0 | 0 |
| linux-x64-musl | gha | diegoavalon/pulse | c4-frontend-build | M | H | M | H | apps/frontend/AGENTS.md | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | dimaggi-ai/d4research | c2-build | MN | HN | MN | HN | apps/web/e2e/PodcastPlayerFixture.tsx | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | dineug/erd-editor | c4-build | MMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMM | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHH | MMMMMMMMMMMMMMMMMMMMMMMMMMMMHHHH | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHH | build-target.ts | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | discordkit/discordkit | c5-build | MMMMMMMM | MMMMMMHH | HMMMMMMH | HHHHHHHM | packages/client/src/application-commands/types/ApplicationCommandOptionType.ts | .github | none | 0 | 1 | 6 |
| linux-x64-musl | gha | dmmulroy/cf-workflow-pool | c1-test | MMMMMM | HHHHHH | HHHMHH | HHHHHH | packages/shared-infrastructure/vite.config.ts | docs | none | 0 | 0 | 0 |
| linux-x64-musl | gha | dr1tch/grove | c3-build | MM | HH | MH | HH | electron.vite.config.ts | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | Effect-TS/slopcop | c3-build-web | M | H | M | H | apps/web/index.html | docs | none | 0 | 0 | 0 |
| linux-x64-musl | gha | elecdeer/tsuke | c4-build | MM | HH | MH | HH | apps/ledger/.void/db.d.ts | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | evcc-io/evcc | c1-lint-format | MM | HH | MH | HH | assets/css/app.css | .vscode | none | 0 | 0 | 0 |
| linux-x64-musl | gha | Fausto95/lucent | c1-build | M | H | M | H | packages/bindgen/src/android.ts | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | FDFZers/ffhub-frontend-monorepo | c1-build | MM | MH | HM | HH | apps/auth/index.html | .github | none | 0 | 0 | 1 |
| linux-x64-musl | gha | fossamagna/react-router-amplify | c1-pack | MM | HH | HM | HH | packages/amplify-adapter-react-router/src/adapter.ts | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | freecorps/freecorpsNFE | c4-test-packages | M | H | M | H | apps/console/api-proxy.ts | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | frontsail-ai/aspicio | c2-build | MMMMMMMMMMMMMMMMMMMMM | HHHHHHMMHHMHMHHMHMMHH | MHHHHMMMMMMMMMMMHMHMM | HHHHHHHHHHHHHHHHHHHHH | packages/core/src/camera/camera2d.ts | .github | none | 0 | 0 | 7 |
| linux-x64-musl | gha | goat-si/goat | c1-build | M | H | M | H | apps/desktop/src/cua/notices/LICENSE.md | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | hamedniroomand/nuxt-layerscope | c2-nuxt-layerscope-build | MMM | MHH | MMM | MHH | packages/devtools-client/src/App.vue | .github | none | 0 | 1 | 1 |
| linux-x64-musl | gha | hehehai/x-hiring | c1-build-all | M | H | M | H | apps/web/src/components/features/app/auth/auth-layout.tsx | docs | none | 0 | 0 | 0 |
| linux-x64-musl | gha | hwkd/neditor | c2-build | MMF | HMF | MMF | HMF | packages/neditor/src/editor.ts | .github | none | 0 | 1 | 1 |
| linux-x64-musl | gha | ian-pascoe/pi-extensions | c3-test-root | M | H | M | H | packages/pi-context-management/src/checkpoint-adapter.ts | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | is3a-org/site | c2-build | MMM | HHH | HMH | HHH | packages/one-time-password-fragment/src/client/react.ts | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | jacobragsdale/basis-ui | c6-basis-gallery-build | M | H | M | H | packages/gallery/index.html | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | jamiedavenport/stet | c4-build | MMMMMMMMMMMMMMMMMMMMMMMMMMFFFF | HHHHHHHHHHHHHHHHHHHHHHHHHMFFFF | HHHHHHHHHMHHHHHHHHHHHHHHHHFFFF | HHHHHHHHHHHHHHHHHHHHHHHHHHFFFF | internal/brand/src/author-mark.tsx | .github | none | 0 | 0 | 1 |
| linux-x64-musl | gha | jamiedavenport/tanstack | c1-build | MM | HH | MH | HH | packages/tanstack/src/index.ts | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | jeffnyman/quendor | c3-test | MMFF | HHFF | MHFF | HHFF | packages/quendor/src/aiff.ts | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | JunaYa/ddu | c4-build | MMMMM | HHHMH | HHMHM | HHHHH | packages/iconography/src/icons/icons.tsx | .github | none | 0 | 0 | 1 |
| linux-x64-musl | gha | k0chiii/Refine-demo | c3-build | MM | MM |  | HH | – | .github | none | 0 | 0 | 2 |
| linux-x64-musl | gha | klink-ing/squircle | c4-klinking-squircle-build | M | H | M | H | package/scripts/build.ts | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | Koutaro-Hanabusa/myslides | c3-build | MFF | HMFFF | MFF | HMFFF | packages/db/src/index.ts | .github | none | 0 | 1 | 1 |
| linux-x64-musl | gha | kyu-rong/webview-ts | c3-build | MMMMMMMMMMMM | HHHHHHHHHHHH | HMHMMHHMMHMH | HHHHHHHHHHHH | packages/shared/src/connection/ConnectionRegistry.ts | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | langgenius/dify | c6-e2e-web-build | M | H | M | H | e2e/scripts/common.ts | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | lcweden/loudness-worklet | c4-application-build | M | H | M | H | packages/application/src/app.d.ts | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | libondev/pxd | c1-typecheck | M | H | M | H | env.d.ts | .vscode | none | 0 | 0 | 0 |
| linux-x64-musl | gha | lmarkmann/proofbox | c2-web-build | MM | MH | HM | HH | apps/web/CHANGELOG.md | .github | none | 0 | 0 | 1 |
| linux-x64-musl | gha | load-game/gamedev | c3-viewer-build | M | H | M | H | packages/core/World.js | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | mangowm/mangowm.github.io | c4-build | MMHHHMMMMM | HHHHHHHHHH | HMHHHHHHHH | HHHHHHHHHH | packages/og/src/index.ts | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | marimo-team/marimo-lens | c1-build | MMM | HHH | MHH | HHH | packages/protocol/src/bounded-text.ts | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | marimo-team/marimohub | c5-build | MMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMM | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHH | HHHHMHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHMMHM | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHH | packages/host-protocol/src/async.ts | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | marimo-team/mdx-marimo | c3-marimo-team-mdx-marimo-docs-b | MMF | HHF | MMF | HHF | packages/islands-bridge/src/browser/assets.ts | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | MatesEngineer/fastqr | c4-playground-build | MMFF | HHFF | HMFF | HHFF | npm/fastqr/README.md | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | Michael-Obele/svelte-motion | c6-studio-build | M | H | M | H | apps/studio/README.md | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | mikesandoval10creator/Guardian-Praeventio | c1-typecheck | M | H | M | H | capacitor.config.ts | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | Moltenship/time | c4-build | MMMMMMMMMMMMMMMMMMM | HHHHHHHHHHHHMMHHHHH | HMHHHHHHHHHHHHHMMMM | HHHHHHHHHHHHHHHHHHH | packages/calendar-temporal/src/clock/calendar-clock.ts | .github | none | 0 | 0 | 2 |
| linux-x64-musl | gha | Mr-Dark-debug/Moonfold | c2-knip-check | MMN | HHN | MMN | HHN | .coderabbit.config.ts | .vscode | none | 0 | 0 | 0 |
| linux-x64-musl | gha | MrHacker26/viteplus-playground | c1-test | M | H | M | H | packages/utils/src/index.ts | .vscode | none | 0 | 0 | 0 |
| linux-x64-musl | gha | mrpiotr-dev/shortcutter | c1-build | MMMMMMF | HHHHHHF | MHHHHHF | HHHHHHF | packages/core/src/format.ts | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | mst-mkt/serenity-emoji | c1-test-ci | M | H | M | H | packages/emoji/src/attribution.test.ts | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | Muatasim-Aswad/job-tracker | c2-test | MMM | HHH | MMM |  | packages/shared/src/api/client.test.ts | – | none | 0 | 0 | 0 |
| linux-x64-musl | gha | Ngineer101/turbodiff | c1-build-app | M | H | M |  | .agents/skills/high-value-tests/SKILL.md | – | none | 0 | 0 | 0 |
| linux-x64-musl | gha | nightire/ainotation | c1-build-packages | MMMM | HHHH | MMMM | HHHH | packages/schema/src/images.ts | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | num-scope/pix | c3-pix-desktop-build | MMMM | HHHH | MHHH | HHHH | apps/desktop/src/renderer/SessionContentDemoApp.tsx | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | ocaml/setup-ocaml | c1-build | MMMMM | HHHHH | HHHHM | HHHHH | packages/lint-doc/src/index.ts | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | onmax/comark-ui | c1-packages-build | M | H | M | H | packages/annotate/README.md | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | paperboytm/spool | c5-build | MMMMMMMMMMMMMMMMMF | MHMHMMHHMHMHHHMHHF | HHHMHMHHHHHHMHMHHF | HHHHHHHHHHHHHHHHHF | packages/session-view/src/build-output.test.ts | .github | none | 0 | 0 | 7 |
| linux-x64-musl | gha | patryksztuczka/boberstack | c3-build | MMM | HHH | HHM |  | apps/web/index.html | – | none | 0 | 0 | 0 |
| linux-x64-musl | gha | pdfme/pdfme | c1-lint | MMMMMMMMM | HHHHHHHHH | HHHHHHHHM | HHHHHHHHH | packages/schemas/src/barcodes/constants.ts | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | peter-gy/anywidget-mcp | c3-build | MMMM | HHHH | HMMM | HHHH | packages/app/src/abort.ts | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | peter-gy/pyobservablejs | c1-build | MMMMMM | HHHHHH | MMMMMH | HHHHHH | packages/runtime/src/arrow.ts | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | phthalo-dev/typestyles | c2-build | MMM | HMH | MMH | HMH | packages/typestyles/src/at-property.ts | .github | none | 0 | 1 | 1 |
| linux-x64-musl | gha | pingdotgg/t3code | c2-knip-check | MMN | HHN | MMN | HHN | .coderabbit.config.ts | .vscode | none | 0 | 0 | 0 |
| linux-x64-musl | gha | pkc918/mpc-plus | c4-docs-build | M | H | M | H | docs/README.md | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | PluxelJS/pluxel | c1-pluxel-internal-plugin-market | MMMMMMMF | HHHHHMHF | MMMMMMMF | HHHHHHHF | scripts/pack.mjs | .github | none | 0 | 0 | 1 |
| linux-x64-musl | gha | pondorasti/pondorasti | c2-build | MMMMMMM | HHHMHHH | MHHHHHM | MHHHHHH | apps/biomarkers/README.md | .github | none | 0 | 1 | 1 |
| linux-x64-musl | gha | pradel/esbuild-node-externals | c1-build | MM | HH | MH | HH | esbuild-node-externals/README.md | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | pradel/stackspulse | c1-build | M | H | M | H | AGENTS.md | .vscode | none | 0 | 0 | 0 |
| linux-x64-musl | gha | qntx/nostr | c2-build | MMM | HMM | HHM | HHH | packages/nostr/bench/memory-index.bench.ts | .github | none | 0 | 0 | 2 |
| linux-x64-musl | gha | release-drafter/release-drafter | c3-test-package-readiness | MMNM | HHNH | MHNH | HHNH | packages/cli/src/index.ts | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | samebase/samebase | c4-check | MMMMMMMFFFF | HHHHHHHFFFF | HHHHHHMFFFF | HHHHHHHFFFF | packages/identity-broker/scripts/generate-convex-functions.ts | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | saminnet/flarewatch | c4-build | M | H | M | H | apps/status-page/README.md | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | scatool/cli | c3-test | MM | HH | MH |  | packages/sdk/src/generated/client.gen.ts | – | none | 0 | 0 | 0 |
| linux-x64-musl | gha | ScobarDen/family-hub | c4-build | MM | HH | HM | HH | apps/api/src/app/health.route.ts | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | ScoreSaber/encore | c2-encore-daemon-build | MM | HH | MM | HH | apps/daemon/build.ts | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | Sdju/projector | c4-build-app | M | H | M | H | feod.config.mjs | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | SegaraRai/lingui-for | c3-build-plugin | MM | HH | MH | HH | packages/unplugin-markup-import/README.md | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | SegaraRai/stillwind | c4-stillwind-native-build-bindin | MMMF | HHHF | HHMF | HHHF | tools/tailwind/banner-extraction.ts | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | shenghaoc/localcut | c6-check-build | M | H | M |  | .github/pull_request_template.md | – | none | 0 | 0 | 0 |
| linux-x64-musl | gha | silen-z/fiveway | c1-preparePublish | MMMMM | HHHHH | HHHMM | HHHHH | packages/fiveway-react/src/context.tsx | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | soybeanjs/vean-ui | c1-build-ui | MM | MM |  | MM | – | .github | none | 0 | 2 | 2 |
| linux-x64-musl | gha | Specy/asm-editor | c1-asm-editor-monorepo-build-exam | MM | HH | MM | HH | packages/examples/README.md | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | spinualexandru/sourceshot | c2-build | MMMM | HHMH | MHMM | HHHH | packages/sourceshot-core/src/code-highlight.ts | .github | none | 0 | 0 | 1 |
| linux-x64-musl | gha | stefvw93/weft | c5-build-static | MMMMMNM | HMMHMNH | HHMHHNH | HHHHHNH | packages/core/src/boundary/__type-tests__/boundary.tst.ts | .github | none | 0 | 0 | 3 |
| linux-x64-musl | gha | stefvw93/wych | c1-build | MHM | HHH | MHH | HHH | packages/react/src/__fixtures__/devtools.ts | .claude | none | 0 | 0 | 0 |
| linux-x64-musl | gha | syumai/void-docs-ja-unofficial | c4-build-core | MMMMMMMM | HHHHHHHH | HMHHHMHH |  | packages/deploy-core/src/artifact-digest.ts | – | none | 0 | 0 | 0 |
| linux-x64-musl | gha | tedix-hq/tedix | c3-type-check | MMMMMMMMMMMMMFF | HHHHHHHHHHHHHFF | HHHHHHHHHHHHMFF | HHHHHHHHHHHHHFF | packages/chat-transport/src/canonical-projection.test.ts | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | telemetry-dev/telemetry | c1-build | MMMMMMMMMMMMMMMMMFF | MMMMMMMMMMMMMMMMFFF |  | MMMMMMMMMMMMMMMMFFF | – | .github | none | 0 | 16 | 16 |
| linux-x64-musl | gha | Tencent/cherry-markdown | c4-typecheck | MMMMMM | HHHHHH | MMHHHH | HHHHHH | packages/cherry-markdown/src/Cherry.config.js | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | thedannywahl/cssdoc | c1-build | MMMMMMMMMMMMMMMMMMMMMMMMMMM | HHHHHHHHHHHHHHHHHHHHHHHHHHH | MMMMMMMMMMMMMMMMMMMMMMMHMMM | HHHHHHHHHHHHHHHHHHHHHHHHHHH | packages/spec/src/index.ts | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | theogmiguel/houston | c4-build | MNNNN | HNNNN | MNNNN | HNNNN | apps/web/index.html | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | ThinkEx-OSS/thinkex | c4-ciBuild | M | H | M | H | .content-collections/cache/content-collection-config.mjs | .wrangler | none | 0 | 0 | 0 |
| linux-x64-musl | gha | Thisisjuke/skills-benchmark | c2-thisisjuke-skillbench-web-bui | MMMMMMMMMMMM | HHHHHHHHHHHH | MHHHHHHHHHHH | HHHHHHHHHHHH | packages/invocation-contract/README.md | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | Threadlines/threadlines | c3-build | M | H | M | H | apps/marketing/astro.config.mjs | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | tinas/formtree | c3-build | MMMMMMMMMM | HHHHHHMHMH | MHHMMMMMMM | HHHHHHHHMH | packages/core/src/definitions/array-of.ts | .github | none | 0 | 1 | 2 |
| linux-x64-musl | gha | TituxMetal/FORK-ardoise | c1-prisma-generate | M | H | M | H | apps/api/prisma.config.ts | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | tyler-mitchell/type-atlas | c3-build | MMMM | HHHH | HMHH | HHHH | atlascii/README.md | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | TypeCellOS/BlockNote | c5-build-site | MNMF | HNHF | MNHF | HNHF | examples/01-basic/01-minimal/README.md | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | usekaneo/kaneo | c1-build | MMMHMHMMHHHHMHHMMN | HHHHHHHHHHHHHHHHHN | HHHHHHHMHHHHHHHHHN | HHHHHHHHHHHHHHHHHN | packages/email/src/brand.ts | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | Vaalley/pokemouille | c2-test | MMM | HHH | HHM | HHH | tools/sprites/src/item-icons.ts | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | vite-hub/vitehub | c2-build | MMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMMM | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHH | HHHHMHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHH | HHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHHH | packages/icons/scripts/build.ts | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | Vulcio/Oneverse | c3-build | MMMM | HHHH | HHHM | HHHH | packages/secret-crypto/src/index.ts | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | wobsoriano/lexical-vue | c1-ready | MMF | HHF | MMF | HHF | packages/lexical-vue/src/LexicalAutoEmbedPlugin.tsx | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | wobsoriano/trpc-nuxt | c1-build-lib | M | H | M | H | src/client/create-trpc-nuxt-client.ts | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | xaviergonz/mobx-keystone | c2-mobx-keystone-build-docs | NNNNNMNF | NNNNNHNF | NNNNNMNF | NNNNNHNF | packages/lib/src/action/CallKind.ts | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | xcvzmoon/pdfcn-vue | c3-test | M | H | M |  | apps/website/app/lib/block-sample.test.ts | – | none | 0 | 0 | 0 |
| linux-x64-musl | gha | yielded-dev/sync | c5-build | MMMMMMMMMM | HHHHHHHHHH | HHHHHHHHHM | HHHHHHHHHH | docs/PUBLIC_API.md | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | yuichkun/unworklet | c3-build | M | H | M | H | packages/core/src/client.ts | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | ZelinZhu-Richard/z9code | c2-i18n-check | M | H | M |  | apps/desktop/scripts/i18n-generate.mjs | – | none | 0 | 0 | 0 |
| linux-x64-musl | gha | Zhangdroid/drever | c6-build-packages | MMMMMMMMMMMMMMMMMM | HHHHHHHHHHHHHHHHHH | HHHHHHF | HHHHHHHF | packages/cli/agent-kit/skills/drever-author-deck/SKILL.md | .github | none | 0 | 0 | 0 |
| linux-x64-musl | gha | zyyyyynnn/Prelude | c2-build | M | H | M |  | index.html | – | none | 0 | 0 | 0 |

## Invalid repos

| target | machine | repo | case | reason |
|---|---|---|---|---|
| linux-arm64-gnu | gha | adihex/agentx | c1-zettel-build | no task summary (vp exited early) |
| linux-arm64-gnu | gha | All-Of-Us-Mods/Moondark | c1-test | preview: repo's vite-plus-test (removed in the preview) has no vitest bin |
| linux-arm64-gnu | gha | areal-project/AReaL-Harness | c6-design-build | install: other |
| linux-arm64-gnu | gha | bdbch/inksane | c3-build | cacheable tasks failed with the preview / environment |
| linux-arm64-gnu | gha | boardsesh/boardsesh | c6-check-board-render-version | nothing cacheable (cache disabled in task config) |
| linux-arm64-gnu | gha | braintree/braintree-web | c2-cdn-build | task graph/plan load error (config format, after `vp migrate`) |
| linux-arm64-gnu | gha | cascivo/cascivo | c6-cascivo-site-build | task graph: pnpm-workspace.yaml parse error |
| linux-arm64-gnu | gha | Chia1104/solyx | c4-solyx-desktop-build | task graph: pnpm-workspace.yaml parse error |
| linux-arm64-gnu | gha | cloudflare/cloudflare-os-workshop | c2-test | task graph/plan load error (config format, after `vp migrate`) |
| linux-arm64-gnu | gha | cloudflare/sandbox-sdk | c4-examples-check-bundles | cacheable tasks failed with the preview / environment |
| linux-arm64-gnu | gha | conao3/cloudflare-agents-sample | c1-check | cacheable tasks failed with the preview / environment |
| linux-arm64-gnu | gha | deltabox-studio/toolchain | c2-build-root | install: other |
| linux-arm64-gnu | gha | dmmulroy/cf-twitch | c1-cf-twitch-api-test-e2e-local | nothing cacheable (cache disabled in task config) |
| linux-arm64-gnu | gha | dmmulroy/overseer | c5-check | cacheable tasks failed with the preview / environment |
| linux-arm64-gnu | gha | eersnington/sideffect | c2-sideffect-build | install: other |
| linux-arm64-gnu | gha | Effect-TS/website | c1-check | cacheable tasks failed with the preview / environment |
| linux-arm64-gnu | gha | Eric-Song-Nop/codemirror-treesitter | c1-codemirror-treesitter-opendal | install: other |
| linux-arm64-gnu | gha | ferntheplant/baseline | c1-test | install: repo prepare script (effect-tsgo patch) fails with the preview |
| linux-arm64-gnu | gha | ferntheplant/fjorndotdev | c2-build | install: repo prepare script (effect-tsgo patch) fails with the preview |
| linux-arm64-gnu | gha | fguitton/vscode-gedcom | c3-build | no task summary (vp exited early) |
| linux-arm64-gnu | gha | gajus/zod-compiler | c4-startup-unplugin | cacheable tasks failed with the preview / environment |
| linux-arm64-gnu | gha | gjermundgaraba/clankersuite | c3-build | install: repo prepare script (effect-tsgo patch) fails with the preview |
| linux-arm64-gnu | gha | halo-dev/halo | c3-app-build | task graph: pnpm-workspace.yaml parse error |
| linux-arm64-gnu | gha | howmanysmall/web-template | c2-build | cacheable tasks failed with the preview / environment |
| linux-arm64-gnu | gha | hvnxdr/food-deliveries | c2-build | cacheable tasks failed with the preview / environment |
| linux-arm64-gnu | gha | junyudev/nodex | c4-build-resources-prepare | install: pnpm minimumReleaseAge |
| linux-arm64-gnu | gha | K-Mistele/stegosaurus | c6-test | install: repo prepare script (effect-tsgo patch) fails with the preview |
| linux-arm64-gnu | gha | kaitencloud/sdk-js | c1-build | task graph: pnpm-workspace.yaml parse error |
| linux-arm64-gnu | gha | kchobantonov/jsonforms-react-renderers | c4-build | cacheable tasks failed with the preview / environment |
| linux-arm64-gnu | gha | kenn-io/forge | c1-check | install: other |
| linux-arm64-gnu | gha | lilian1315/create-element | c1-build | task graph: pnpm-workspace.yaml parse error |
| linux-arm64-gnu | gha | nkzw-tech/codiff | c6-build | cacheable tasks failed with the preview / environment |
| linux-arm64-gnu | gha | nkzw-tech/fate | c2-build-docs | cacheable tasks failed with the preview / environment |
| linux-arm64-gnu | gha | noxaur/finite | c4-build | prep:clone |
| linux-arm64-gnu | gha | ohbug-org/ohbug | c1-build | install: registry bridge 504 |
| linux-arm64-gnu | gha | qntx/wallet | c3-qntx-wallet-chains-build | install: other |
| linux-arm64-gnu | gha | raisiqueira/taipa | c2-build | cacheable tasks failed with the preview / environment |
| linux-arm64-gnu | gha | retronew/ui-kit | c1-build | cacheable tasks failed with the preview / environment |
| linux-arm64-gnu | gha | rjdellecese/confect | c3-typecheck-inexact | install: repo prepare script (effect-tsgo patch) fails with the preview |
| linux-arm64-gnu | gha | scatool/cli | c3-test | install: registry bridge 504 |
| linux-arm64-gnu | gha | Sdju/projector | c4-build-app | install: other |
| linux-arm64-gnu | gha | SegaraRai/fetchlet | c2-fetchlet-web-build | nothing cacheable (cache disabled in task config) |
| linux-arm64-gnu | gha | SegaraRai/fraci | c2-build | nothing cacheable (cache disabled in task config) |
| linux-arm64-gnu | gha | sigle/sigle | c3-test | install: repo prepare script (effect-tsgo patch) fails with the preview |
| linux-arm64-gnu | gha | simoncrypta/rwgql | c1-bootstrap | install: other |
| linux-arm64-gnu | gha | taskylizard/kanikou | c2-check | task graph/plan load error (config format, after `vp migrate`) |
| linux-arm64-gnu | gha | tdeaks/stopcock | c1-build-packages | task graph/plan load error (config format, after `vp migrate`) |
| linux-arm64-gnu | gha | tobynguyen-works/oxim | c1-build | install: repo prepare script (effect-tsgo patch) fails with the preview |
| linux-arm64-gnu | gha | trident-rm/herkules | c2-build | cacheable tasks failed with the preview / environment |
| linux-arm64-gnu | gha | ubugeeei-prod/ox-content | c5-build-lsp | task graph: pnpm-workspace.yaml parse error |
| linux-arm64-gnu | gha | ueberBrot/monque | c2-build | install: repo prepare script (effect-tsgo patch) fails with the preview |
| linux-arm64-gnu | gha | ueberdosis/tiptap | c1-build | cacheable tasks failed with the preview / environment |
| linux-arm64-gnu | gha | videojs/video.js | c2-videojs-spf-build | cacheable tasks failed with the preview / environment |
| linux-arm64-gnu | gha | VV01T3K/vitask | c2-test | preview: repo's vite-plus-test (removed in the preview) has no vitest bin |
| linux-arm64-gnu | gha | WatsonC-hub/sensor_admin | c2-check | cacheable tasks failed with the preview / environment |
| linux-arm64-gnu | gha | webrune-tim/The-Autonomy-Protocol | c6-build-storybook | task graph: pnpm-workspace.yaml parse error |
| linux-arm64-gnu | gha | wildflowerhealthio/Wildflower | c3-pack | cacheable tasks failed with the preview / environment |
| linux-arm64-gnu | gha | wobsoriano/vitest-canvas-mock | c3-test-compat | nothing cacheable (cache disabled in task config) |
| linux-arm64-gnu | gha | x-ryoppippi/nishiki | c2-test | cacheable tasks failed with the preview / environment |
| linux-x64-gnu | gha | adihex/agentx | c1-zettel-build | no task summary (vp exited early) |
| linux-x64-gnu | gha | akshat-OwO/flaggy | c2-build | install: registry bridge 504 |
| linux-x64-gnu | gha | All-Of-Us-Mods/Moondark | c1-test | install: registry bridge 504 |
| linux-x64-gnu | gha | areal-project/AReaL-Harness | c6-design-build | install: other |
| linux-x64-gnu | gha | bdbch/inksane | c3-build | cacheable tasks failed with the preview / environment |
| linux-x64-gnu | gha | boardsesh/boardsesh | c6-check-board-render-version | nothing cacheable (cache disabled in task config) |
| linux-x64-gnu | gha | braintree/braintree-web | c2-cdn-build | task graph/plan load error (config format, after `vp migrate`) |
| linux-x64-gnu | gha | cascivo/cascivo | c6-cascivo-site-build | task graph: pnpm-workspace.yaml parse error |
| linux-x64-gnu | gha | Chia1104/solyx | c4-solyx-desktop-build | task graph: pnpm-workspace.yaml parse error |
| linux-x64-gnu | gha | cloudflare/cloudflare-os-workshop | c2-test | task graph/plan load error (config format, after `vp migrate`) |
| linux-x64-gnu | gha | cloudflare/sandbox-sdk | c4-examples-check-bundles | cacheable tasks failed with the preview / environment |
| linux-x64-gnu | gha | conao3/cloudflare-agents-sample | c1-check | cacheable tasks failed with the preview / environment |
| linux-x64-gnu | gha | deltabox-studio/toolchain | c2-build-root | install: other |
| linux-x64-gnu | gha | dmmulroy/cf-twitch | c1-cf-twitch-api-test-e2e-local | nothing cacheable (cache disabled in task config) |
| linux-x64-gnu | gha | dmmulroy/overseer | c5-check | cacheable tasks failed with the preview / environment |
| linux-x64-gnu | gha | eersnington/sideffect | c2-sideffect-build | install: other |
| linux-x64-gnu | gha | Effect-TS/website | c1-check | cacheable tasks failed with the preview / environment |
| linux-x64-gnu | gha | Eric-Song-Nop/codemirror-treesitter | c1-codemirror-treesitter-opendal | install: registry bridge 504 |
| linux-x64-gnu | gha | ferntheplant/baseline | c1-test | install: repo prepare script (effect-tsgo patch) fails with the preview |
| linux-x64-gnu | gha | ferntheplant/fjorndotdev | c2-build | install: repo prepare script (effect-tsgo patch) fails with the preview |
| linux-x64-gnu | gha | fguitton/vscode-gedcom | c3-build | no task summary (vp exited early) |
| linux-x64-gnu | gha | gajus/zod-compiler | c4-startup-unplugin | cacheable tasks failed with the preview / environment |
| linux-x64-gnu | gha | gjermundgaraba/clankersuite | c3-build | install: repo prepare script (effect-tsgo patch) fails with the preview |
| linux-x64-gnu | gha | halo-dev/halo | c3-app-build | task graph: pnpm-workspace.yaml parse error |
| linux-x64-gnu | gha | howmanysmall/web-template | c2-build | cacheable tasks failed with the preview / environment |
| linux-x64-gnu | gha | hvnxdr/food-deliveries | c2-build | cacheable tasks failed with the preview / environment |
| linux-x64-gnu | gha | jamiedavenport/tanstack | c1-build | install: registry bridge 504 |
| linux-x64-gnu | gha | junyudev/nodex | c4-build-resources-prepare | install: pnpm minimumReleaseAge |
| linux-x64-gnu | gha | K-Mistele/stegosaurus | c6-test | install: repo prepare script (effect-tsgo patch) fails with the preview |
| linux-x64-gnu | gha | kaitencloud/sdk-js | c1-build | task graph: pnpm-workspace.yaml parse error |
| linux-x64-gnu | gha | kchobantonov/jsonforms-react-renderers | c4-build | cacheable tasks failed with the preview / environment |
| linux-x64-gnu | gha | kenn-io/forge | c1-check | install: other |
| linux-x64-gnu | gha | lilian1315/create-element | c1-build | task graph: pnpm-workspace.yaml parse error |
| linux-x64-gnu | gha | nkzw-tech/codiff | c6-build | cacheable tasks failed with the preview / environment |
| linux-x64-gnu | gha | nkzw-tech/fate | c2-build-docs | cacheable tasks failed with the preview / environment |
| linux-x64-gnu | gha | noxaur/finite | c4-build | prep:clone |
| linux-x64-gnu | gha | ohbug-org/ohbug | c1-build | install: registry bridge 504 |
| linux-x64-gnu | gha | qntx/wallet | c3-qntx-wallet-chains-build | install: other |
| linux-x64-gnu | gha | raisiqueira/taipa | c2-build | cacheable tasks failed with the preview / environment |
| linux-x64-gnu | gha | retronew/ui-kit | c1-build | cacheable tasks failed with the preview / environment |
| linux-x64-gnu | gha | rjdellecese/confect | c3-typecheck-inexact | install: repo prepare script (effect-tsgo patch) fails with the preview |
| linux-x64-gnu | gha | SegaraRai/fetchlet | c2-fetchlet-web-build | nothing cacheable (cache disabled in task config) |
| linux-x64-gnu | gha | SegaraRai/fraci | c2-build | nothing cacheable (cache disabled in task config) |
| linux-x64-gnu | gha | sigle/sigle | c3-test | install: repo prepare script (effect-tsgo patch) fails with the preview |
| linux-x64-gnu | gha | simoncrypta/rwgql | c1-bootstrap | install: other |
| linux-x64-gnu | gha | taskylizard/kanikou | c2-check | task graph/plan load error (config format, after `vp migrate`) |
| linux-x64-gnu | gha | tdeaks/stopcock | c1-build-packages | task graph/plan load error (config format, after `vp migrate`) |
| linux-x64-gnu | gha | telemetry-dev/telemetry | c1-build | install: registry bridge 504 |
| linux-x64-gnu | gha | tobynguyen-works/oxim | c1-build | install: repo prepare script (effect-tsgo patch) fails with the preview |
| linux-x64-gnu | gha | trident-rm/herkules | c2-build | cacheable tasks failed with the preview / environment |
| linux-x64-gnu | gha | ubugeeei-prod/ox-content | c5-build-lsp | task graph: pnpm-workspace.yaml parse error |
| linux-x64-gnu | gha | ueberBrot/monque | c2-build | install: repo prepare script (effect-tsgo patch) fails with the preview |
| linux-x64-gnu | gha | ueberdosis/tiptap | c1-build | cacheable tasks failed with the preview / environment |
| linux-x64-gnu | gha | videojs/video.js | c2-videojs-spf-build | cacheable tasks failed with the preview / environment |
| linux-x64-gnu | gha | VV01T3K/vitask | c2-test | install: registry bridge 504 |
| linux-x64-gnu | gha | WatsonC-hub/sensor_admin | c2-check | cacheable tasks failed with the preview / environment |
| linux-x64-gnu | gha | webrune-tim/The-Autonomy-Protocol | c6-build-storybook | task graph: pnpm-workspace.yaml parse error |
| linux-x64-gnu | gha | wildflowerhealthio/Wildflower | c3-pack | cacheable tasks failed with the preview / environment |
| linux-x64-gnu | gha | wobsoriano/vitest-canvas-mock | c3-test-compat | nothing cacheable (cache disabled in task config) |
| linux-x64-gnu | gha | x-ryoppippi/nishiki | c2-test | cacheable tasks failed with the preview / environment |
| linux-x64-gnu | gha | yuichkun/unworklet | c3-build | install: registry bridge 504 |
| linux-arm64-musl | gha | adihex/agentx | c1-zettel-build | install: other |
| linux-arm64-musl | gha | akshat-OwO/flaggy | c2-build | install: registry bridge 504 |
| linux-arm64-musl | gha | All-Of-Us-Mods/Moondark | c1-test | preview: repo's vite-plus-test (removed in the preview) has no vitest bin |
| linux-arm64-musl | gha | AnnaSuSu/Cadro | c3-typecheck | cacheable tasks failed with the preview / environment |
| linux-arm64-musl | gha | areal-project/AReaL-Harness | c6-design-build | install: other |
| linux-arm64-musl | gha | aybinv7/capubridge | c6-test-all | task graph/plan load error (config format, after `vp migrate`) |
| linux-arm64-musl | gha | bdbch/inksane | c3-build | cacheable tasks failed with the preview / environment |
| linux-arm64-musl | gha | boardsesh/boardsesh | c6-check-board-render-version | nothing cacheable (cache disabled in task config) |
| linux-arm64-musl | gha | braintree/braintree-web | c2-cdn-build | task graph/plan load error (config format, after `vp migrate`) |
| linux-arm64-musl | gha | cascivo/cascivo | c6-cascivo-site-build | task graph: pnpm-workspace.yaml parse error |
| linux-arm64-musl | gha | Chia1104/solyx | c4-solyx-desktop-build | task graph: pnpm-workspace.yaml parse error |
| linux-arm64-musl | gha | cloudflare/cloudflare-os-workshop | c2-test | task graph/plan load error (config format, after `vp migrate`) |
| linux-arm64-musl | gha | cloudflare/sandbox-sdk | c4-examples-check-bundles | cacheable tasks failed with the preview / environment |
| linux-arm64-musl | gha | cloudflare/vinext | c1-build | install: other |
| linux-arm64-musl | gha | conao3/cloudflare-agents-sample | c1-check | cacheable tasks failed with the preview / environment |
| linux-arm64-musl | gha | deltabox-studio/toolchain | c2-build-root | install: other |
| linux-arm64-musl | gha | dmmulroy/cf-twitch | c1-cf-twitch-api-test-e2e-local | cacheable tasks failed with the preview / environment |
| linux-arm64-musl | gha | dmmulroy/overseer | c5-check | cacheable tasks failed with the preview / environment |
| linux-arm64-musl | gha | eersnington/sideffect | c2-sideffect-build | install: other |
| linux-arm64-musl | gha | Effect-TS/website | c1-check | cacheable tasks failed with the preview / environment |
| linux-arm64-musl | gha | Eric-Song-Nop/codemirror-treesitter | c1-codemirror-treesitter-opendal | install: registry bridge 504 |
| linux-arm64-musl | gha | everton-dgn/boilerplate_solidjs | c6-build | cacheable tasks failed with the preview / environment |
| linux-arm64-musl | gha | ferntheplant/baseline | c1-test | install: repo prepare script (effect-tsgo patch) fails with the preview |
| linux-arm64-musl | gha | ferntheplant/fjorndotdev | c2-build | install: repo prepare script (effect-tsgo patch) fails with the preview |
| linux-arm64-musl | gha | fguitton/vscode-gedcom | c3-build | no task summary (vp exited early) |
| linux-arm64-musl | gha | gajus/zod-compiler | c4-startup-unplugin | install: other |
| linux-arm64-musl | gha | gjermundgaraba/clankersuite | c3-build | install: repo prepare script (effect-tsgo patch) fails with the preview |
| linux-arm64-musl | gha | halo-dev/halo | c3-app-build | prep:override-pre-install |
| linux-arm64-musl | gha | howmanysmall/web-template | c2-build | install: other |
| linux-arm64-musl | gha | hvnxdr/food-deliveries | c2-build | cacheable tasks failed with the preview / environment |
| linux-arm64-musl | gha | joeblew999/remy-auth | c3-remy-auth-build | budget |
| linux-arm64-musl | gha | junyudev/nodex | c4-build-resources-prepare | install: pnpm minimumReleaseAge |
| linux-arm64-musl | gha | K-Mistele/stegosaurus | c6-test | install: repo prepare script (effect-tsgo patch) fails with the preview |
| linux-arm64-musl | gha | kaitencloud/sdk-js | c1-build | task graph: pnpm-workspace.yaml parse error |
| linux-arm64-musl | gha | kchobantonov/jsonforms-react-renderers | c4-build | cacheable tasks failed with the preview / environment |
| linux-arm64-musl | gha | kenn-io/forge | c1-check | install: other |
| linux-arm64-musl | gha | KOU050223/animeishi | c1-test | budget |
| linux-arm64-musl | gha | lilian1315/create-element | c1-build | task graph: pnpm-workspace.yaml parse error |
| linux-arm64-musl | gha | nkzw-tech/codiff | c6-build | prep:override-pre-install |
| linux-arm64-musl | gha | nkzw-tech/fate | c2-build-docs | cacheable tasks failed with the preview / environment |
| linux-arm64-musl | gha | noxaur/finite | c4-build | prep:clone |
| linux-arm64-musl | gha | ohbug-org/ohbug | c1-build | install: registry bridge 504 |
| linux-arm64-musl | gha | qntx/wallet | c3-qntx-wallet-chains-build | install: other |
| linux-arm64-musl | gha | raisiqueira/taipa | c2-build | cacheable tasks failed with the preview / environment |
| linux-arm64-musl | gha | raylee-ai/lancer | c4-typecheck | cacheable tasks failed with the preview / environment |
| linux-arm64-musl | gha | retronew/ui-kit | c1-build | cacheable tasks failed with the preview / environment |
| linux-arm64-musl | gha | rjdellecese/confect | c3-typecheck-inexact | install: repo prepare script (effect-tsgo patch) fails with the preview |
| linux-arm64-musl | gha | Sdju/projector | c4-build-app | install: other |
| linux-arm64-musl | gha | SegaraRai/fetchlet | c2-fetchlet-web-build | nothing cacheable (cache disabled in task config) |
| linux-arm64-musl | gha | SegaraRai/fraci | c2-build | nothing cacheable (cache disabled in task config) |
| linux-arm64-musl | gha | sigle/sigle | c3-test | install: repo prepare script (effect-tsgo patch) fails with the preview |
| linux-arm64-musl | gha | simoncrypta/rwgql | c1-bootstrap | install: other |
| linux-arm64-musl | gha | taskylizard/kanikou | c2-check | task graph/plan load error (config format, after `vp migrate`) |
| linux-arm64-musl | gha | tdeaks/stopcock | c1-build-packages | task graph/plan load error (config format, after `vp migrate`) |
| linux-arm64-musl | gha | tobynguyen-works/oxim | c1-build | install: repo prepare script (effect-tsgo patch) fails with the preview |
| linux-arm64-musl | gha | trident-rm/herkules | c2-build | cacheable tasks failed with the preview / environment |
| linux-arm64-musl | gha | ubugeeei-prod/ox-content | c5-build-lsp | task graph: pnpm-workspace.yaml parse error |
| linux-arm64-musl | gha | ubugeeei-prod/oxlint-plugins | c2-build-rust | no task summary (vp exited early) |
| linux-arm64-musl | gha | ueberBrot/monque | c2-build | install: repo prepare script (effect-tsgo patch) fails with the preview |
| linux-arm64-musl | gha | ueberdosis/tiptap | c1-build | cacheable tasks failed with the preview / environment |
| linux-arm64-musl | gha | uinaf/design | c2-verifyPure | cacheable tasks failed with the preview / environment |
| linux-arm64-musl | gha | videojs/video.js | c2-videojs-spf-build | cacheable tasks failed with the preview / environment |
| linux-arm64-musl | gha | VV01T3K/vitask | c2-test | preview: repo's vite-plus-test (removed in the preview) has no vitest bin |
| linux-arm64-musl | gha | WatsonC-hub/sensor_admin | c2-check | cacheable tasks failed with the preview / environment |
| linux-arm64-musl | gha | webrune-tim/The-Autonomy-Protocol | c6-build-storybook | task graph: pnpm-workspace.yaml parse error |
| linux-arm64-musl | gha | wildflowerhealthio/Wildflower | c3-pack | preview: `vp pack` tsgo needs TypeScript >= 7.1 beta |
| linux-arm64-musl | gha | wobsoriano/vitest-canvas-mock | c3-test-compat | nothing cacheable (cache disabled in task config) |
| linux-arm64-musl | gha | x-ryoppippi/nishiki | c2-test | cacheable tasks failed with the preview / environment |
| linux-arm64-musl | gha | yielded-dev/agent | c5-test | cacheable tasks failed with the preview / environment |
| linux-x64-musl | gha | adihex/agentx | c1-zettel-build | install: other |
| linux-x64-musl | gha | All-Of-Us-Mods/Moondark | c1-test | preview: repo's vite-plus-test (removed in the preview) has no vitest bin |
| linux-x64-musl | gha | AnnaSuSu/Cadro | c3-typecheck | cacheable tasks failed with the preview / environment |
| linux-x64-musl | gha | areal-project/AReaL-Harness | c6-design-build | install: other |
| linux-x64-musl | gha | aybinv7/capubridge | c6-test-all | task graph/plan load error (config format, after `vp migrate`) |
| linux-x64-musl | gha | bdbch/inksane | c3-build | cacheable tasks failed with the preview / environment |
| linux-x64-musl | gha | boardsesh/boardsesh | c6-check-board-render-version | nothing cacheable (cache disabled in task config) |
| linux-x64-musl | gha | braintree/braintree-web | c2-cdn-build | task graph/plan load error (config format, after `vp migrate`) |
| linux-x64-musl | gha | cascivo/cascivo | c6-cascivo-site-build | task graph: pnpm-workspace.yaml parse error |
| linux-x64-musl | gha | Chia1104/solyx | c4-solyx-desktop-build | task graph: pnpm-workspace.yaml parse error |
| linux-x64-musl | gha | cloudflare/cloudflare-os-workshop | c2-test | task graph/plan load error (config format, after `vp migrate`) |
| linux-x64-musl | gha | cloudflare/sandbox-sdk | c4-examples-check-bundles | cacheable tasks failed with the preview / environment |
| linux-x64-musl | gha | cloudflare/vinext | c1-build | install: other |
| linux-x64-musl | gha | conao3/cloudflare-agents-sample | c1-check | cacheable tasks failed with the preview / environment |
| linux-x64-musl | gha | deltabox-studio/toolchain | c2-build-root | install: other |
| linux-x64-musl | gha | dmmulroy/cf-twitch | c1-cf-twitch-api-test-e2e-local | cacheable tasks failed with the preview / environment |
| linux-x64-musl | gha | dmmulroy/overseer | c5-check | cacheable tasks failed with the preview / environment |
| linux-x64-musl | gha | eersnington/sideffect | c2-sideffect-build | install: other |
| linux-x64-musl | gha | Effect-TS/website | c1-check | cacheable tasks failed with the preview / environment |
| linux-x64-musl | gha | Eric-Song-Nop/codemirror-treesitter | c1-codemirror-treesitter-opendal | cacheable tasks failed with the preview / environment |
| linux-x64-musl | gha | everton-dgn/boilerplate_solidjs | c6-build | cacheable tasks failed with the preview / environment |
| linux-x64-musl | gha | ferntheplant/baseline | c1-test | install: repo prepare script (effect-tsgo patch) fails with the preview |
| linux-x64-musl | gha | ferntheplant/fjorndotdev | c2-build | install: repo prepare script (effect-tsgo patch) fails with the preview |
| linux-x64-musl | gha | fguitton/vscode-gedcom | c3-build | no task summary (vp exited early) |
| linux-x64-musl | gha | gajus/zod-compiler | c4-startup-unplugin | install: other |
| linux-x64-musl | gha | gjermundgaraba/clankersuite | c3-build | install: repo prepare script (effect-tsgo patch) fails with the preview |
| linux-x64-musl | gha | halo-dev/halo | c3-app-build | prep:override-pre-install |
| linux-x64-musl | gha | howmanysmall/web-template | c2-build | install: other |
| linux-x64-musl | gha | hvnxdr/food-deliveries | c2-build | cacheable tasks failed with the preview / environment |
| linux-x64-musl | gha | joeblew999/remy-auth | c3-remy-auth-build | budget |
| linux-x64-musl | gha | jsnanigans/blac | c1-build | install: registry bridge 504 |
| linux-x64-musl | gha | junyudev/nodex | c4-build-resources-prepare | install: pnpm minimumReleaseAge |
| linux-x64-musl | gha | K-Mistele/stegosaurus | c6-test | install: repo prepare script (effect-tsgo patch) fails with the preview |
| linux-x64-musl | gha | kaitencloud/sdk-js | c1-build | task graph: pnpm-workspace.yaml parse error |
| linux-x64-musl | gha | kchobantonov/jsonforms-react-renderers | c4-build | cacheable tasks failed with the preview / environment |
| linux-x64-musl | gha | kenn-io/forge | c1-check | install: other |
| linux-x64-musl | gha | lilian1315/create-element | c1-build | task graph: pnpm-workspace.yaml parse error |
| linux-x64-musl | gha | nkzw-tech/codiff | c6-build | prep:override-pre-install |
| linux-x64-musl | gha | nkzw-tech/fate | c2-build-docs | cacheable tasks failed with the preview / environment |
| linux-x64-musl | gha | noxaur/finite | c4-build | prep:clone |
| linux-x64-musl | gha | ohbug-org/ohbug | c1-build | install: other |
| linux-x64-musl | gha | qntx/wallet | c3-qntx-wallet-chains-build | install: other |
| linux-x64-musl | gha | Quackzoer/nix-homelab-tui-manager | c1-test | cacheable tasks failed with the preview / environment |
| linux-x64-musl | gha | raisiqueira/taipa | c2-build | cacheable tasks failed with the preview / environment |
| linux-x64-musl | gha | raylee-ai/lancer | c4-typecheck | cacheable tasks failed with the preview / environment |
| linux-x64-musl | gha | retronew/ui-kit | c1-build | cacheable tasks failed with the preview / environment |
| linux-x64-musl | gha | rjdellecese/confect | c3-typecheck-inexact | install: repo prepare script (effect-tsgo patch) fails with the preview |
| linux-x64-musl | gha | SegaraRai/fetchlet | c2-fetchlet-web-build | nothing cacheable (cache disabled in task config) |
| linux-x64-musl | gha | SegaraRai/fraci | c2-build | nothing cacheable (cache disabled in task config) |
| linux-x64-musl | gha | sigle/sigle | c3-test | install: repo prepare script (effect-tsgo patch) fails with the preview |
| linux-x64-musl | gha | simoncrypta/rwgql | c1-bootstrap | install: other |
| linux-x64-musl | gha | taskylizard/kanikou | c2-check | task graph/plan load error (config format, after `vp migrate`) |
| linux-x64-musl | gha | tdeaks/stopcock | c1-build-packages | task graph/plan load error (config format, after `vp migrate`) |
| linux-x64-musl | gha | tobynguyen-works/oxim | c1-build | install: repo prepare script (effect-tsgo patch) fails with the preview |
| linux-x64-musl | gha | trident-rm/herkules | c2-build | cacheable tasks failed with the preview / environment |
| linux-x64-musl | gha | ubugeeei-prod/ox-content | c5-build-lsp | task graph: pnpm-workspace.yaml parse error |
| linux-x64-musl | gha | ubugeeei-prod/oxlint-plugins | c2-build-rust | no task summary (vp exited early) |
| linux-x64-musl | gha | ueberBrot/monque | c2-build | install: repo prepare script (effect-tsgo patch) fails with the preview |
| linux-x64-musl | gha | ueberdosis/tiptap | c1-build | cacheable tasks failed with the preview / environment |
| linux-x64-musl | gha | uinaf/design | c2-verifyPure | cacheable tasks failed with the preview / environment |
| linux-x64-musl | gha | videojs/video.js | c2-videojs-spf-build | cacheable tasks failed with the preview / environment |
| linux-x64-musl | gha | VV01T3K/vitask | c2-test | preview: repo's vite-plus-test (removed in the preview) has no vitest bin |
| linux-x64-musl | gha | WatsonC-hub/sensor_admin | c2-check | cacheable tasks failed with the preview / environment |
| linux-x64-musl | gha | webrune-tim/The-Autonomy-Protocol | c6-build-storybook | task graph: pnpm-workspace.yaml parse error |
| linux-x64-musl | gha | wildflowerhealthio/Wildflower | c3-pack | preview: `vp pack` tsgo needs TypeScript >= 7.1 beta |
| linux-x64-musl | gha | wobsoriano/vitest-canvas-mock | c3-test-compat | nothing cacheable (cache disabled in task config) |
| linux-x64-musl | gha | x-ryoppippi/nishiki | c2-test | cacheable tasks failed with the preview / environment |
| linux-x64-musl | gha | yielded-dev/agent | c5-test | cacheable tasks failed with the preview / environment |

## NEW3 re-check (2026-12-13)

Build under test: **`vite-plus@0.0.0-commit.92f0572ae9505054e5f2c79122dcc8cf4b00108b`** (vite-task pinned to NEW3
`fb9b87d8`; `vite: npm:@voidzero-dev/vite-plus-core@0.0.0-commit.92f0572a…`). It is the NEW2 preview tree plus that one pin
commit; see `round2/results/preview/NEW3.md`. Every record has `vp --version` and the installed `vite-plus` equal to
this version (240/240). Where a binding was detected it matches the target (cherry-markdown's yarn install lists both
libcs, as in NEW2; bun installs record no binding, as in NEW2).

**Repos:** the same 60 repos on every target, all valid on all four targets in the NEW2 P4. That is all 21 round-1 P4
repos that were valid everywhere, plus myslides (the shared-key fresh-entry case), plus the cheapest repos by NEW2 time.
Plan is `p4/plan-new3.json` in the public repo. Actions runs 49090878069 (arm64 gnu), 49090887686 (arm64 musl), 49090897505
(x64 gnu), 49090907281 (x64 musl): one job each, 3 lanes, no reruns. The procedure and verdict rules are the same as for
NEW2 (`--cache`, runs 1–4, readers grouped by cache key).

**VM rwo: skipped.** `round2/TIMING_ACTIVE` existed when I checked just before starting (09:08Z), so the 15 VM repos
were not rerun. The harness is staged at the VM's `exp/r2/p4h-new3` with a 15-repo plan if they are wanted later.

### Result against the pass rule (NEW3)

| target | repos tried | valid | cacheable tasks (run 1) | run-2 not hit | run-3 readers | false hits | suspects | fresh-entry hits | run-4 misses | false misses unexplained | tracking incomplete | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| linux-arm64-gnu | 60 | 60 | 301 | 30 | 125 | 0 | 0 | 0 | 11 | 0 | 0 | **PASS** |
| linux-x64-gnu | 60 | 60 | 301 | 30 | 124 | 0 | 0 | 0 | 10 | 0 | 0 | **PASS** |
| linux-arm64-musl | 60 | 60 | 270 | 24 | 121 | 0 | 0 | 0 | 5 | 0 | 0 | **PASS** |
| linux-x64-musl | 60 | 60 | 272 | 24 | 121 | 0 | 0 | 0 | 7 | 0 | 0 | **PASS** |

Per architecture: arm64 has 60 valid repos on gnu and 60 on musl (60 distinct, 60 on both); x64 has 60 on gnu and 60 on
musl (60 distinct, 60 on both). That is at least 40 per architecture and per target. Across all `run*.txt` there is no
"tracking incomplete", no "task communication failed", no `Text file busy`, `Bad system call`/SIGSYS, segfault or core
dump.

The same 60 repos under NEW2 had these totals:
- arm64-gnu: 301 tasks, 30 run-2 not hit, 0 false hits, 1 fresh-entry hit, 12 run-4 misses
- x64-gnu: 301, 30, 0, 1, 11
- arm64-musl: 272, 24, 0, 0, 7
- x64-musl: 272, 24, 0, 0, 5

Run-2 not-hit counts are identical on every target. The 2 fewer arm64-musl tasks are fiveway's (below).

### Per-repo comparison with NEW2

I compared each task's H/M/N/F letter in runs 1–4 by task name. Of 240 (target, repo) pairs, 203 are identical. 37 differ
(arm64-gnu 8, x64-gnu 12, arm64-musl 9, x64-musl 8), and every difference has a cause:
- **Probe file moved (33 pairs, run 3 only, plus run 4 for spool).** The run-3 probe picks one of the run-2 read files and
  is not stable between runs, so NEW3 often edited a different file than NEW2 did. Each changed task that missed in NEW3 is
  one of these:
  - a NEW3 probe reader
  - downstream of it: its miss reason is an output that run 3 rebuilt, for example `packages/redact/dist/detectors.js`
  - an explained run-4 miss (written-by-run)

  Each task that missed in NEW2 but hit in NEW3 is the same, measured against the NEW2 probe and explanations.
- **myslides gnu (arm64, x64):** `server#prebuild` H → M in run 3. It runs the same `cf workers types` in the same dir as
  `server#cf-typegen`, so they share one cache key. In NEW2 cf-typegen stored its fresh entry first and prebuild hit it
  (the NEW2 fresh-entry hit). In NEW3 both missed on the edit before either stored. This is ordering, not tracking.
  x64-gnu's two run-4 M → H changes are NEW2 written-by-run misses (`.cloudflare/types/index.d.ts` rewritten in the run)
  that didn't recur.
- **myslides arm64 musl:** `server#cf-typegen` fails on musl in both builds (workerd has no musl build), and vp bails,
  killing whatever is running (exit 137). Which siblings show F, and what the following run therefore finds missing
  ("probe edit not stored"), depends on timing.
- **silen-z/fiveway arm64 musl:** `@fiveway/inspector#build` fails in every run (run 1 F, so `preparePublish` doesn't
  run). The error is `@solidjs/compiler`'s wasm fallback: "Cannot find module '@napi-rs/wasm-runtime'". The install
  resolved +542 packages vs +545 in NEW2. **Not NEW3:** a recheck on arm64 musl with both builds back to back (runs
  49092854044 with the NEW2 build, 49092864630 with NEW3) fails identically with +541 packages. Installs use
  `--no-frozen-lockfile` against the live registry, so this is dependency drift since 12-12. Recheck output is in
  `new3/check-fiveway/`.

Per-repo table of the 37 changed pairs (generated from `new3/changes.jsonl`):

| target | repo | runs changed | probe NEW2 → NEW3 | miss/failure causes on the changed tasks |
|---|---|---|---|---|
| arm64-gnu | JunaYa/ddu | 3 | `packages/iconography/src/icons/icons.tsx` → `packages/hooks/src/index.ts` | run-3 reader of the probe |
| arm64-gnu | Koutaro-Hanabusa/myslides | 3 | same | run-3 reader of the probe; `server#prebuild` shares a cache key with `server#cf-typegen`: in NEW2 it hit cf-typegen's fresh entry, in NEW3 both missed before either stored |
| arm64-gnu | chenxin-yan/crust | 3 | `packages/tui/README.md` → `packages/utils/README.md` | run-3 reader of the probe |
| arm64-gnu | ocaml/setup-ocaml | 3 | `packages/lint-doc/src/index.ts` → `packages/lint-opam/src/index.ts` | run-3 reader of the probe |
| arm64-gnu | paperboytm/spool | 3,4 | `packages/session-kit/src/crypto.ts` → `packages/redact/src/detectors.ts` | downstream of the probe (reads output rebuilt in run 3), run-3 reader of the probe, written-by-run |
| arm64-gnu | pdfme/pdfme | 3 | `packages/schemas/src/barcodes/constants.ts` → `packages/cli/src/cjk-detect.ts` | run-3 reader of the probe |
| arm64-gnu | usekaneo/kaneo | 3 | `packages/importers/src/http.ts` → `packages/email/src/brand.ts` | downstream of the probe (reads output rebuilt in run 3), run-3 reader of the probe |
| arm64-gnu | yielded-dev/sync | 3 | `docs/PUBLIC_API.md` → `packages/sync/src/Action.ts` | run-3 reader of the probe |
| arm64-musl | JunaYa/ddu | 3 | `packages/iconography/src/icons/icons.tsx` → `packages/utils/src/datetime.ts` | run-3 reader of the probe |
| arm64-musl | Koutaro-Hanabusa/myslides | 3,4 | same | NEW2 failed task, NEW3 failed task, probe edit not stored (bail), run-3 reader of the probe; cf-typegen fails on musl, vp bails, which siblings get 137 depends on timing |
| arm64-musl | chenxin-yan/crust | 3 | `packages/style/README.md` → `packages/utils/README.md` | run-3 reader of the probe |
| arm64-musl | fossamagna/react-router-amplify | 3 | `packages/amplify-adapter-react-router/src/adapter.ts` → `packages/vite-plugin-react-router-amplify-hosting/src/determineRuntimeVersion.ts` | run-3 reader of the probe |
| arm64-musl | paperboytm/spool | 3,4 | `packages/session-kit/src/crypto.ts` → `packages/ui/src/components.tsx` | downstream of the probe (reads output rebuilt in run 3), run-3 reader of the probe, written-by-run |
| arm64-musl | pdfme/pdfme | 3 | `packages/generator/src/acroForm.ts` → `packages/cli/src/cjk-detect.ts` | run-3 reader of the probe |
| arm64-musl | silen-z/fiveway | 1,2,3,4 | same | NEW3 failed task, cold run, downstream of the probe (reads output rebuilt in run 3); `@fiveway/inspector#build` fails: dependency drift (see below) |
| arm64-musl | usekaneo/kaneo | 3 | `packages/importers/src/http.ts` → `packages/mcp/src/auth/auth-service.test.ts` | downstream of the probe (reads output rebuilt in run 3), run-3 reader of the probe |
| arm64-musl | yielded-dev/sync | 3 | `docs/PUBLIC_API.md` → `packages/sync/src/Action.ts` | run-3 reader of the probe |
| x64-gnu | 2234839/silkpulse | 3 | `packages/feature-detect/src/checks.ts` → `packages/sdk/src/bridge-socket.ts` | run-3 reader of the probe |
| x64-gnu | JunaYa/ddu | 3 | `packages/iconography/src/icons/icons.tsx` → `packages/utils/src/datetime.ts` | run-3 reader of the probe |
| x64-gnu | Koutaro-Hanabusa/myslides | 3,4 | same | run-3 reader of the probe, written-by-run; `server#prebuild` shares a cache key with `server#cf-typegen`: in NEW2 it hit cf-typegen's fresh entry, in NEW3 both missed before either stored |
| x64-gnu | chenxin-yan/crust | 3 | `packages/utils/README.md` → `packages/tui/README.md` | run-3 reader of the probe |
| x64-gnu | fossamagna/react-router-amplify | 3 | `packages/amplify-adapter-react-router/src/adapter.ts` → `packages/vite-plugin-react-router-amplify-hosting/src/determineRuntimeVersion.ts` | run-3 reader of the probe |
| x64-gnu | ocaml/setup-ocaml | 3 | `packages/setup-ocaml/src/cache.ts` → `packages/lint-doc/src/index.ts` | run-3 reader of the probe |
| x64-gnu | paperboytm/spool | 3,4 | `packages/session-view/src/build-output.test.ts` → `packages/session-kit/src/crypto.ts` | downstream of the probe (reads output rebuilt in run 3), run-3 reader of the probe, written-by-run |
| x64-gnu | pdfme/pdfme | 3 | `packages/cli/src/cjk-detect.ts` → `packages/generator/src/acroForm.ts` | run-3 reader of the probe |
| x64-gnu | pondorasti/pondorasti | 3 | `apps/buff/docs/history/codevisor-build-transcript.md` → `apps/biomarkers/README.md` | run-3 reader of the probe |
| x64-gnu | silen-z/fiveway | 3 | `packages/fiveway-react/src/context.tsx` → `packages/fiveway/src/action.ts` | downstream of the probe (reads output rebuilt in run 3), run-3 reader of the probe |
| x64-gnu | tyler-mitchell/type-atlas | 3 | `packages/language-server/CHANGELOG.md` → `atlascii/README.md` | run-3 reader of the probe |
| x64-gnu | yielded-dev/sync | 3 | `docs/PUBLIC_API.md` → `packages/sync/src/Action.ts` | run-3 reader of the probe |
| x64-musl | chenxin-yan/crust | 3 | `packages/utils/README.md` → `packages/tui/README.md` | run-3 reader of the probe |
| x64-musl | fossamagna/react-router-amplify | 3 | `packages/amplify-adapter-react-router/src/adapter.ts` → `packages/vite-plugin-react-router-amplify-hosting/src/determineRuntimeVersion.ts` | run-3 reader of the probe |
| x64-musl | paperboytm/spool | 3,4 | `packages/session-view/src/build-output.test.ts` → `packages/session-kit/src/crypto.ts` | downstream of the probe (reads output rebuilt in run 3), run-3 reader of the probe, written-by-run |
| x64-musl | pdfme/pdfme | 3 | `packages/schemas/src/barcodes/constants.ts` → `packages/cli/src/cjk-detect.ts` | run-3 reader of the probe |
| x64-musl | silen-z/fiveway | 3 | `packages/fiveway-react/src/context.tsx` → `packages/fiveway/src/action.ts` | downstream of the probe (reads output rebuilt in run 3), run-3 reader of the probe |
| x64-musl | tyler-mitchell/type-atlas | 3 | `atlascii/README.md` → `packages/language-server/CHANGELOG.md` | run-3 reader of the probe |
| x64-musl | usekaneo/kaneo | 3 | `packages/email/src/brand.ts` → `packages/mcp/src/auth/auth-service.test.ts` | run-3 reader of the probe |
| x64-musl | yielded-dev/sync | 3 | `docs/PUBLIC_API.md` → `packages/sync/src/Action.ts` | run-3 reader of the probe |

### Files (NEW3)

All paths are under `round2/results/p4/new3/`:
- `merged.json`: one record per (target, repo), with verdict fields.
- `explain.jsonl`: run-2/run-4 miss explanations; 0 unexplained.
- `report-body.md`: full per-target and per-repo tables in the NEW2 format.
- `compare.jsonl` and `changes.jsonl`: per-repo NEW2 vs NEW3 letters and causes.
- `raw/*.tgz`: artifacts, compressed.
- `check-fiveway/` (compressed).

Scripts are `scripts/refresh-new3.sh`, `compare.py` and `classify-changes.py`.

## NEW4 re-check (2026-12-13)

Build under test: **`vite-plus@0.0.0-commit.c2045d237c147f6c7165fb377edbe42f866923f0`** (vite-task pinned to NEW4
`5a449ad8`; `vite: npm:@voidzero-dev/vite-plus-core@0.0.0-commit.c2045d23…`). It is the NEW3 preview tree plus one pin
commit; see `round2/results/preview/NEW4.md`. Reference: the NEW3 P4 above. Every record has `vp --version` and the
installed `vite-plus` equal to this version (240/240). Detected bindings match the target (bun installs record none, as
in NEW2/NEW3). Local cache only, no remote cache.

**Repos:** the same 60 repos as NEW3 on every target (`p4/plan-new3.json` in the public repo). Actions in
wan9chi/fspy-linux-exp, one job per target, 3 shards x 3 lanes, budget 200 min, no reruns:
49145393898 (arm64 gnu), 49145404580 (x64 gnu), 49145415158 (x64 musl), 49147364594 (arm64 musl, best effort), after
the smoke run 49145153010 (2 repos, x64 gnu+musl). gnu ran on the host runner (ubuntu-24.04 / ubuntu-24.04-arm, kernel
7.0.0-1020-azure, glibc 2.39); musl in node:24-alpine under `docker run`. The VM rwo was not used (brief).

### Result against the pass rule (NEW4)

| target | repos tried | valid | cacheable tasks (run 1) | run-2 not hit | run-3 readers | false hits | suspects | fresh-entry hits | run-4 misses | false misses unexplained | tracking incomplete | KNOWN_B6 | KNOWN_B8 | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| linux-arm64-gnu | 60 | 60 | 301 | 31 | 141 | 0 | 0 | 0 | 8 | 0 | 0 | 0 | – | **PASS** |
| linux-x64-gnu | 60 | 60 | 301 | 31 | 141 | 0 | 0 | 0 | 9 | 0 | 0 | 0 | – | **PASS** |
| linux-x64-musl | 60 | 60 | 272 | 24 | 121 | 0 | 0 | 0 | 5 | 0 | 0 | 0 | – | **PASS** |
| linux-arm64-musl (best effort) | 60 | 60 | 272 | 24 | 123 | 0 | 0 | 0 | 5 | 0 | 0 | 0 | 0 | **PASS** |

Valid repos: arm64 60 gnu + 60 musl (60 distinct), x64 60 gnu + 60 musl (60 distinct): at least 40 per architecture on
the supported targets. Every run-2 not-hit and run-4 miss is explained (`explain.jsonl`: written-by-run, build-dir,
not-cached-before, probe-edit-not-stored; 0 unexplained). A scan of all 952 `run*.txt` for "tracking incomplete",
"couldn't record everything", "task communication failed", `Text file busy`, `Bad system call`/SIGSYS, segfault/SIGSEGV,
core dumps, exit 134/135/139 and panics finds nothing from NEW4 apart from the pre-existing musl launcher panic below.
No Next.js `next build`/Jest-SWC crash signature (KNOWN_B6) and no aarch64-musl spawn crash (KNOWN_B8) appeared.

The run-2 not-hit count on gnu is 31 vs 30 under NEW3. The extra one is myslides `server#prebuild`: it shares a cache
key with `server#cf-typegen` (same `cf workers types` in the same dir). Under NEW3 it hit cf-typegen's fresh entry in
run 2; under NEW4 both missed on the rewritten `.cloudflare/types/index.d.ts` before either stored (written-by-run,
ordering). arm64-musl tasks are 272 again (NEW3: 270): fiveway's `@fiveway/inspector#build`, which failed under NEW3 from
dependency drift, builds again.

### Per-repo comparison with NEW3

Of 240 (target, repo) pairs, 201 have identical H/M/N/F letters in runs 1–4. 39 differ (arm64-gnu 8, x64-gnu 12, x64-musl
6, arm64-musl 13). Each has a cause (`new4/changes.jsonl`, table in `new4/changes-table.md`):
- **Probe file moved (35 pairs).** The run-3 probe picks one of the run-2 read files and isn't stable between runs, so
  NEW4 often edited a different file than NEW3. Each changed NEW4 miss is a NEW4 probe reader, downstream of it (its
  miss reason is an output rebuilt in run 3) or an explained run-4 miss. Each NEW3 miss that NEW4 hit is the same against
  NEW3's probe.
- **myslides gnu (arm64, x64).** The probe moved (`apps/server/cloudflare.config.ts` → `apps/decks/scripts/build-slidev.mjs`),
  plus the shared-key ordering above. NEW3's run-3 misses on `api#build`, `db#build` and `web#cf-typegen` were NEW3's
  probe (`db#build`: "'apps/server/cloudflare.config.ts' modified") and `.cloudflare/types` rewrites; NEW4 hits them
  because its probe is unrelated, and verdict.py found no hit with the probe in its inputs.
- **myslides arm64-gnu run 4, a vp cache restore error (not tracking).** `web#cf-typegen` hit the entry that
  `web#prebuild` (same cache key) stored a moment earlier in the same run, then failed with "Cache restore failed …
  failed to extract the output archive: No such file or directory (os error 2)". vp bailed and `server#build` got 137.
  This is vp's cache restore path for a fresh entry written by a concurrent sibling with the same key; NEW3 → NEW4
  doesn't touch that code, and neither NEW2's nor NEW3's P4 logs show it. It's a one-off, timing-dependent vp issue in a
  repo whose two tasks share a key and write the same file, not an fspy failure. Logged for the vp cache owners.
- **myslides arm64-musl:** `server#cf-typegen` fails on musl (workerd has no musl build), vp bails; which siblings get 137
  is timing (as NEW3).
- **fiveway arm64-musl:** NEW3 failed `@fiveway/inspector#build` (dependency drift); it succeeds under NEW4, so runs 1–4
  differ (cold-run misses instead of F).

### Pre-existing on musl: launcher panic when the ELF interpreter is missing
On both musl targets, spool's `@spool/web#build` prerender and myslides' `cf` tasks start Cloudflare's glibc-linked
`workerd`. The launcher then prints `panicked at …/fspy_elf_loader/src/lib.rs:108:10: cannot open ELF interpreter:
Error(2)`. Without tracking, `execve` would fail with ENOENT, so the task fails either way ("Failed to fetch /: Internal
Server Error" for spool; workerd has no musl build). The same panic appears in the NEW3 P4 (x64-musl spool and myslides,
arm64-musl myslides) and the NEW2 P4 (myslides, mdx-marimo, tedix, slopcop, spool), so NEW4 didn't introduce it.
Difference from untracked: the caller sees a child that dies with a panic message instead of an ENOENT spawn error.
Not a blocker (not NEW4-only, same task outcome); a candidate for a cleaner error.

### Files (NEW4)
Under `round2/results/p4/new4/`: `merged.json`, `explain.jsonl` (0 unexplained), `report-body.md`, `compare.jsonl`,
`changes.jsonl`, `changes-table.md`, `raw/*.tgz`, `smoke/`. Scripts: `scripts/fetch-new4.sh`, `scripts/refresh-new4.sh`
(+ `compare.py`, `classify-changes.py`, whose columns read new2/new3 = NEW3/NEW4).
