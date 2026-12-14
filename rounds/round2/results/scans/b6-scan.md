# B6 scan: SWC wasm plugins, Jest worker threads, Next.js 16 cases

Static scan of the 335 round-1 repos at their pinned commits (Actions run https://github.com/wan9chi/fspy-linux-exp/actions/runs/48999326584, `scan/scan.py`, nothing executed), plus the round-1 traces in `results/{vm,cs,gha}`. 332 scanned; 3 failed: Self-Engine/self-engine, noxaur/finite, ottertrail/ottertrail (all return 404 on GitHub now; their round-1 traces were still checked). Superseded `*.attemptN` result dirs are excluded.

## Result

- **B6-flagged repos: 1, boardsesh/boardsesh.** `packages/web/next.config.mjs:488` has `swcPlugins`, and `packages/web/package.json` depends on `@swc-contrib/plugin-graphql-codegen-client-preset` 0.34.0. Its round-1 case c1-typecheck (vm, cs) loaded the plugin's `.wasm`. No other round-1 case loaded an SWC wasm plugin.
- Transitive only, not loaded in round 1: SegaraRai/stillwind (`@swc/plugin-prefresh` 13.0.0) and zintljs/zintl (12.19.0), both in `pnpm-lock.yaml` and neither under Next.js. None of their round-1 cases read the plugin. These two are listed but not added to A5.
- No `experimental.plugins` in any `.swcrc` or in swc options for `@swc/jest`, `swc-loader` or `unplugin-swc`. No Jest config has `workerThreads: true`. ubugeeei-prod/vize mentions `workerThreads`, but it is a benchmark field, not Jest. `next/jest` appears only in docs and agent skill files (cloudflare/vinext, Koutaro-Hanabusa/myslides).
- **Next.js 16 cases (strict): 34 cases on 27 repo-machine pairs (18 repos).** In each, the Next CLI ran and loaded `@next/swc`. This is the A5 list.
- Next.js 16 (broad): 76 cases on 39 pairs (24 repos). This adds 42 cases that loaded Next 16 JS in-process without `@next/swc` (knip, eslint-config-next, typecheck plugins, vitest).
- Next.js 15 cases that loaded `@next/swc`: 2. B6 also applies to Next 15, via Wasmer, but only with a plugin, and these have none. They are listed for completeness.
- **A5 list: 34 cases.** This is the strict Next 16 list. boardsesh c1-typecheck (vm, cs) is in it and is the only flagged case.

### Reconciling with round 1 (39 cases on 30 pairs)

I can't reproduce round 1's count exactly. The strict definition gives 34/27. Adding the two Next 15 `@next/swc` cases gives 36/29. Counting any Next 16 JS gives 76/39. Round 1's figure falls between the strict and broad counts. Every case in which the Next CLI started also loaded `@next/swc` (the two sets are identical), so the strict list is the complete set of cases in which Wasmtime could run.

## A5 case list (Next 16, Next CLI + @next/swc loaded)

| repo | machine | case | Next | command | round-1 classes |
|---|---|---|---|---|---|
| Moltenship/time | gha | c4-build | 16.4.6 | `vp run -r build` | PASS MISS_KIND EXTRA |
| Moltenship/time | vm | c4-build | 16.4.6 | `vp run -r build` | PASS MISS_KIND EXTRA |
| TypeCellOS/BlockNote | cs | c5-build-site | 16.4.6 | `vp run -r build:site` | PASS MISS_KIND EXTRA |
| TypeCellOS/BlockNote | vm | c5-build-site | 16.4.6 | `vp run -r build:site` | PASS MISS MISS_KIND EXTRA |
| aidenybai/cnfast | gha | c4-cnfast-benchmark-build | 16.3.3 | `vp run @cnfast/benchmark#build` | PASS MISS_KIND EXTRA |
| aidenybai/tailwind-stylex | gha | c2-demo-build | 16.3.1 | `vp run tailwind-stylex#build && vp run demo#build` | PASS MISS_KIND EXTRA |
| boardsesh/boardsesh | cs | c1-typecheck | 16.4.6 | `` | FLAKY CRASH_SIG MAIN_FAIL |
| boardsesh/boardsesh | vm | c1-typecheck | 16.4.6 | `` | PASS MISS_KIND EXTRA |
| cascivo/cascivo | gha | c1-build | 16.2.7 | `pnpm exec vp run -r build` | PASS MISS_KIND EXTRA |
| cascivo/cascivo | vm | c1-build | 16.2.7 | `pnpm exec vp run -r build` | PASS MISS_KIND EXTRA |
| discordkit/discordkit | gha | c3-e2e | 16.4.6 | `vp run e2e` | PASS MISS_KIND EXTRA |
| garden-co/jazz | gha | c5-build-vercel-docs | 16.2.11 | `pnpm --filter docs build` | PASS MISS MISS_KIND EXTRA |
| jamiedavenport/stet | gha | c3-tc | 16.2.12 | `vp run -r tc` | PASS MISS_KIND EXTRA |
| jamiedavenport/stet | gha | c4-build | 16.2.12 | `vp run -r build` | PASS MISS_KIND EXTRA |
| jamiedavenport/stet | vm | c3-tc | 16.2.12 | `vp run -r tc` | PASS MISS_KIND EXTRA |
| jamiedavenport/stet | vm | c4-build | 16.2.12 | `vp run -r build` | PASS MISS_KIND EXTRA |
| langgenius/dify | vm | c6-e2e-web-build | 16.4.6 | `vp run e2e:web:build` | PASS MISS MISS_KIND EXTRA |
| marimo-team/mdx-marimo | gha | c2-build | 16.2.11 | `vp run -r build` | PASS MISS_KIND EXTRA |
| marimo-team/mdx-marimo | vm | c2-build | 16.2.11 | `vp run -r build` | PASS MISS_KIND EXTRA |
| noxaur/finite | gha | c2-build | 16.4.3 | `vp run -r build` | PASS MISS_KIND EXTRA |
| noxaur/finite | gha | c4-build | 16.4.3 | `vp run -F web... -F desktop build` | PASS MISS_KIND EXTRA |
| pkc918/mpc-plus | gha | c1-build | 16.3.3 | `npm exec -- vp run -r build` | PASS MISS_KIND EXTRA |
| pkc918/mpc-plus | gha | c2-docs-types-check | 16.3.3 | `vp run docs#types:check && vp run docs#lint` | PASS MISS_KIND EXTRA |
| pkc918/mpc-plus | gha | c4-docs-build | 16.3.3 | `vp run docs#build` | PASS MISS_KIND EXTRA |
| pkc918/mpc-plus | vm | c1-build | 16.3.3 | `npm exec -- vp run -r build` | PASS MISS_KIND EXTRA |
| pkc918/mpc-plus | vm | c2-docs-types-check | 16.3.3 | `vp run docs#types:check && vp run docs#lint` | PASS MISS_KIND EXTRA |
| pkc918/mpc-plus | vm | c4-docs-build | 16.3.3 | `vp run docs#build` | PASS MISS_KIND EXTRA |
| pradel/stackspulse | gha | c1-build | 16.4.2 | `vp run build` | PASS MISS_KIND EXTRA |
| pradel/stackspulse | vm | c1-build | 16.4.2 | `vp run build` | PASS MISS_KIND EXTRA |
| stefvw93/wych | gha | c1-build | 16.3.3 | `vpr -r build` | PASS MISS_KIND EXTRA |
| usekaneo/kaneo | cs | c1-build | 16.4.3 | `vp run -r build` | PASS MISS_KIND EXTRA |
| usekaneo/kaneo | vm | c1-build | 16.4.3 | `vp run -r build` | PASS MISS MISS_KIND EXTRA |
| x-ryoppippi/nishiki | gha | c3-bench | 16.4.5 | `bench` | PASS MISS_KIND EXTRA |
| yangshun/tilery | gha | c2-build | 16.3.8 | `vp run --filter @tilery/docs build` | PASS MISS_KIND EXTRA |

## Next 16 loaded without @next/swc (broad only; not in A5)

| repo | machine | case | Next | command |
|---|---|---|---|---|
| awaiden/dialex | gha | c1-build | 16.4.6 (store path) | `vp run --filter './packages/*' build && bun install --frozen-lockfile` |
| awaiden/dialex | gha | c2-test | 16.4.6 (store path) | `bun run build:packages && bun run typegen:examples && vp check && vp r` |
| awaiden/dialex | vm | c1-build | 16.4.6 (store path) | `vp run --filter './packages/*' build && bun install --frozen-lockfile` |
| awaiden/dialex | vm | c2-test | 16.4.6 (store path) | `bun run build:packages && bun run typegen:examples && vp check && vp r` |
| cascivo/cascivo | gha | c4-check | 16.2.7 (store path) | `pnpm exec vp run -r --no-cache check` |
| cascivo/cascivo | vm | c4-check | 16.2.7 (store path) | `pnpm exec vp run -r --no-cache check` |
| cloudflare/vinext | cs | c1-build | 16.2.7 (store path) | `vp run build` |
| cloudflare/vinext | cs | c2-check | 16.2.7 (store path) | `vp run check` |
| cloudflare/vinext | cs | c3-knip | 16.2.7 (lockfile) | `vp run knip` |
| cloudflare/vinext | cs | c4-cloudflare-workers-response-s | 16.2.7 (store path) | `vp run @cloudflare/workers-response-store#test` |
| cloudflare/vinext | cs | c5-vinext-cloudflare-test | 16.2.7 (store path) | `vp run @vinext/cloudflare#test` |
| cloudflare/vinext | cs | c6-vinext-build | 16.2.7 (store path) | `vp run vinext#build` |
| cloudflare/vinext | vm | c1-build | 16.2.7 (store path) | `vp run build` |
| cloudflare/vinext | vm | c2-check | 16.2.7 (store path) | `vp run check` |
| cloudflare/vinext | vm | c3-knip | 16.2.7 (lockfile) | `vp run knip` |
| cloudflare/vinext | vm | c4-cloudflare-workers-response-s | 16.2.7 (store path) | `vp run @cloudflare/workers-response-store#test` |
| cloudflare/vinext | vm | c5-vinext-cloudflare-test | 16.2.7 (store path) | `vp run @vinext/cloudflare#test` |
| cloudflare/vinext | vm | c6-vinext-build | 16.2.7 (store path) | `vp run vinext#build` |
| discordkit/discordkit | gha | c6-lint | 16.4.6 (lockfile) | `vp run lint --fix` |
| discordkit/discordkit | vm | c6-lint | 16.4.6 (lockfile) | `vp run lint --fix` |
| gajus/zod-compiler | cs | c1-ci | 16.2.6 (store path) | `vp run ci` |
| gajus/zod-compiler | vm | c1-ci | 16.2.6 (store path) | `vp run ci` |
| jamiedavenport/stet | gha | c2-knip | 16.2.12 (lockfile) | `vp run knip` |
| jamiedavenport/stet | vm | c2-knip | 16.2.12 (lockfile) | `vp run knip` |
| langgenius/dify | cs | c4-lint-tss | 16.4.6 (store path) | `vp run lint:tss` |
| langgenius/dify | cs | c5-knip | 16.4.6 (lockfile) | `vp run knip` |
| langgenius/dify | vm | c4-lint-tss | 16.4.6 (store path) | `vp run lint:tss` |
| langgenius/dify | vm | c5-knip | 16.4.6 (lockfile) | `vp run knip` |
| lyufan610610-cpu/dify-showcase | gha | c1-lint-tss | 16.3.2 (store path) | `vp run lint:tss` |
| lyufan610610-cpu/dify-showcase | gha | c2-knip | 16.3.2 (lockfile) | `vp run knip` |
| lyufan610610-cpu/dify-showcase | gha | c3-knip-production | 16.3.2 (lockfile) | `vp run knip:production` |
| lyufan610610-cpu/dify-showcase | gha | c4-knip-production-unused-check | 16.3.2 (lockfile) | `vp run knip:production-unused-check` |
| marimo-team/mdx-marimo | gha | c5-typecheck | 16.2.11 (lockfile) | `vp run --filter=!@marimo-team/mdx-marimo-workspace --fail-if-no-match ` |
| marimo-team/mdx-marimo | vm | c5-typecheck | 16.2.11 (lockfile) | `vp run --filter=!@marimo-team/mdx-marimo-workspace --fail-if-no-match ` |
| pkc918/mpc-plus | gha | c3-docs-lint | 16.3.3 (lockfile) | `vp run docs#types:check && vp run docs#lint` |
| pkc918/mpc-plus | vm | c3-docs-lint | 16.3.3 (lockfile) | `vp run docs#types:check && vp run docs#lint` |
| sigle/sigle | cs | c3-test | 16.4.6 (store path) | `turbo test` |
| sigle/sigle | vm | c3-test | 16.4.6 (store path) | `turbo test` |
| usekaneo/kaneo | cs | c4-typecheck | 16.4.3 (store path) | `vp run -r typecheck` |
| usekaneo/kaneo | vm | c4-typecheck | 16.4.3 (store path) | `vp run -r typecheck` |
| x-ryoppippi/nishiki | gha | c1-check | 16.4.5 (store path) | `check` |
| zintljs/zintl | gha | c1-verify | 16.3.2 (store path) | `vp run verify` |

## Next 15 with @next/swc loaded (no plugin; for completeness)

| repo | machine | case | Next | command |
|---|---|---|---|---|
| campdotdev/bones | gha | c5-build | 15.5.15 | `vp run --filter bones-demo build` |
| kirill-konshin/next-electron-rsc | gha | c1-build | 15.3.3 | `vp run -r build` |

## Flagged repos and their round-1 cases

### SegaraRai/stillwind (transitive only)
- swc_plugin_pkgs_transitive: pnpm-lock.yaml: @swc/plugin-prefresh@13.0.0
- Next.js (lockfile): 16.4.5, 16.4.6
- case vm:c1-test-browser `vp run --concurrency-limit 1 test:browser`: wasm plugins loaded: none; round 1 ENV_FAIL
- case vm:c2-test-wasm `vp run --concurrency-limit 1 test:wasm`: wasm plugins loaded: none; round 1 ENV_FAIL
- case vm:c3-stillwind-native-test `vp run @stillwind/native#test`: wasm plugins loaded: none; round 1 PASS MISS_KIND EXTRA
- case vm:c4-stillwind-native-build-bindin `vp run @stillwind/native#build:binding`: wasm plugins loaded: none; round 1 PASS MISS_KIND EXTRA
- case vm:c5-stillwind-vscode-extension-pa `vp run --concurrency-limit 1 @stillwind/vscode-extension#package:web`: wasm plugins loaded: none; round 1 ENV_FAIL
- case vm:c6-stillwind-internal-tools-site `vp run --ignore-depends-on @stillwind-internal/tools-sites#check:produ`: wasm plugins loaded: none; round 1 ENV_FAIL
- case gha:c1-test-browser `vp run --concurrency-limit 1 test:browser`: wasm plugins loaded: none; round 1 ENV_FAIL
- case gha:c2-test-wasm `vp run --concurrency-limit 1 test:wasm`: wasm plugins loaded: none; round 1 ENV_FAIL
- case gha:c3-stillwind-native-test `vp run @stillwind/native#test`: wasm plugins loaded: none; round 1 PASS MISS MISS_KIND EXTRA
- case gha:c4-stillwind-native-build-bindin `vp run @stillwind/native#build:binding`: wasm plugins loaded: none; round 1 PASS MISS MISS_KIND EXTRA
- case gha:c5-stillwind-vscode-extension-pa `vp run --concurrency-limit 1 @stillwind/vscode-extension#package:web`: wasm plugins loaded: none; round 1 ENV_FAIL
- case gha:c6-stillwind-internal-tools-site `vp run --ignore-depends-on @stillwind-internal/tools-sites#check:produ`: wasm plugins loaded: none; round 1 ENV_FAIL

### boardsesh/boardsesh (B6-flagged)
- swcPlugins: packages/web/next.config.mjs:488
- swc_plugin_deps_direct: packages/web/package.json: @swc-contrib/plugin-graphql-codegen-client-preset@0.34.0
- Next.js (lockfile): 16.4.6
- case vm:c1-typecheck ``: wasm plugins loaded: @swc-contrib/plugin-graphql-codegen-client-preset; round 1 PASS MISS_KIND EXTRA
- case vm:c2-check-public-api-openapi ``: wasm plugins loaded: none; round 1 PASS MISS_KIND EXTRA
- case vm:c3-check-docs ``: wasm plugins loaded: none; round 1 PASS MISS_KIND EXTRA
- case vm:c4-check-i18n ``: wasm plugins loaded: none; round 1 PASS MISS_KIND EXTRA
- case vm:c5-check-velvet-tokens ``: wasm plugins loaded: none; round 1 PASS MISS_KIND EXTRA
- case vm:c6-check-board-render-version ``: wasm plugins loaded: none; round 1 PASS MISS_KIND EXTRA
- case cs:c1-typecheck ``: wasm plugins loaded: @swc-contrib/plugin-graphql-codegen-client-preset; round 1 FLAKY CRASH_SIG MAIN_FAIL
- case cs:c2-check-public-api-openapi ``: wasm plugins loaded: none; round 1 PASS MISS_KIND EXTRA
- case cs:c3-check-docs ``: wasm plugins loaded: none; round 1 PASS MISS_KIND EXTRA
- case cs:c4-check-i18n ``: wasm plugins loaded: none; round 1 PASS MISS_KIND EXTRA
- case cs:c5-check-velvet-tokens ``: wasm plugins loaded: none; round 1 PASS MISS_KIND EXTRA
- case cs:c6-check-board-render-version ``: wasm plugins loaded: none; round 1 PASS MISS_KIND EXTRA

### zintljs/zintl (transitive only)
- swc_plugin_pkgs_transitive: pnpm-lock.yaml: @swc/plugin-prefresh@12.19.0
- Next.js (lockfile): 16.2.9, 16.3.2
- case gha:c1-verify `vp run verify`: wasm plugins loaded: none; round 1 PASS MISS MISS_KIND EXTRA
- case gha:c2-browsers `vp run browsers`: wasm plugins loaded: none; round 1 BREAK
- case gha:c3-build-examples `vp run build:examples`: wasm plugins loaded: none; round 1 PASS MISS_KIND EXTRA
- case gha:c4-build `vp run build`: wasm plugins loaded: none; round 1 PASS MISS_KIND EXTRA
- case gha:c5-smoke `vp run smoke`: wasm plugins loaded: none; round 1 PASS MISS_KIND EXTRA
- case gha:c6-test-contracts `vpr test:contracts`: wasm plugins loaded: none; round 1 ENV_FAIL

## Repos depending on next (lockfile versions; package.json range when there is no lockfile)

| repo | Next (lockfile) | direct ranges | round-1 cases that ran Next |
|---|---|---|---|
| 10xdev4u-alt/openbuff | 16.3.5 | - | - |
| Absterrg0/Kurambit | 16.2.10 | 16.2.10; catalog: | - |
| AnthonyFangqing/agentic-ctf-solver-public | 15.1.6 | 15.1.6 | - |
| Koutaro-Hanabusa/myslides | 16.3.7 | 16.3.7 | - |
| Moltenship/time | 16.4.6 | catalog: | vm:c4-build*, gha:c4-build* |
| Mr-Dark-debug/Moonfold | 16.4.3 | 16.2.10; catalog: | - |
| PluxelJS/pluxel | 16.3.1 | - | - |
| Rykuno/holy-stack | 16.3.3 | - | - |
| SegaraRai/stillwind | 16.4.5, 16.4.6 | 16.4.5; ^16.4.6 | - |
| TypeCellOS/BlockNote | 16.4.6 | 16.4.6; ^16.4.6 | vm:c5-build-site*, cs:c5-build-site* |
| ZelinZhu-Richard/z9code | 16.4.3 | 16.2.10; catalog: | - |
| aidenybai/cnfast | 16.3.3 | 16.3.3 | gha:c4-cnfast-benchmark-build* |
| aidenybai/tailwind-stylex | 16.3.1 | ^16.3.1 | gha:c2-demo-build* |
| awaiden/dialex | 16.4.6 | >=13.0.0; ^16.4.0 | vm:c1-build, vm:c2-test, gha:c1-build, gha:c2-test |
| aybinv7/capubridge | 16.2.2 | - | - |
| boardsesh/boardsesh | 16.4.6 | ^16.4.6 | vm:c1-typecheck*, cs:c1-typecheck* |
| borrowdev/borrow | 16.2.1 | catalog: | - |
| braintrustdata/braintrust-sdk-javascript | 14.2.34, 14.2.35, 16.2.11, 16.3.8 | 14.2.34; 14.2.35; 16.2.11; 16.3.8; ^15.1.4 | - |
| brandhaug/b2b-saas-starter | 16.4.6 | - | - |
| campdotdev/bones | 15.5.15, 16.2.4 | ^15.3.1; ^16.2.3 | gha:c4-check, gha:c5-build*, gha:c6-test |
| cascivo/cascivo | 16.2.7 | catalog: | vm:c1-build*, vm:c4-check, gha:c1-build*, gha:c4-check |
| cloudflare/vinext | 16.2.7 | 16.1.6; 16.2.7; catalog: | vm:c1-build, vm:c2-check, vm:c3-knip, vm:c4-cloudflare-workers-response-s, vm:c5-vinext-cloudflare-test, vm:c6-vinext-build, cs:c1-build, cs:c2-check, cs:c3-knip, cs:c4-cloudflare-workers-response-s, cs:c5-vinext-cloudflare-test, cs:c6-vinext-build |
| danestves/outlayr | 16.4.6 | 16.4.6 | - |
| deathemperor/infinitus | 16.4.3 | 16.2.10; catalog: | - |
| dimaggi-ai/d4research | 16.4.3 | 16.2.10; catalog: | - |
| discordkit/discordkit | 16.4.6 | catalog: | vm:c6-lint, gha:c3-e2e*, gha:c6-lint |
| dmmulroy/overseer | 16.2.10 | catalog:frontend | - |
| gajus/zod-compiler | 16.2.6 | ^16.2.6 | vm:c1-ci, cs:c1-ci |
| garden-co/jazz | 16.2.11, 16.4.6 | 16.4.6; catalog:default | gha:c5-build-vercel-docs* |
| goat-si/goat | 16.2.10 | 16.2.10; catalog: | - |
| jamiedavenport/stet | 16.2.12 | catalog: | vm:c2-knip, vm:c3-tc*, vm:c4-build*, gha:c2-knip, gha:c3-tc*, gha:c4-build* |
| jamiedavenport/tanstack | 16.2.6 | - | - |
| kirill-konshin/next-electron-rsc | 15.3.3 | >=14; ^15.3.3 | gha:c1-build*, gha:c2-test |
| langgenius/dify | 16.4.6 | catalog: | vm:c4-lint-tss, vm:c5-knip, vm:c6-e2e-web-build*, cs:c4-lint-tss, cs:c5-knip |
| lyufan610610-cpu/dify-showcase | 16.3.2 | catalog: | gha:c1-lint-tss, gha:c2-knip, gha:c3-knip-production, gha:c4-knip-production-unused-check |
| marimo-team/mdx-marimo | 16.2.11 | 16.2.11 | vm:c2-build*, vm:c5-typecheck, gha:c2-build*, gha:c5-typecheck |
| mubeda/BibCode | 16.2.10 | 16.2.10; catalog: | - |
| onmax/comark-ui | 16.4.0 | - | - |
| openstatusHQ/health | 15.5.27 | ^14.0.0 || ^15.0.0; ^15.0.0 | gha:c2-test-dist, gha:c3-check-treeshake, gha:c4-build, gha:c5-test-all, gha:c6-build |
| orval-labs/orval | 15.5.28 | 15.5.29; ^15.5.21 | - |
| owocc/OpenScene | 16.3.1 | 16.3.1 | - |
| phthalo-dev/typestyles | 14.2.0, 14.2.35 | 14.2.0; >=13.0.0; ^14.0.0 | vm:c1-ci, gha:c1-ci |
| pingdotgg/t3code | 16.4.3 | 16.2.10; catalog: | - |
| pkc918/mpc-plus | 16.3.3 | 16.3.3 | vm:c1-build*, vm:c2-docs-types-check*, vm:c3-docs-lint, vm:c4-docs-build*, gha:c1-build*, gha:c2-docs-types-check*, gha:c3-docs-lint, gha:c4-docs-build* |
| pondorasti/pondorasti | 12.3.1, 16.2.6, 16.4.2 | 16.2.6; ^12.3.1 | - |
| pradel/stackspulse | 16.4.2 | 16.4.2 | vm:c1-build*, gha:c1-build* |
| scatool/exscalibur | 15.1.7, 15.5.6 | ^15.1.7 | - |
| sigle/sigle | 16.4.6 | 16.4.6 | vm:c3-test, cs:c3-test |
| skygenesisenterprise/astron-collection | 15.5.28, 16.3.3, 16.3.4 | 16.3.3; 16.3.4; ^15.3.1 | - |
| stefvw93/wych | 16.3.3 | 16.3.3 | gha:c1-build* |
| ubugeeei-prod/vize | 16.4.5 | 16.4.5; ^16.4.3 | - |
| usekaneo/kaneo | 16.4.1, 16.4.3 | 16.4.3 | vm:c1-build*, vm:c4-typecheck, cs:c1-build*, cs:c4-typecheck |
| x-ryoppippi/nishiki | 16.4.5 | 16.4.5 | gha:c1-check, gha:c3-bench* |
| xmlking/chakra | 16.4.6 | - | - |
| yangshun/tilery | 16.3.8 | ^16.3.8 | gha:c2-build* |
| yssf-c/glui | 15.5.14 | ^15.3.1 | - |
| zintljs/zintl | 16.2.9, 16.3.2 | catalog: | gha:c1-verify |

`*` = `@next/swc` loaded.

Files: `b6-scan.json` (all data), `raw/shard-*/<owner>__<repo>.json` (scanner output), scripts in `round2/scans-work/`.
