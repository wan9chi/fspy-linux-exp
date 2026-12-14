# Process-lookup scan (D1 check)

Static scan of the 335 round-1 repos at their pinned commits (Actions run https://github.com/wan9chi/fspy-linux-exp/actions/runs/48999326584; nothing executed). 332 scanned; failed clones: Self-Engine/self-engine, noxaur/finite, ottertrail/ottertrail (404 now; their round-1 traces were still checked). Excluded: node_modules, .git, dist, .next, .nuxt, .svelte-kit, .turbo, .yarn, *.min.*, files > 2 MB, and files with lines > 3000 chars. Hits in `.repos/`/`vendor/` copies are kept and marked. Lockfiles were used only to detect packages.

Patterns: `/proc` with `exe` or `readlink` within ±3 lines; `pgrep`, `pidof`, `killall`, `pkill`, `ps -C`; imports of `ps-list`, `find-process`, `process-exists`, `fkill`; `process.title =`.

## Result

- 79 repos have hits, 831 hits in total. By class (hits / repos): inside_tree 257/43, outside_tree 119/34, unclear 0/0, self 55/18, remote 43/18, not_a_lookup 224/27, doc_mention 133/38.
- **No hit depends on D1's residual in a round-1 case.** Every exe-based lookup that a round-1 case could execute targets processes the code itself started, so the observer is traced (#1113): palot c2-test, and AReaL-Harness GUI test cleanup. Every round-1 case runs entirely under `vp run`, so its own lookups are traced observers, and D1 (an untraced observer) cannot arise inside a case. The exe-based outside_tree files that cases read are only bundled or imported (ScoreSaber/encore steam-client.ts by builds; d4research and houston pinnedRuntime.ts by builds/tests), or run against the test's own child with a mocked readlink (palot linux-install-lifecycle.ts in c2-test).
- Only exe-based lookups are affected by D1. `pgrep -f`/`pkill -f` match cmdline, which the launcher keeps. `pgrep -x`, `pidof NAME` and `killall NAME` match comm, which #1111 fixed for every observer. `pgrep -P`/`-g`, cwd, fd and maps are unaffected. Most outside_tree hits are by cmdline or comm, or are macOS-only, CI-only, or remote.
- Packages: `find-process` is a direct dependency of tyler-mitchell/type-atlas (`scripts/commands/stop-dev-servers.ts`, a manual `dev-stop` command; round-1 c1-lint only loads it). Transitive: nulab/bee: find-process@2.1.1; uwu/flora: fkill@9.0.0; uwu/flora: process-exists@5.0.0; uwu/flora: ps-list@8.1.1; xaviergonz/mobx-keystone: ps-list@8.1.1. No repo imports ps-list, process-exists or fkill in source.
- `process.title =`: boburning/portcove (markers its own lock holders look up; cmdline works under the launcher) and nkzw-tech/fate (terminal title). Inside the tree, unaffected.

### Hits shaped like D1 (exe lookup of processes started elsewhere); none run by a round-1 case

- **freecorps/freecorpsNFE `scripts/lib/worktree/exec.mjs:203`**: `if (readlinkSync(`/proc/${pid}/exe`)... === target)`. Worktree cleanup kills Convex's detached Node executors (reparented to init) by exe == the worktree's private Node runtime. It would miss them only if `convex dev` ran inside a cached (traced) `vp run` task and the cleanup ran outside `vp run`. Dev servers aren't cached tasks, and no round-1 case reads the file. `orphans.mjs:90` matches exe **or** cwd, so cwd still finds traced processes.
- **t3code family `apps/server/src/{cloud,service,daemon}/pinnedRuntime.ts`** (pingdotgg/t3code, AnnaSuSu/Cadro, ZelinZhu-Richard/z9code, deathemperor/infinitus, dimaggi-ai/d4research, goat-si/goat, Mr-Dark-debug/Moonfold, raylee-ai/lancer, supabitapp/supaterm, theogmiguel/houston): before pruning an old runtime, the server reads `/proc/<pid>/exe` of running pids. A runtime started inside a traced task would look unused. This is app runtime (the t3 server), not a task. Round-1 build/test cases only bundle or import the module.
- **ItsWendell/palot `apps/desktop/scripts/linux-install-lifecycle.ts:13`**: scans /proc for running instances of the installed app by exe. In real use the app runs outside any task. c2-test exercises it with its own child (inside, the B4 case, A7).
- Desktop-app runtime exe checks of foreign processes, not tasks: goat-si/goat cua (`ComputerUseLeaseProxyCli.ts`, `cuaDriverManifest.ts`), mubeda/BibCode `ui_process_observer/linux.rs`, theogmiguel/houston `v1_daemon.rs` (falls back to comm), ScoreSaber/encore `steam-client.ts` (Steam runs outside, so its exe is real), Phoenixmatrix/timelines `tools/agent/browsers.ts` (also cwd/maps), t3-family `LinuxProcessIdentity.ts`.

### Notable inside-tree exe lookup

- **areal-project/AReaL-Harness `clients/gui/scripts/support/host-cleanup.cjs:66`**: test cleanup reads `/proc/<host pid>/exe` of the detached Host its CLI started and **executes that path** (`<exe> host stop ...`), then compares exe again before SIGTERM. Both observer and target are traced, so #1113 fixes it. Under NEW1 it would exec the launcher, then fall back to SIGTERM. Round-1 cases c2/c4/c5/c6 (vm, cs) read the file, all PASS. §5 should keep these cases.

## Round-1 traces: cases that enumerated processes at runtime

From the traces: `ReadDir /proc`, Reads of `/usr/bin/{ps,pgrep}`, and loads of tree-kill/pidtree/find-process. The traces contain no `/proc/<pid>/*` reads at all (only `/proc/self/*`), so they can't show exe lookups. ps (procps) names processes by comm/cmdline. tree-kill and pidtree walk ppid. All of these are traced observers inside the task.

| case | evidence | round-1 classes |
|---|---|---|
| cs:allure-framework/allure-js:c1-build | pkg:pidtree | PASS MISS_KIND EXTRA |
| cs:allure-framework/allure3:c1-vp-build | pkg:pidtree | PASS MISS_KIND EXTRA |
| cs:boardsesh/boardsesh:c1-typecheck | ReadDir /proc, bin:ps | FLAKY CRASH_SIG MAIN_FAIL |
| gha:AndersCan/mantaq:c2-mutation-core | ReadDir /proc, bin:ps, pkg:tree-kill | PASS MISS_KIND EXTRA |
| gha:AndersCan/mantaq:c3-mutation-sugar | ReadDir /proc, bin:ps, pkg:tree-kill | PASS MISS_KIND EXTRA |
| gha:ItsWendell/palot:c2-test | ReadDir /proc | BREAK |
| gha:JPSAUD501/j3-bots:c5-scripted | ReadDir /proc, bin:ps | PASS MISS MISS_KIND EXTRA |
| gha:Threadlines/threadlines:c6-test | ReadDir /proc, bin:pgrep, bin:ps | PASS MISS MISS_KIND EXTRA |
| gha:adihex/agentx:c1-zettel-build | pkg:tree-kill | PASS MISS_KIND EXTRA |
| gha:adihex/agentx:c2-build | pkg:tree-kill | PASS MISS_KIND EXTRA |
| gha:agritheory/stonecrop:c3-test | ReadDir /proc, bin:ps | PASS MISS MISS_KIND EXTRA |
| gha:antdv-next/x:c1-docs-build | pkg:pidtree | PASS MISS_KIND EXTRA |
| gha:braintrustdata/braintrust-sdk-javascript:c1-build | pkg:tree-kill | PASS MISS_KIND EXTRA |
| gha:braintrustdata/braintrust-sdk-javascript:c2-check-typings | pkg:tree-kill | PASS MISS_KIND EXTRA |
| gha:cascivo/cascivo:c5-test | ReadDir /proc, bin:ps | PASS MISS_KIND EXTRA |
| gha:dimaggi-ai/d4research:c3-test-ui-regressions | ReadDir /proc, bin:ps | PASS MISS MISS_KIND EXTRA |
| gha:dimaggi-ai/d4research:c4-test-ui-regression-guards | ReadDir /proc, bin:ps | PASS MISS MISS_KIND EXTRA |
| gha:eersnington/sideffect:c1-build | ReadDir /proc, bin:ps | PASS MISS_KIND EXTRA |
| gha:fguitton/vscode-gedcom:c3-build | pkg:tree-kill | PASS MISS_KIND EXTRA |
| gha:heyq02/heyq02:c4-heyq02-site-cbuild | ReadDir /proc, bin:ps | PASS MISS_KIND EXTRA |
| gha:heyq02/heyq02:c6-build | ReadDir /proc, bin:ps | PASS MISS_KIND EXTRA |
| gha:marimo-team/marimohub:c2-test | ReadDir /proc, bin:ps | PASS MISS MISS_KIND EXTRA |
| gha:onmax/comark-ui:c1-packages-build | pkg:tree-kill | PASS MISS_KIND EXTRA |
| gha:remoodle/heresy:c1-check | pkg:pidtree | PASS MISS_KIND EXTRA |
| gha:remoodle/heresy:c3-test | pkg:pidtree | PASS MISS_KIND EXTRA |
| gha:remoodle/heresy:c4-build | pkg:pidtree | PASS MISS_KIND EXTRA |
| gha:remoodle/heresy:c6-type-check | pkg:pidtree | PASS MISS_KIND EXTRA |
| gha:samebase/samebase:c3-check-workspace-ci | pkg:tree-kill | PASS MISS MISS_KIND EXTRA |
| gha:samebase/samebase:c4-check | pkg:tree-kill | PASS MISS MISS_KIND EXTRA |
| gha:samebase/samebase:c6-ci-workspace | pkg:tree-kill | PASS MISS MISS_KIND EXTRA |
| gha:tyler-mitchell/type-atlas:c1-lint | pkg:find-process | PASS EXTRA |
| gha:vadimvalov/zhongwen:c2-build | pkg:tree-kill | PASS MISS_KIND EXTRA |
| gha:vaebe/ccui:c1-predev | pkg:tree-kill | PASS MISS_KIND EXTRA |
| gha:vuejs-ai/vue-tui:c1-check | ReadDir /proc, bin:ps, pkg:tree-kill | PASS MAIN_FAIL |
| gha:vuejs-ai/vue-tui:c3-tests-vite-test | ReadDir /proc, bin:ps, pkg:tree-kill | PASS MISS_KIND EXTRA |
| gha:x-ryoppippi/nishiki:c2-test | ReadDir /proc, bin:ps | PASS MISS_KIND EXTRA |
| vm:AndersCan/mantaq:c2-mutation-core | ReadDir /proc, bin:ps, pkg:tree-kill | PASS MISS_KIND EXTRA |
| vm:AndersCan/mantaq:c3-mutation-sugar | ReadDir /proc, bin:ps, pkg:tree-kill | PASS MISS_KIND EXTRA |
| vm:adihex/agentx:c1-zettel-build | pkg:tree-kill | PASS MISS_KIND EXTRA |
| vm:adihex/agentx:c2-build | pkg:tree-kill | PASS MISS_KIND EXTRA |
| vm:agritheory/stonecrop:c3-test | ReadDir /proc, bin:ps | PASS MISS_KIND EXTRA |
| vm:allure-framework/allure-js:c1-build | pkg:pidtree | PASS MISS_KIND EXTRA |
| vm:allure-framework/allure3:c1-vp-build | pkg:pidtree | PASS MISS_KIND EXTRA |
| vm:braintrustdata/braintrust-sdk-javascript:c1-build | pkg:tree-kill | PASS MISS MISS_KIND EXTRA |
| vm:braintrustdata/braintrust-sdk-javascript:c2-check-typings | pkg:tree-kill | PASS MISS_KIND EXTRA |
| vm:cascivo/cascivo:c5-test | ReadDir /proc, bin:ps | PASS MISS_KIND EXTRA |
| vm:dimaggi-ai/d4research:c3-test-ui-regressions | ReadDir /proc, bin:ps | FLAKY |
| vm:dimaggi-ai/d4research:c4-test-ui-regression-guards | ReadDir /proc, bin:ps | PASS MISS MISS_KIND EXTRA |
| vm:eersnington/sideffect:c1-build | ReadDir /proc, bin:ps | PASS MISS_KIND EXTRA |
| vm:fguitton/vscode-gedcom:c3-build | pkg:tree-kill | PASS MISS_KIND EXTRA |
| vm:halo-dev/halo:c1-api-client-gen | pkg:tree-kill | PASS MISS_KIND EXTRA |
| vm:marimo-team/marimohub:c2-test | ReadDir /proc, bin:ps | PASS MISS MISS_KIND EXTRA |
| vm:onmax/comark-ui:c1-packages-build | pkg:tree-kill | PASS MISS MISS_KIND EXTRA |
| vm:samebase/samebase:c3-check-workspace-ci | pkg:tree-kill | PASS MISS MISS_KIND EXTRA |
| vm:samebase/samebase:c4-check | pkg:tree-kill | PASS MISS MISS_KIND EXTRA |
| vm:samebase/samebase:c6-ci-workspace | pkg:tree-kill | PASS MISS MISS_KIND EXTRA |
| vm:tyler-mitchell/type-atlas:c1-lint | pkg:find-process | PASS EXTRA |

## Hits per repo

Grouped by file. Class, mechanism, note; then `file:line` and a snippet for each hit (doc_mention and not_a_lookup hits are summarised). "cases" = round-1 cases whose traces read the file (reading is not always executing: builds bundle and typecheckers parse).

### 0xethen/bogey (0777129977b3)
- **inside_tree** [ppid] `deploy/sparkcloud/run/bogeyctl` (source): pgrep -P walk of a pid's descendants (deploy script, not a round-1 case)
  - `deploy/sparkcloud/run/bogeyctl:7` pgrep: `tree() { local p=$1 c; for c in $(pgrep -P "$p"); do tree "$c"; done; echo "$p"; }`
- round-1 cases: gha:c1-test `vp run -r test`; gha:c2-build `vp run -r build`; gha:c3-web-build `vp run web#build`; gha:c4-e2e `vp run e2e`

### 10xdev4u-alt/openbuff (8411e346ab97)
- **inside_tree** [cmdline] `.repos/effect-smol/packages/platform-node-shared/test/NodeChildProcessSpawner.test.ts` (test): vendored effect test kills own children
  - `.repos/effect-smol/packages/platform-node-shared/test/NodeChildProcessSpawner.test.ts:904` pkill: `const handle = yield* ChildProcess.make("bash", ["-c", ´pkill -f '${escaped}' || true´])`
- **inside_tree** [cmdline] `.github/workflows/publish-gate.yml` (ci): CI: pkill -f "openbuff serve" started by an earlier step of the same job; CI-only
  - `.github/workflows/publish-gate.yml:118` pkill: `pkill -f "openbuff serve" 2>/dev/null || true`
- also: 7 doc_mention, 3 not_a_lookup (in .repos/freebuff/cli/src/utils/terminal-watchdog.ts, AGENTS.md, EVOLUTION_LOG.md, apps/server/src/terminal/Manager.test.ts, apps/server/src/terminal/Manager.ts, docs/KNOWLEDGE_GRAPH.md)
- round-1 cases: gha:c1-icons-check `node scripts/export-brand-icons.ts --check`; gha:c2-build `pnpm --filter './apps/*' --filter './packages/*' --filter './oxlint-pl`; gha:c3-build-resource-monitor `cargo build --locked --release --manifest-path native/resource-monitor`; gha:c4-typecheck `pnpm -r typecheck`; gha:c5-test `pnpm -r test`; gha:c6-test-resource-monitor `cargo test --locked --manifest-path native/resource-monitor/Cargo.toml`

### 2234839/silkpulse (442284843f51)
- **remote** [-] `scripts/deploy.sh` (script): pkill over ssh on deploy host
  - `scripts/deploy.sh:74` pkill: `ssh "$DEPLOY_SSH_HOST" "mkdir -p $DEPLOY_REMOTE_CODE_DIR/dist/public && rm -rf $DEPLOY_REMOTE_CODE_DIR/dist/public/asset`
- round-1 cases: vm:c1-build `vp run --filter '!silkpulse' build && pnpm run copy:assets`; cs:c1-build `vp run --filter '!silkpulse' build && pnpm run copy:assets`

### 851-labs/tokenmaxxing (e4355b91f0c0)
- **outside_tree** [comm] `apps/cli/e2e/shared/harness.ts` (test): macOS: sudo killall -HUP mDNSResponder (system daemon)
  - `apps/cli/e2e/shared/harness.ts:579` killall: `run("restart mDNSResponder", "sudo", ["killall", "-HUP", "mDNSResponder"], { quiet: true });`
- **inside_tree** [cmdline] `apps/cli/e2e/posix/service-e2e.ts` (test): pgrep -f "sleep 86399" leftovers of the hung child its service test started
  - `apps/cli/e2e/posix/service-e2e.ts:952` pgrep: `const leftovers = run("pgrep hung child", "pgrep", ["-f", "sleep 86399"], { quiet: true });`
  - `apps/cli/e2e/posix/service-e2e.ts:957` pgrep: `´pgrep exit ${leftovers.code}: ${oneLine(leftovers.stdout, 200)}; lock exists=${existsSync(configFile(profile, "service.`
- round-1 cases: vm:c1-build `vp run --cache -r build`; cs:c1-build `vp run --cache -r build`; gha:c1-build `vp run --cache -r build`

### Absterrg0/Kurambit (0d3a170c3d3b)
- **inside_tree** [cmdline] `.repos/effect-smol/packages/effect/test/process/ChildProcessSpawnerTest.ts` (test): vendored effect test
  - `.repos/effect-smol/packages/effect/test/process/ChildProcessSpawnerTest.ts:907` pkill: `const handle = yield* ChildProcess.make("bash", ["-c", ´pkill -f '${escaped}' || true´])`
- **inside_tree** [exe+cmdline] `apps/server/src/game/processHost.ts` (source): game server process host: stat/cmdline/exe facts of pids it hosts; app runtime — cases: gha:c3-typecheck (typecheck), gha:c2-knip-check (lint)
  - `apps/server/src/game/processHost.ts:82` /proc+exe: `NodeFSP.readFile(´/proc/${pid}/stat´, "utf8").catch(() => null),`
  - `apps/server/src/game/processHost.ts:83` /proc+exe: `NodeFSP.readFile(´/proc/${pid}/cmdline´, "utf8").catch(() => null),`
  - `apps/server/src/game/processHost.ts:84` /proc+exe: `NodeFSP.readlink(´/proc/${pid}/exe´).catch(() => null),`
- **inside_tree** [ppid] `apps/desktop/scripts/dev-electron.mjs` (script): dev script kills own children — cases: gha:c2-knip-check (lint)
  - `apps/desktop/scripts/dev-electron.mjs:89` pkill: `NodeChildProcess.spawnSync("pkill", [´-${signal}´, "-P", String(pid)], { stdio: "ignore" });`
  - `apps/desktop/scripts/dev-electron.mjs:217` pkill: `NodeChildProcess.spawnSync("pkill", [´-${signal}´, "-P", String(process.pid)], {`
- **inside_tree** [exe] `packages/provider-acp/src/server/AcpSessionRuntime.ts` (source): exe of ACP processes in its own tree — cases: gha:c3-typecheck (typecheck), gha:c2-knip-check (lint)
  - `packages/provider-acp/src/server/AcpSessionRuntime.ts:582` /proc+exe: `executable = NodeFS.readlinkSync(´/proc/${pid}/exe´);`
- **inside_tree** [cwd] `scripts/bench/bare/run.sh` (script): kills processes whose cwd is its own work dir
  - `scripts/bench/bare/run.sh:30` /proc+exe: `[ "$(readlink "/proc/$pid/cwd")" = "$R/work" ] && kill "$pid"`
- also: 2 doc_mention, 10 not_a_lookup (in AGENTS.md, apps/server/src/provider/acp/AcpSessionRuntime.processTree.test.ts, apps/server/src/terminal/Manager.ts, knip.jsonc, scripts/bench/bare/prompt.txt)
- round-1 cases: gha:c1-ensure-electron `vp run --filter @kurambit/desktop ensure:electron`; gha:c2-knip-check `vp run knip:check`; gha:c3-typecheck `vpr typecheck`; gha:c4-build-desktop `vp run build:desktop`; gha:c5-test `vp run --filter @kurambit/web test`; gha:c6-build `vp run --filter './apps/*' build`

### adihex/agentx (bcac21d384c4)
- round-1 trace evidence: vm:c1-zettel-build: pkg:tree-kill; vm:c2-build: pkg:tree-kill; gha:c1-zettel-build: pkg:tree-kill; gha:c2-build: pkg:tree-kill
- round-1 cases: vm:c1-zettel-build `pnpm exec vp run zettel#build`; vm:c2-build `vp run -r build`; gha:c1-zettel-build `pnpm exec vp run zettel#build`; gha:c2-build `vp run -r build`

### agritheory/stonecrop (2b4de1f55684)
- round-1 trace evidence: vm:c3-test: ReadDir /proc, bin:ps; gha:c3-test: ReadDir /proc, bin:ps
- round-1 cases: vm:c1-build `pnpm exec vp run --filter '{nuxt_grafserv}...' --fail-if-no-match buil`; vm:c2-build `pnpm exec vp run --filter '{nuxt}^...' --fail-if-no-match build`; vm:c3-test `pnpm exec vp run --filter stonecrop-scripts --fail-if-no-match test`; vm:c4-docs `vp run --log labeled -r docs`; vm:c5-lint `vp run --log labeled -r lint`; vm:c6-test-types `vp run --log labeled --parallel --concurrency-limit 4 -r test:types`; gha:c1-build `pnpm exec vp run --filter '{nuxt_grafserv}...' --fail-if-no-match buil`; gha:c2-build `pnpm exec vp run --filter '{nuxt}^...' --fail-if-no-match build`; gha:c3-test `pnpm exec vp run --filter stonecrop-scripts --fail-if-no-match test`; gha:c4-docs `vp run --log labeled -r docs`; gha:c5-lint `vp run --log labeled -r lint`; gha:c6-test-types `vp run --log labeled --parallel --concurrency-limit 4 -r test:types`

### allure-framework/allure-js (f54075459300)
- round-1 trace evidence: vm:c1-build: pkg:pidtree; cs:c1-build: pkg:pidtree
- round-1 cases: vm:c1-build `yarn run clean && yarn workspaces foreach -Avvp --topological-dev --ex`; vm:c2-lint `vp lint`; vm:c3-lint-fix `yarn vp lint --fix`; vm:c4-lint-type `vp lint --type-aware packages`; vm:c5-format `yarn format:write`; vm:c6-test `yarn workspaces foreach -Avvt run test`; cs:c1-build `yarn run clean && yarn workspaces foreach -Avvp --topological-dev --ex`; cs:c2-lint `vp lint`; cs:c3-lint-fix `yarn vp lint --fix`; cs:c4-lint-type `vp lint --type-aware packages`; cs:c5-format `yarn format:write`; cs:c6-test `yarn workspaces foreach -Avvt run test`

### allure-framework/allure3 (9b1c39b818f6)
- round-1 trace evidence: vm:c1-vp-build: pkg:pidtree; cs:c1-vp-build: pkg:pidtree
- round-1 cases: vm:c1-vp-build `rimraf -g 'packages/*/dist' && vp run -v --log labeled -F '{packages/*`; cs:c1-vp-build `rimraf -g 'packages/*/dist' && vp run -v --log labeled -F '{packages/*`

### AndersCan/justus (c5c22b35ba6a)
- **inside_tree** [ppid+cmdline] `apps/desktop/scripts/smoke.mjs` (script): smoke script: pgrep -P <host it started> -f — cases: gha:c1-test (test)
  - `apps/desktop/scripts/smoke.mjs:75` pgrep: `return []; // pgrep / lsof exit 1 on no match`
  - `apps/desktop/scripts/smoke.mjs:88` pgrep: `const backendsOf = (hostPid) => lines("pgrep", ["-P", String(hostPid), "-f", bare]).map(Number);`
- **remote** [-] `e2e/device/apk-network.mjs` (test): pidof inside an Android shell script — cases: gha:c1-test (test)
  - `e2e/device/apk-network.mjs:29` pidof: `´while [ -z "$stopped" ]; do until pid=$(pidof -s ${app}) || [ -n "$stopped" ]; do sleep 0.05; done´,`
- **outside_tree** [comm+cmdline] `scripts/maestro-ios.mjs` (script): macOS iOS tooling: pkill -x daemon, pkill/pgrep -f xcodebuild; macOS-only — cases: gha:c1-test (test)
  - `scripts/maestro-ios.mjs:109` pkill: `spawnSync("pkill", ["-x", daemon]);`
  - `scripts/maestro-ios.mjs:173` pkill: `run("pkill", ["-f", ´xcodebuild.*${udid}´]);`
  - `scripts/maestro-ios.mjs:175` pkill: `// pkill does not wait: poll until the old xcodebuild is gone before the next driver starts.`
  - `scripts/maestro-ios.mjs:177` pgrep: `if (capture("pgrep", ["-f", ´xcodebuild.*${udid}´]).status !== 0) {`
- also: 3 not_a_lookup (in e2e/hub/apk-recorder.test.mjs)
- round-1 cases: gha:c1-test `pnpm exec vp run -r test`; gha:c2-test `pnpm exec vp check && pnpm exec vp run -r test`; gha:c3-build `vp check && vp run -r test && vp run -r build`

### AndersCan/mantaq (c6feb3b4559a)
- round-1 trace evidence: vm:c2-mutation-core: ReadDir /proc, bin:ps, pkg:tree-kill; vm:c3-mutation-sugar: ReadDir /proc, bin:ps, pkg:tree-kill; gha:c2-mutation-core: ReadDir /proc, bin:ps, pkg:tree-kill; gha:c3-mutation-sugar: ReadDir /proc, bin:ps, pkg:tree-kill
- round-1 cases: vm:c1-ready `vp run ready`; vm:c2-mutation-core `vp run mutation:core`; vm:c3-mutation-sugar `vp run mutation:sugar`; vm:c4-docs-build `vp run docs#build`; vm:c5-bump-check `vp check && vp run guard && vp run bump:check && vp run knip && vp run`; vm:c6-test `vp check && vp run guard && vp run bump:check && vp run knip && vp run`; gha:c1-ready `vp run ready`; gha:c2-mutation-core `vp run mutation:core`; gha:c3-mutation-sugar `vp run mutation:sugar`; gha:c4-docs-build `vp run docs#build`; gha:c5-bump-check `vp check && vp run guard && vp run bump:check && vp run knip && vp run`; gha:c6-test `vp check && vp run guard && vp run bump:check && vp run knip && vp run`

### AnnaSuSu/Cadro (78bce193c828)
- **self** [-] `apps/server/src/persistence/Sqlite.test.ts` (test): /proc/self/fd — cases: gha:c3-typecheck (typecheck), vm:c3-typecheck (typecheck)
  - `apps/server/src/persistence/Sqlite.test.ts:42` /proc+exe: `NodeFS.readdirSync("/proc/self/fd").flatMap((fd) => {`
  - `apps/server/src/persistence/Sqlite.test.ts:44` /proc+exe: `const target = NodeFS.readlinkSync(´/proc/self/fd/${fd}´);`
- **inside_tree** [pgid] `apps/server/src/provider/CodexProvider.ts` (source): pgrep -g own process group — cases: gha:c3-typecheck (typecheck), vm:c3-typecheck (typecheck)
  - `apps/server/src/provider/CodexProvider.ts:690` pgrep: `"pgrep",`
  - `apps/server/src/provider/CodexProvider.ts:691` pgrep: `ChildProcess.make("pgrep", ["-g", ´${pid}´]),`
- **outside_tree** [exe] `apps/server/src/daemon/pinnedRuntime.ts` (source): t3-family server: before pruning an old pinned runtime, lists running pids and reads /proc/<pid>/exe to see if any still runs it; a runtime started inside a traced vp run task would look unused (exe = launcher). App runtime (the t3 server), not a vp run task; not run by round-1 cases — cases: gha:c3-typecheck (typecheck), vm:c3-typecheck (typecheck)
  - `apps/server/src/daemon/pinnedRuntime.ts:827` /proc+exe: `const executable = yield* fs.readLink(´/proc/${pid}/exe´).pipe(Effect.option);`
- **outside_tree** [exe] `apps/desktop/src/backend/LinuxProcessIdentity.ts` (source): t3-family desktop app: process identity (exe) of pids it tracks, e.g. its backend; app runtime, the backend is started by the app itself (inside its own tree, untraced); not run by round-1 cases — cases: gha:c3-typecheck (typecheck), vm:c3-typecheck (typecheck)
  - `apps/desktop/src/backend/LinuxProcessIdentity.ts:42` /proc+exe: `return NodeFS.readlinkSync(´/proc/${pid}/exe´);`
- **inside_tree** [cmdline] `apps/desktop/scripts/electron-launcher.test.mjs` (test): test of own launcher
  - `apps/desktop/scripts/electron-launcher.test.mjs:162` pkill: `if (command === "pkill" && args.includes("-f")) pattern = args.at(-1);`
  - `apps/desktop/scripts/electron-launcher.test.mjs:254` pgrep: `// oxlint-disable-next-line cadro/no-global-process-runtime -- Native pgrep is unavailable on Windows.`
  - `apps/desktop/scripts/electron-launcher.test.mjs:288` pgrep: `"pgrep",`
- **inside_tree** [ppid+cmdline] `apps/desktop/scripts/dev-electron.mjs` (script): dev script kills own children
  - `apps/desktop/scripts/dev-electron.mjs:96` pkill: `NodeChildProcess.spawnSync("pkill", [´-${signal}´, "-P", String(pid)], { stdio: "ignore" });`
  - `apps/desktop/scripts/dev-electron.mjs:106` pkill: `"pkill",`
  - `apps/desktop/scripts/dev-electron.mjs:240` pkill: `NodeChildProcess.spawnSync("pkill", [´-${signal}´, "-P", String(process.pid)], {`
- **inside_tree** [exe] `packages/provider-acp/src/server/AcpSessionRuntime.ts` (source): exe of ACP processes in its own tree — cases: gha:c3-typecheck (typecheck), vm:c3-typecheck (typecheck)
  - `packages/provider-acp/src/server/AcpSessionRuntime.ts:595` /proc+exe: `executable = NodeFS.readlinkSync(´/proc/${pid}/exe´);`
- also: 2 doc_mention, 5 not_a_lookup (in AGENTS.md, apps/server/src/provider/acp/AcpSessionRuntime.processTree.test.ts, knip.jsonc)
- round-1 cases: vm:c1-build-app `vp run --filter @cadro/desktop build:app`; vm:c2-build `vp run --filter @cadro/desktop build`; vm:c3-typecheck `vp run -r --cache --concurrency-limit 4 typecheck`; vm:c4-knip-check-all `vp run knip:check:all`; vm:c5-scenarios `vp run --filter @cadro/scripts scenarios`; vm:c6-test `vp run -r test`; gha:c1-build-app `vp run --filter @cadro/desktop build:app`; gha:c2-build `vp run --filter @cadro/desktop build`; gha:c3-typecheck `vp run -r --cache --concurrency-limit 4 typecheck`; gha:c4-knip-check-all `vp run knip:check:all`; gha:c5-scenarios `vp run --filter @cadro/scripts scenarios`; gha:c6-test `vp run -r test`

### antdv-next/x (6fa5fccc1219)
- round-1 trace evidence: gha:c1-docs-build: pkg:pidtree
- round-1 cases: gha:c1-docs-build `vp run docs:build`; gha:c2-type-check `vp run type-check`; gha:c3-test-coverage `vp run test:coverage`; gha:c4-test `vp run --filter @antdv-next/x-skill test`; gha:c5-build-packages `vp run build:packages`; gha:c6-analyze `vp run docs:build && vp run --filter @antdv-next/docs analyze`

### AnthonyFangqing/agentic-ctf-solver-public (22b5f2cf13e4)
- **inside_tree** [cmdline] `test-challenges/lactf-archive/lactf-2025/web/whats-my-number/ece117-unpredictables/poc/exploit-with-spamming/attack.sh` (script): CTF exploit kills its own spammer.sh
  - `test-challenges/lactf-archive/lactf-2025/web/whats-my-number/ece117-unpredictables/poc/exploit-with-spamming/attack.sh:7` pkill: `pkill -f spammer.sh`
- also: 2 not_a_lookup, 1 doc_mention (in test-challenges/lactf-archive/lactf-2024/crypto/valentines-day/pt.txt, test-challenges/lactf-archive/lactf-2026/rev/reflection/stage1-src/split/Lanon.s)
- round-1 cases: 

### areal-project/AReaL-Harness (d857ab2c0cfe)
- **inside_tree** [exe] `clients/gui/scripts/support/host-cleanup.cjs` (script): NOTABLE: GUI test cleanup finds the Host its CLI started (setsid, detached; pid from host.json), reads /proc/<pid>/exe and EXECUTES that path with `host stop`; then compares exe again before SIGTERM. Traced observer + traced target, fixed by #1113 (under NEW1 it would exec the launcher; falls back to SIGTERM). Read by round-1 cases c2/c4/c5/c6 (vm, cs), all PASS — cases: cs:c5-verify-ci-suite (other), cs:c2-build-suite (build), cs:c6-design-build (build), cs:c4-verify-suite (other), vm:c5-verify-ci-suite (other), vm:c2-build-suite (build) …
  - `clients/gui/scripts/support/host-cleanup.cjs:66` /proc+exe: `if (process.platform === "linux") return readlinkSync(´/proc/${pid}/exe´);`
- **outside_tree** [cmdline] `scripts/offline-upgrade-mac.sh` (script): macOS upgrade script: pgrep -f app/host; macOS-only
  - `scripts/offline-upgrade-mac.sh:21` pgrep: `pgrep -f "AReaL Harness" >/dev/null 2>&1 || break`
  - `scripts/offline-upgrade-mac.sh:24` pgrep: `if pgrep -f "AReaL Harness" >/dev/null 2>&1; then`
  - `scripts/offline-upgrade-mac.sh:33` pgrep: `pgrep -f "areal host run" >/dev/null 2>&1 || break`
  - `scripts/offline-upgrade-mac.sh:36` pgrep: `if pgrep -f "areal host run" >/dev/null 2>&1; then`
- round-1 cases: vm:c1-desktop-build `vp run desktop-build`; vm:c2-build-suite `vp run build-suite`; vm:c3-types-suite `vp run types-suite`; vm:c4-verify-suite `vp run verify-suite`; vm:c5-verify-ci-suite `vp run verify-ci-suite`; vm:c6-design-build `vp run design-build`; cs:c1-desktop-build `vp run desktop-build`; cs:c2-build-suite `vp run build-suite`; cs:c3-types-suite `vp run types-suite`; cs:c4-verify-suite `vp run verify-suite`; cs:c5-verify-ci-suite `vp run verify-ci-suite`; cs:c6-design-build `vp run design-build`

### aybinv7/capubridge (c07410707b46)
- **remote** [-] `apps/desktop/src-tauri/src/commands/mirror.rs` (source): adb shell pkill/pidof on an Android device — cases: vm:c6-test-all (test)
  - `apps/desktop/src-tauri/src/commands/mirror.rs:569` pkill: `&"pkill -f com.genymobile.scrcpy.Server 2>/dev/null; true",`
  - `apps/desktop/src-tauri/src/commands/mirror.rs:597` pkill: `&"pkill -f com.genymobile.scrcpy.Server 2>/dev/null; true",`
  - `apps/desktop/src-tauri/src/commands/mirror.rs:1299` pidof: `&format!("kill -2 $(pidof screenrecord) 2>/dev/null; true"),`
- **remote** [-] `apps/desktop/src/modules/app/__tests__/processRead.test.ts` (test): adb shell pkill/pidof on an Android device — cases: gha:c4-check-ipc-boundary (lint), gha:c3-check-modules (lint), gha:c5-check-vue-types (typecheck), vm:c4-check-ipc-boundary (lint), vm:c3-check-modules (lint), vm:c6-test-all (test)
  - `apps/desktop/src/modules/app/__tests__/processRead.test.ts:104` pidof: `expect(light).toContain(´$(pidof ${APP})´);`
- **remote** [-] `apps/desktop/src/modules/app/process/processRead.ts` (source): adb shell pkill/pidof on an Android device — cases: gha:c4-check-ipc-boundary (lint), gha:c3-check-modules (lint), gha:c5-check-vue-types (typecheck), vm:c4-check-ipc-boundary (lint), vm:c3-check-modules (lint), vm:c6-test-all (test)
  - `apps/desktop/src/modules/app/process/processRead.ts:26` pidof: `´for p in $(pidof ${packageName}); do echo "${PID_MARK} $p"; cat /proc/$p/stat /proc/$p/status 2>/dev/null; done´,`
- round-1 cases: vm:c1-capubridge-cdp-protocol-build `vp run "@capubridge/cdp-protocol#build"`; vm:c2-check-versions `vp run check:versions`; vm:c3-check-modules `vp run check:modules`; vm:c4-check-ipc-boundary `vp run check:ipc-boundary`; vm:c5-check-vue-types `vp run check:vue-types`; vm:c6-test-all `vp run test:all`; gha:c1-capubridge-cdp-protocol-build `vp run "@capubridge/cdp-protocol#build"`; gha:c2-check-versions `vp run check:versions`; gha:c3-check-modules `vp run check:modules`; gha:c4-check-ipc-boundary `vp run check:ipc-boundary`; gha:c5-check-vue-types `vp run check:vue-types`; gha:c6-test-all `vp run test:all`

### aybinv7/capuchoo (a26c97410cc4)
- **remote** [-] `tools/recorder-bench/src/device/app.ts` (script): adb shell pidof
  - `tools/recorder-bench/src/device/app.ts:34` pidof: `const output = (await adb.shell(´pidof ${processName}´).catch(() => "")).trim();`
- round-1 cases: vm:c1-build `vp run -r build`; vm:c2-test `vp run -r test`; vm:c3-libs `vp run libs`; vm:c4-capuchoo-cli-build `vp run -t @capuchoo/cli#build`; vm:c5-typecheck `vp check && vp run -r typecheck && vp run -r test && vp run -r build`; gha:c1-build `vp run -r build`; gha:c2-test `vp run -r test`; gha:c3-libs `vp run libs`; gha:c4-capuchoo-cli-build `vp run -t @capuchoo/cli#build`; gha:c5-typecheck `vp check && vp run -r typecheck && vp run -r test && vp run -r build`

### boardsesh/boardsesh (d78d5dd4e26f)
- round-1 trace evidence: cs:c1-typecheck: ReadDir /proc, bin:ps
- **inside_tree** [fd] `packages/web/scripts/board-render-memory-harness.mjs` (script): reads /proc/<pid>/fd of the browser it launched — cases: cs:c3-check-docs (lint), cs:c1-typecheck (typecheck), vm:c3-check-docs (lint), vm:c1-typecheck (typecheck)
  - `packages/web/scripts/board-render-memory-harness.mjs:124` /proc+exe: `const target = readlinkSync(´/proc/${entry}/fd/${fd}´);`
- **outside_tree** [comm] `.github/workflows/mobile-ota-boot-check.yml` (ci): macOS CI: killall -HUP mDNSResponder (system daemon) — cases: cs:c3-check-docs (lint), vm:c3-check-docs (lint)
  - `.github/workflows/mobile-ota-boot-check.yml:339` killall: `sudo killall -HUP mDNSResponder || true`
- **remote** [-] `scripts/showcase-video-record.ts` (script): adb shell pkill on device — cases: cs:c3-check-docs (lint), cs:c1-typecheck (typecheck), vm:c3-check-docs (lint), vm:c1-typecheck (typecheck)
  - `scripts/showcase-video-record.ts:1019` pkill: `adb(['-s', serial, 'shell', 'pkill', '-INT', 'screenrecord']);`
- **inside_tree** [ppid] `scripts/duo-startup-diagnostics.ts` (script): pgrep -P own child — cases: cs:c3-check-docs (lint), cs:c1-typecheck (typecheck), vm:c3-check-docs (lint), vm:c1-typecheck (typecheck)
  - `scripts/duo-startup-diagnostics.ts:240` pgrep: `const children = command('/usr/bin/pgrep', ['-P', String(child.pid ?? -1)], 3_000);`
- **remote** [-] `scripts/mobile-ota-boot-check.ts` (script): pidof on device/simulator shell — cases: cs:c3-check-docs (lint), cs:c1-typecheck (typecheck), vm:c3-check-docs (lint), vm:c1-typecheck (typecheck)
  - `scripts/mobile-ota-boot-check.ts:403` pidof: `return shell(´pidof ${APP_BUNDLE_ID}´, { allowFailure: true }).trim() !== '';`
- **inside_tree** [ppid] `scripts/dev-sessions.sh` (script): pgrep -P descendants of session pids it started — cases: cs:c3-check-docs (lint), vm:c3-check-docs (lint)
  - `scripts/dev-sessions.sh:98` pgrep: `# ´ps -o rss=´ works on BSD ps (macOS) and procps (Linux); ´pgrep -P´ works`
  - `scripts/dev-sessions.sh:102` pgrep: `for child in $(pgrep -P "$pid" 2>/dev/null || true); do`
  - `scripts/dev-sessions.sh:105` pgrep: `for grandchild in $(pgrep -P "$child" 2>/dev/null || true); do`
  - `scripts/dev-sessions.sh:108` pgrep: `for ggchild in $(pgrep -P "$grandchild" 2>/dev/null || true); do`
- **remote** [-] `scripts/lib/mobile-profile-device.ts` (script): adb shell pidof on device — cases: cs:c3-check-docs (lint), cs:c1-typecheck (typecheck), vm:c3-check-docs (lint), vm:c1-typecheck (typecheck)
  - `scripts/lib/mobile-profile-device.ts:54` pidof: `const stdout = execFileSync(adbExecutable(), ['-s', device, 'shell', 'pidof', PROFILE_APP_ID], {`
- **remote** [-] `scripts/lib/instructional-video/capture.ts` (script): adb shell pidof on device — cases: cs:c3-check-docs (lint), cs:c1-typecheck (typecheck), vm:c3-check-docs (lint), vm:c1-typecheck (typecheck)
  - `scripts/lib/instructional-video/capture.ts:695` pidof: `const pid = command(adb, ['-s', serial, 'shell', 'pidof', 'screenrecord'], env, 5000).trim();`
- **self** [-] `scripts/auth-rehearsal/isolated-target.ts` (script): /proc/self/ns, /proc/net/route (inside containers) — cases: cs:c3-check-docs (lint), cs:c1-typecheck (typecheck), vm:c3-check-docs (lint), vm:c1-typecheck (typecheck)
  - `scripts/auth-rehearsal/isolated-target.ts:230` /proc+exe: `postgresNamespace: await pinned(['exec', postgres.id, 'readlink', '/proc/self/ns/net']),`
  - `scripts/auth-rehearsal/isolated-target.ts:231` /proc+exe: `runtimeNamespace: await pinned(['exec', runtime.id, 'readlink', '/proc/self/ns/net']),`
- **self** [-] `scripts/auth-rehearsal/isolated-runtime.ts` (script): /proc/self/ns, /proc/net/route (inside containers) — cases: cs:c3-check-docs (lint), cs:c1-typecheck (typecheck), vm:c3-check-docs (lint), vm:c1-typecheck (typecheck)
  - `scripts/auth-rehearsal/isolated-runtime.ts:25` /proc+exe: `readlinkSync('/proc/self/ns/net') !== receipt.networkNamespace`
  - `scripts/auth-rehearsal/isolated-runtime.ts:28` /proc+exe: `const routes = readFileSync('/proc/net/route', 'utf8').trim().split('\n').slice(1);`
- **self** [-] `scripts/auth-rehearsal/__tests__/isolated-runtime.test.ts` (test): /proc/self/ns, /proc/net/route (inside containers) — cases: cs:c1-typecheck (typecheck), vm:c1-typecheck (typecheck)
  - `scripts/auth-rehearsal/__tests__/isolated-runtime.test.ts:22` /proc+exe: `path === '/proc/net/route'`
- also: 2 doc_mention (in .claude/skills/bug-bash-campaign/SKILL.md, docs/operations/mobile-ota-updates.md)
- round-1 cases: vm:c1-typecheck ``; vm:c2-check-public-api-openapi ``; vm:c3-check-docs ``; vm:c4-check-i18n ``; vm:c5-check-velvet-tokens ``; vm:c6-check-board-render-version ``; cs:c1-typecheck ``; cs:c2-check-public-api-openapi ``; cs:c3-check-docs ``; cs:c4-check-i18n ``; cs:c5-check-velvet-tokens ``; cs:c6-check-board-render-version ``

### boburning/portcove (63bd33011b15)
- **inside_tree** [ppid] `apps/desktop/scripts/desktop-macos-installed-update-test.mts` (script): macOS: pgrep -P of the app it launched
  - `apps/desktop/scripts/desktop-macos-installed-update-test.mts:188` pgrep: `const output = execFileSync("/usr/bin/pgrep", ["-P", String(pid)], {`
- **inside_tree** [exe] `apps/desktop/scripts/native-linux-folder-picker.py` (script): verifies /proc/<pid>/exe of the unshare/helper it started itself (strict identity check)
  - `apps/desktop/scripts/native-linux-folder-picker.py:29` /proc+exe: `if str(Path(f"/proc/{pid}/exe").resolve(strict=True)) != str(Path("/usr/bin/unshare").resolve(strict=True)) or init not `
  - `apps/desktop/scripts/native-linux-folder-picker.py:54` /proc+exe: `if str(Path(f"/proc/{pid}/exe").resolve(strict=True)) != self.executable:`
  - `apps/desktop/scripts/native-linux-folder-picker.py:56` /proc+exe: `with open(f"/proc/{pid}/exe", "rb") as binary:`
  - `apps/desktop/scripts/native-linux-folder-picker.py:65` /proc+exe: `metadata = os.stat(f"/proc/{pid}/exe")`
  - `apps/desktop/scripts/native-linux-folder-picker.py:78` /proc+exe: `metadata = os.stat(f"/proc/{pid}/exe")`
  - `apps/desktop/scripts/native-linux-folder-picker.py:79` /proc+exe: `if str(Path(f"/proc/{pid}/exe").resolve(strict=True)) != self.executable or (metadata.st_dev, metadata.st_ino, metadata.`
- **inside_tree** [exe] `apps/desktop/scripts/desktop-appimage-update-test.mts` (script): reads exe/environ of the AppImage process the test launched (before.pid)
  - `apps/desktop/scripts/desktop-appimage-update-test.mts:505` /proc+exe: `const image = await readlink(´/proc/${before.pid}/exe´);`
  - `apps/desktop/scripts/desktop-appimage-update-test.mts:507` /proc+exe: `const env = (await readFile(´/proc/${before.pid}/environ´, "utf8")).split("\0");`
- **inside_tree** [exe] `apps/desktop/scripts/desktop-qualification-history-test.mts` (script): exe of a pid from its own qualification run
  - `apps/desktop/scripts/desktop-qualification-history-test.mts:162` /proc+exe: `const executable = await link(´/proc/${pid}/exe´).catch((error) => {`
- **inside_tree** [exe] `apps/desktop/scripts/native-linux-public-fuse.py` (script): reads exe of the FUSE helper it spawned
  - `apps/desktop/scripts/native-linux-public-fuse.py:286` /proc+exe: `with open(f"/proc/{pid}/exe", "rb") as source:`
- **inside_tree** [exe+fd] `apps/desktop/scripts/desktop-linux-webkit-inspector.mts` (script): exe/fd of the WebKit process its own app started; hashes exe against expected sha256 (would fail if exe named the launcher and observer were untraced)
  - `apps/desktop/scripts/desktop-linux-webkit-inspector.mts:197` /proc+exe: `const descriptors = await readdir(´/proc/${pid}/fd´);`
  - `apps/desktop/scripts/desktop-linux-webkit-inspector.mts:200` /proc+exe: `const link = await readlink(´/proc/${pid}/fd/${descriptor}´).catch(() => null);`
  - `apps/desktop/scripts/desktop-linux-webkit-inspector.mts:219` /proc+exe: `const executable = await realpath(´/proc/${owner.pid}/exe´);`
  - `apps/desktop/scripts/desktop-linux-webkit-inspector.mts:221` /proc+exe: `assert.equal(await sha256(´/proc/${owner.pid}/exe´), expectedSha256);`
  - `apps/desktop/scripts/desktop-linux-webkit-inspector.mts:222` /proc+exe: `const namespace = await readlink(´/proc/${owner.pid}/ns/pid´);`
  - `apps/desktop/scripts/desktop-linux-webkit-inspector.mts:226` /proc+exe: `async (name) => [name, await readlink(´/proc/${owner.pid}/ns/${name}´)] as const,`
  - … 1 more
- **inside_tree** [exe] `apps/desktop/scripts/native-linux-isolated-init.py` (script): isolated init hashes /proc/<pid>/exe of processes it supervises in its own namespace
  - `apps/desktop/scripts/native-linux-isolated-init.py:211` /proc+exe: `require(not proc_image or re.fullmatch(r"/proc/[1-9][0-9]*/exe", str(filename)), "fixed live image path required")`
  - `apps/desktop/scripts/native-linux-isolated-init.py:400` /proc+exe: `image = os.readlink(f"/proc/{pid}/exe")`
  - `apps/desktop/scripts/native-linux-isolated-init.py:431` /proc+exe: `executable_sha256 = read_regular(f"/proc/{pid}/exe", 256 * MIB, proc_image=True)`
  - `apps/desktop/scripts/native-linux-isolated-init.py:433` /proc+exe: `inspect_process_stat(bounded_text(f"/proc/{pid}/stat", 4096), pid) == process`
  - `apps/desktop/scripts/native-linux-isolated-init.py:434` /proc+exe: `and bounded_text(f"/proc/{pid}/maps", MIB) == maps`
  - `apps/desktop/scripts/native-linux-isolated-init.py:435` /proc+exe: `and os.readlink(f"/proc/{pid}/exe") == image,`
  - … 9 more
- **self** [-] `scripts/catalog-recovery-vault.test.mts` (test): /proc/self/fd
  - `scripts/catalog-recovery-vault.test.mts:494` /proc+exe: `const filename = await readlink(´/proc/self/fd/${this.fd}´);`
- **inside_tree** [exe] `scripts/desktop-linux-native-session.test.mts` (test): finds the sleep it started by exe == /usr/bin/sleep among its descendants
  - `scripts/desktop-linux-native-session.test.mts:674` /proc+exe: `if Path(f'/proc/{current}/exe').resolve() == Path('/usr/bin/sleep').resolve(): candidates.append(current)`
- **inside_tree** [exe] `scripts/desktop-linux-media.mts` (script): exe of child.pid it spawned
  - `scripts/desktop-linux-media.mts:777` /proc+exe: `assert.equal(await realpath(´/proc/${child.pid}/exe´), report.executable.path);`
  - `scripts/desktop-linux-media.mts:780` /proc+exe: `.update(await readFile(´/proc/${child.pid}/exe´))`
- **inside_tree** [title] `scripts/heavy-rust-test-lock.mts` (script): sets process.title as a marker that its own lock holders look up (cmdline); title -> cmdline works under the launcher
  - `scripts/heavy-rust-test-lock.mts:624` process.title=: `process.title = ´${processTitleMarkerPrefix}${processToken} ${originalProcessTitle}´;`
  - `scripts/heavy-rust-test-lock.mts:674` process.title=: `process.title = originalProcessTitle;`
  - `scripts/heavy-rust-test-lock.mts:752` process.title=: `process.title = originalProcessTitle;`
- **self** [-] `scripts/native-qualification-linux-supervisor.py` (script): /proc/self/fd
  - `scripts/native-qualification-linux-supervisor.py:167` /proc+exe: `os.readlink(f"/proc/self/fd/{self.directory}") == str(self.path), "initial held cgroup path differs"`
  - `scripts/native-qualification-linux-supervisor.py:214` /proc+exe: `os.readlink(f"/proc/self/fd/{self.directory}") == str(self.path) + " (deleted)",`
- **inside_tree** [title] `scripts/resource-capacity.mts` (script): process.title marker for its own processes
  - `scripts/resource-capacity.mts:94` process.title=: `process.title = ´portcove-rust:${processToken} ${originalTitle}´;`
  - `scripts/resource-capacity.mts:100` process.title=: `if (--identityUsers === 0 && process.platform === "darwin") process.title = originalTitle;`
- **inside_tree** [exe] `scripts/desktop-scenarios.test.mts` (test): /proc/<own pid>/exe and a mocked path
  - `scripts/desktop-scenarios.test.mts:593` /proc+exe: `assert.equal(file, "/proc/123/exe");`
  - `scripts/desktop-scenarios.test.mts:808` /proc+exe: `executable: await readlink(´/proc/${process.pid}/exe´),`
- **self** [-] `scripts/release-native-wsl-bootstrap.mts` (script): /proc/self/exe hash check inside a WSL isolate
  - `scripts/release-native-wsl-bootstrap.mts:27` /proc+exe: `need(read_hash('/usr/bin/python3',128*1024*1024,True)[1]==python_sha and read_hash('/proc/self/exe',128*1024*1024,True)[`
- **inside_tree** [ns] `scripts/semantic-review-linux-supervisor.py` (script): /proc/self/fd and /proc/<pid>/ns of its own supervised processes
  - `scripts/semantic-review-linux-supervisor.py:786` /proc+exe: `os.readlink(f"/proc/self/fd/{self.directory}") == str(self.path), "initial held cgroup path differs"`
  - `scripts/semantic-review-linux-supervisor.py:833` /proc+exe: `os.readlink(f"/proc/self/fd/{self.directory}") == str(self.path) + " (deleted)",`
  - `scripts/semantic-review-linux-supervisor.py:999` /proc+exe: `name: os.readlink(f"/proc/{pid}/ns/{name}") for name in ("user", "pid", "net", "mnt", "ipc", "uts", "cgroup")`
- **self** [-] `scripts/desktop-linux-namespace-preflight.mts` (script): /proc/self/* and parent's status
  - `scripts/desktop-linux-namespace-preflight.mts:28` /proc+exe: `status: read("/proc/self/status"),`
  - `scripts/desktop-linux-namespace-preflight.mts:29` /proc+exe: `apparmor: read("/proc/self/attr/current"),`
  - `scripts/desktop-linux-namespace-preflight.mts:31` /proc+exe: `["user", "mnt", "pid"].map((name) => [name, readlinkSync(´/proc/self/ns/${name}´)]),`
  - `scripts/desktop-linux-namespace-preflight.mts:33` /proc+exe: `parent_status: read(´/proc/${process.ppid}/status´),`
  - `scripts/desktop-linux-namespace-preflight.mts:34` /proc+exe: `parent_apparmor: read(´/proc/${process.ppid}/attr/current´),`
- also: 9 not_a_lookup (in scripts/desktop-boundary-wiring.test.mts, scripts/native-linux-isolated-init.test.py, scripts/release-native-wsl-boundary.test.mts)
- round-1 cases: vm:c1-frontend-static `vp run frontend:static`; vm:c2-frontend-unit `vp run frontend:unit`; vm:c3-frontend-content `vp run frontend:content`; vm:c4-frontend-browser `vp run frontend:browser`; vm:c5-native-tools `vp run native:tools`; vm:c6-frontend-verify `vp run frontend:verify`; gha:c1-frontend-static `vp run frontend:static`; gha:c2-frontend-unit `vp run frontend:unit`; gha:c3-frontend-content `vp run frontend:content`; gha:c4-frontend-browser `vp run frontend:browser`; gha:c5-native-tools `vp run native:tools`; gha:c6-frontend-verify `vp run frontend:verify`

### braintrustdata/braintrust-sdk-javascript (3dce425ca2c6)
- round-1 trace evidence: vm:c1-build: pkg:tree-kill; vm:c2-check-typings: pkg:tree-kill; gha:c1-build: pkg:tree-kill; gha:c2-check-typings: pkg:tree-kill
- **outside_tree** [cmdline] `integrations/temporal-js/examples/temporal-cjs/mise.toml` (source): mise tasks: pkill -f temporal / worker started by an earlier task; by command line; not round-1 cases
  - `integrations/temporal-js/examples/temporal-cjs/mise.toml:36` pkill: `pkill -f 'examples/temporal.*ts-node' 2>/dev/null || true`
  - `integrations/temporal-js/examples/temporal-cjs/mise.toml:37` pkill: `pkill -f 'overmind.*temporal' 2>/dev/null || true`
- **outside_tree** [cmdline] `integrations/temporal-js/examples/temporal-ai-sdk/mise.toml` (source): mise tasks: pkill -f temporal / worker started by an earlier task; by command line; not round-1 cases
  - `integrations/temporal-js/examples/temporal-ai-sdk/mise.toml:45` pkill: `run = "pkill -f temporal || true; pkill -f src/worker.ts || true"`
  - `integrations/temporal-js/examples/temporal-ai-sdk/mise.toml:50` pkill: `pkill -f 'examples/temporal.*ts-node' 2>/dev/null || true`
  - `integrations/temporal-js/examples/temporal-ai-sdk/mise.toml:51` pkill: `pkill -f 'overmind.*temporal' 2>/dev/null || true`
  - `integrations/temporal-js/examples/temporal-ai-sdk/mise.toml:52` pkill: `pkill -f 'temporal' 2>/dev/null || true`
- **outside_tree** [cmdline] `integrations/temporal-js/examples/temporal-esm/mise.toml` (source): mise tasks: pkill -f temporal / worker started by an earlier task; by command line; not round-1 cases
  - `integrations/temporal-js/examples/temporal-esm/mise.toml:40` pkill: `run = "pkill -f temporal || true; pkill -f src/worker.ts || true"`
  - `integrations/temporal-js/examples/temporal-esm/mise.toml:45` pkill: `pkill -f 'examples/temporal.*ts-node' 2>/dev/null || true`
  - `integrations/temporal-js/examples/temporal-esm/mise.toml:46` pkill: `pkill -f 'overmind.*temporal' 2>/dev/null || true`
  - `integrations/temporal-js/examples/temporal-esm/mise.toml:47` pkill: `pkill -f 'temporal' 2>/dev/null || true`
- round-1 cases: vm:c1-build `vp run -r build`; vm:c2-check-typings `vp run -r check:typings`; vm:c3-test `vp run --filter='*' --filter='@braintrust/*' --filter='!braintrust-sdk`; vm:c4-test-e2e `vp run --filter=@braintrust/js-e2e-tests test:e2e`; vm:c5-test-e2e-update `vp run --filter=@braintrust/js-e2e-tests test:e2e:update`; vm:c6-playground `vp run --filter=braintrust playground`; gha:c1-build `vp run -r build`; gha:c2-check-typings `vp run -r check:typings`; gha:c3-test `vp run --filter='*' --filter='@braintrust/*' --filter='!braintrust-sdk`; gha:c4-test-e2e `vp run --filter=@braintrust/js-e2e-tests test:e2e`; gha:c5-test-e2e-update `vp run --filter=@braintrust/js-e2e-tests test:e2e:update`; gha:c6-playground `vp run --filter=braintrust playground`

### brandhaug/b2b-saas-starter (f9053a4022a4)
- also: 2 doc_mention (in docs/research/upstream-code-conventions-comparison.md, docs/setup.md)
- round-1 cases: vm:c1-typecheck `vp run typecheck`; vm:c2-lint `vp run lint`; vm:c3-dead-code `vp run dead-code`; vm:c4-build `vp run build`; vm:c5-build `pnpm run infra:check && pnpm -C packages/i18n generate && vp run -r bu`; vm:c6-test `pnpm -C packages/i18n generate && vp run -r test`; cs:c1-typecheck `vp run typecheck`; cs:c2-lint `vp run lint`; cs:c3-dead-code `vp run dead-code`; cs:c4-build `vp run build`; cs:c5-build `pnpm run infra:check && pnpm -C packages/i18n generate && vp run -r bu`; cs:c6-test `pnpm -C packages/i18n generate && vp run -r test`; gha:c1-typecheck `vp run typecheck`; gha:c2-lint `vp run lint`; gha:c3-dead-code `vp run dead-code`; gha:c4-build `vp run build`; gha:c5-build `pnpm run infra:check && pnpm -C packages/i18n generate && vp run -r bu`; gha:c6-test `pnpm -C packages/i18n generate && vp run -r test`

### cascivo/cascivo (85337616e58a)
- round-1 trace evidence: vm:c5-test: ReadDir /proc, bin:ps; gha:c5-test: ReadDir /proc, bin:ps
- round-1 cases: vm:c1-build `pnpm exec vp run -r build`; vm:c2-cascivo-json-playground-build `pnpm exec vp run @cascivo/json-playground#build`; vm:c3-cascivo-app-build `pnpm exec vp run @cascivo/app#build`; vm:c4-check `pnpm exec vp run -r --no-cache check`; vm:c5-test `pnpm exec vp run -r --no-cache test`; vm:c6-cascivo-site-build `pnpm exec vp run @cascivo/site#build`; gha:c1-build `pnpm exec vp run -r build`; gha:c2-cascivo-json-playground-build `pnpm exec vp run @cascivo/json-playground#build`; gha:c3-cascivo-app-build `pnpm exec vp run @cascivo/app#build`; gha:c4-check `pnpm exec vp run -r --no-cache check`; gha:c5-test `pnpm exec vp run -r --no-cache test`; gha:c6-cascivo-site-build `pnpm exec vp run @cascivo/site#build`

### chenxin-yan/crust (eee5648ebd33)
- **self** [-] `packages/store/src/lock.ts` (source): /proc/self/ns/pid and boot_id for lock identity — cases: cs:c5-check-task (lint), cs:c6-check-types-task (typecheck), cs:c3-build-task (build), cs:c1-build-task (build), cs:c4-build-task (build), vm:c5-check-task (lint) …
  - `packages/store/src/lock.ts:99` /proc+exe: `bootId: linux ? await readTrimmed("/proc/sys/kernel/random/boot_id") : null,`
  - `packages/store/src/lock.ts:100` /proc+exe: `pidNamespace: linux ? await readlink("/proc/self/ns/pid").catch(() => null) : null,`
- **self** [-] `packages/crust/src/launcher.ts` (source): /proc/self/exe ELF header read (musl detection) — cases: cs:c5-check-task (lint), cs:c6-check-types-task (typecheck), cs:c3-build-task (build), cs:c1-build-task (build), cs:c4-build-task (build), vm:c5-check-task (lint) …
  - `packages/crust/src/launcher.ts:49` /proc+exe: `const fd = openSync("/proc/self/exe", "r");`
- **inside_tree** [ppid] `packages/crust/tests/launcher.integration.test.ts` (test): pgrep -P of the PTY host it spawned; /proc/self/exe header — cases: cs:c5-check-task (lint), cs:c6-check-types-task (typecheck), cs:c3-build-task (build), cs:c1-build-task (build), vm:c5-check-task (lint), vm:c6-check-types-task (typecheck) …
  - `packages/crust/tests/launcher.integration.test.ts:28` /proc+exe: `const head = readFileSync("/proc/self/exe").subarray(0, 2048).toString("latin1");`
  - `packages/crust/tests/launcher.integration.test.ts:212` pgrep: `it.skipIf(!hasPty || spawnSync("pgrep", ["-V"]).error !== undefined)(`
  - `packages/crust/tests/launcher.integration.test.ts:219` pgrep: `const launcher = spawnSync("pgrep", ["-P", String(host)], { encoding: "utf8" });`
- round-1 cases: vm:c1-build-task `pnpm exec vp run --no-cache --fail-if-no-match --filter './packages/*'`; vm:c2-build-task `pnpm exec vp run --fail-if-no-match --filter @crustjs/core build:task`; vm:c3-build-task `vp run -r build:task`; vm:c4-build-task `vp run --filter ./apps/docs build:task`; vm:c5-check-task `vp run --fail-if-no-match --filter "./packages/*" build:task && vp run`; vm:c6-check-types-task `vp run -r check:types:task`; cs:c1-build-task `pnpm exec vp run --no-cache --fail-if-no-match --filter './packages/*'`; cs:c2-build-task `pnpm exec vp run --fail-if-no-match --filter @crustjs/core build:task`; cs:c3-build-task `vp run -r build:task`; cs:c4-build-task `vp run --filter ./apps/docs build:task`; cs:c5-check-task `vp run --fail-if-no-match --filter "./packages/*" build:task && vp run`; cs:c6-check-types-task `vp run -r check:types:task`

### Chia1104/solyx (6266ecb057a4)
- also: 2 doc_mention (in docs/kb/Knowledge/solyx-nightly-crash-diagnosis.md, docs/kb/Knowledge/solyx-test-run-quirks.md)
- round-1 cases: vm:c1-solyx-kernel-build `vp run @solyx/kernel#build`; vm:c2-test `vp run -r test`; vm:c3-build `vp run -r build`; vm:c4-solyx-desktop-build `vp run @solyx/desktop#build`; vm:c5-solyx-website-build `vp run @solyx/website#build`; gha:c1-solyx-kernel-build `vp run @solyx/kernel#build`; gha:c2-test `vp run -r test`; gha:c3-build `vp run -r build`; gha:c4-solyx-desktop-build `vp run @solyx/desktop#build`; gha:c5-solyx-website-build `vp run @solyx/website#build`

### cloudflare/cloudflare-os (d1c2c5b94b09)
- **inside_tree** [ppid] `scripts/kill-process-tree.ts` (script): kill-process-tree via pgrep -P
  - `scripts/kill-process-tree.ts:18` pgrep: `// the lister reports failure -- ´pgrep´ exits 1 for "no matches", which is not an error here.`
  - `scripts/kill-process-tree.ts:38` pgrep: `? ["pgrep", ["-P", String(pid)]]`
  - `scripts/kill-process-tree.ts:95` pgrep: `// killing the wrapper first reparents its children to pid 1, after which ´pgrep -P <wrapper>´`
- round-1 cases: vm:c1-build-configurator `vp run -F @gadgets/confluence-gatekeeper build:configurator && vitest `; vm:c2-build-app `pnpm run typecheck:app && vp run --cache build:app && tsc`; vm:c3-build `vp run -F @gadgets/typed-storage build && vitest run && vitest run -c `; vm:c4-build-configurator `vp run -F @gadgets/github-gatekeeper build:configurator && vitest run `; vm:c5-build-configurator `vp run -F @gadgets/gitlab-gatekeeper build:configurator && vitest run `; vm:c6-build-configurator `vp run -F @gadgets/google-gatekeeper build:configurator && vitest run `; cs:c1-build-configurator `vp run -F @gadgets/confluence-gatekeeper build:configurator && vitest `; cs:c2-build-app `pnpm run typecheck:app && vp run --cache build:app && tsc`; cs:c3-build `vp run -F @gadgets/typed-storage build && vitest run && vitest run -c `; cs:c4-build-configurator `vp run -F @gadgets/github-gatekeeper build:configurator && vitest run `; cs:c5-build-configurator `vp run -F @gadgets/gitlab-gatekeeper build:configurator && vitest run `; cs:c6-build-configurator `vp run -F @gadgets/google-gatekeeper build:configurator && vitest run `

### cloudflare/cloudflare-os-workshop (7478a241b84c)
- **inside_tree** [ppid] `cloudflare-os/scripts/kill-process-tree.ts` (script): kill-process-tree via pgrep -P
  - `cloudflare-os/scripts/kill-process-tree.ts:18` pgrep: `// the lister reports failure -- ´pgrep´ exits 1 for "no matches", which is not an error here.`
  - `cloudflare-os/scripts/kill-process-tree.ts:38` pgrep: `? ["pgrep", ["-P", String(pid)]]`
  - `cloudflare-os/scripts/kill-process-tree.ts:83` pgrep: `// killing the wrapper first reparents its children to pid 1, after which ´pgrep -P <wrapper>´`
- round-1 cases: vm:c1-build `vp run -r --cache build`; vm:c2-test `node --test 'scripts/**/*.test.ts' && vp run --filter '!cloudflare-os-`; gha:c1-build `vp run -r --cache build`; gha:c2-test `node --test 'scripts/**/*.test.ts' && vp run --filter '!cloudflare-os-`

### cloudflare/vinext (eb205cb37567)
- **inside_tree** [pgid] `benchmarks/run.mjs` (source): pgrep -g of the server process group it started (benchmark) — cases: cs:c2-check (lint), cs:c3-knip (lint), vm:c2-check (lint), vm:c3-knip (lint)
  - `benchmarks/run.mjs:105` pgrep: `* On Linux, ´pgrep -g´ enumerates PIDs in the process group reliably.`
  - `benchmarks/run.mjs:106` pgrep: `* On macOS, ´pgrep -g´ matches by GID (not PGID), so instead we list all`
  - `benchmarks/run.mjs:114` pgrep: `const pidsRaw = execSync(´pgrep -g ${pid}´, { encoding: "utf-8" }).trim();`
- **outside_tree** [uid] `benchmarks/perf/run-scenarios.mjs` (source): sudo pkill -u <user> (benchmark user's processes); not a round-1 case — cases: cs:c2-check (lint), vm:c2-check (lint)
  - `benchmarks/perf/run-scenarios.mjs:84` pkill: `execFileSync("sudo", ["pkill", signal, "-u", user], { stdio: "ignore" });`
- **inside_tree** [ppid] `scripts/profile-vinext-dev-macos.sh` (script): macOS profiling: pgrep -P
  - `scripts/profile-vinext-dev-macos.sh:137` pgrep: `done < <(pgrep -P "${pid}" 2>/dev/null || true)`
- round-1 cases: vm:c1-build `vp run build`; vm:c2-check `vp run check`; vm:c3-knip `vp run knip`; vm:c4-cloudflare-workers-response-s `vp run @cloudflare/workers-response-store#test`; vm:c5-vinext-cloudflare-test `vp run @vinext/cloudflare#test`; vm:c6-vinext-build `vp run vinext#build`; cs:c1-build `vp run build`; cs:c2-check `vp run check`; cs:c3-knip `vp run knip`; cs:c4-cloudflare-workers-response-s `vp run @cloudflare/workers-response-store#test`; cs:c5-vinext-cloudflare-test `vp run @vinext/cloudflare#test`; cs:c6-vinext-build `vp run vinext#build`

### danestves/outlayr (ef23ed1b80d6)
- also: 1 doc_mention (in .agents/skills/apple-targets/file-provider.md)
- round-1 cases: vm:c1-i18n-test `vp run --filter @outlayr/native i18n:test`; vm:c2-i18n-build `vp run i18n:build`; vm:c3-build `vp run -r --cache build`; vm:c4-check-types `vp run -r --cache check-types`; vm:c5-test `vp run -r --cache test`; cs:c1-i18n-test `vp run --filter @outlayr/native i18n:test`; cs:c2-i18n-build `vp run i18n:build`; cs:c3-build `vp run -r --cache build`; cs:c4-check-types `vp run -r --cache check-types`; cs:c5-test `vp run -r --cache test`; gha:c1-i18n-test `vp run --filter @outlayr/native i18n:test`; gha:c2-i18n-build `vp run i18n:build`; gha:c3-build `vp run -r --cache build`; gha:c4-check-types `vp run -r --cache check-types`; gha:c5-test `vp run -r --cache test`

### deathemperor/infinitus (4a03ab116ec2)
- **inside_tree** [cmdline] `.repos/effect/packages/effect/test/process/ChildProcessSpawnerTest.ts` (test): vendored effect test
  - `.repos/effect/packages/effect/test/process/ChildProcessSpawnerTest.ts:1132` pkill: `const handle = yield* ChildProcess.make("bash", ["-c", ´pkill -f '${escaped}' || true´])`
- **remote** [cmdline] `.repos/alchemy-effect/packages/integration-tests/test/Cloudflare/Container/fixtures/native/object.ts` (test): Cloudflare container fixture
  - `.repos/alchemy-effect/packages/integration-tests/test/Cloudflare/Container/fixtures/native/object.ts:142` pgrep: `// ´30[1]´ keeps pgrep from matching this shell's own command line.`
  - `.repos/alchemy-effect/packages/integration-tests/test/Cloudflare/Container/fixtures/native/object.ts:147` pgrep: `"for i in 1 2 3 4 5 6; do pgrep -f 'sleep 30[1]' >/dev/null || exit 0; sleep 0.5; done; pgrep -f 'sleep 30[1]'",`
- **outside_tree** [comm+cmdline] `apps/mac/run-unbundled.sh` (script): macOS app dev/e2e scripts: pkill -x Infinitus, pkill -f app paths, pgrep -x sim tools; macOS-only, not Linux
  - `apps/mac/run-unbundled.sh:17` pkill: `pkill -x Infinitus 2>/dev/null || true`
  - `apps/mac/run-unbundled.sh:18` pkill: `pkill -x Infinitus-unbundled 2>/dev/null || true`
- **outside_tree** [comm+cmdline] `apps/mac/dev.sh` (script): macOS app dev/e2e scripts: pkill -x Infinitus, pkill -f app paths, pgrep -x sim tools; macOS-only, not Linux
  - `apps/mac/dev.sh:27` pkill: `pkill -x Infinitus`
- **outside_tree** [comm+cmdline] `apps/mac/tools/e2e.sh` (script): macOS app dev/e2e scripts: pkill -x Infinitus, pkill -f app paths, pgrep -x sim tools; macOS-only, not Linux
  - `apps/mac/tools/e2e.sh:62` pkill: `pkill -f "$APP" 2>/dev/null || true`
  - `apps/mac/tools/e2e.sh:69` pkill: `pkill -f "${INFINITUS_SWAPD_CLI#/private} auto" 2>/dev/null || true`
  - `apps/mac/tools/e2e.sh:70` pkill: `pkill -f "$SOCKDIR/aws" 2>/dev/null || true`
  - `apps/mac/tools/e2e.sh:71` pkill: `pkill -f "aws-own-login-listener" 2>/dev/null || true`
  - `apps/mac/tools/e2e.sh:72` pkill: `pkill -f "profile e2e-orphan" 2>/dev/null || true`
  - `apps/mac/tools/e2e.sh:234` pgrep: `pgrep -f "profile e2e-orphan" >/dev/null || fail "orphan login fixture did not start"`
  - … 6 more
- **outside_tree** [comm+cmdline] `apps/mac/tools/sim-teardown.sh` (script): macOS app dev/e2e scripts: pkill -x Infinitus, pkill -f app paths, pgrep -x sim tools; macOS-only, not Linux
  - `apps/mac/tools/sim-teardown.sh:16` pgrep: `pgrep -x "$tool" >/dev/null 2>&1 && exit 0`
- **outside_tree** [comm+cmdline] `apps/mac/Sources/Infinitus/Lifecycle.swift` (source): macOS app dev/e2e scripts: pkill -x Infinitus, pkill -f app paths, pgrep -x sim tools; macOS-only, not Linux
  - `apps/mac/Sources/Infinitus/Lifecycle.swift:46` killall: `/// (osascript, the relaunch path, a ´killall´-less quit from another`
- **outside_tree** [comm+cmdline] `apps/mac/Sources/InfinitusTray/EngineProbe.swift` (source): macOS app dev/e2e scripts: pkill -x Infinitus, pkill -f app paths, pgrep -x sim tools; macOS-only, not Linux
  - `apps/mac/Sources/InfinitusTray/EngineProbe.swift:9` pgrep: `let candidates = ["/usr/bin/pgrep", "/bin/pgrep", "/usr/local/bin/pgrep"]`
  - `apps/mac/Sources/InfinitusTray/EngineProbe.swift:15` pgrep: `.map { "\($0)/pgrep" }`
  - `apps/mac/Sources/InfinitusTray/EngineProbe.swift:20` pgrep: `guard let pgrep = pgrepPath else { return false }`
  - `apps/mac/Sources/InfinitusTray/EngineProbe.swift:22` pgrep: `process.executableURL = URL(fileURLWithPath: pgrep)`
- **outside_tree** [comm+cmdline] `apps/mac/Sources/InfinitusTray/InfinitusTray.swift` (source): macOS app dev/e2e scripts: pkill -x Infinitus, pkill -f app paths, pgrep -x sim tools; macOS-only, not Linux
  - `apps/mac/Sources/InfinitusTray/InfinitusTray.swift:162` pkill: `on-click ´infinitus-tray rotate && pkill -RTMIN+8 waybar´.`
- **outside_tree** [comm+cmdline] `apps/mac/docs/superpowers/plans/2026-09-15-team-rebuild.md` (doc): macOS app dev/e2e scripts: pkill -x Infinitus, pkill -f app paths, pgrep -x sim tools; macOS-only, not Linux
  - `apps/mac/docs/superpowers/plans/2026-09-15-team-rebuild.md:21` pkill: `- Bundle id ´run.infinitus´ never changes. Dev instances need ´INFINITUS_CONTROL_SOCKET=/tmp/<short>.sock´ and ´INFINITU`
- **outside_tree** [comm+cmdline] `apps/mac/docs/superpowers/plans/2026-09-05-team-lock.md` (doc): macOS app dev/e2e scripts: pkill -x Infinitus, pkill -f app paths, pgrep -x sim tools; macOS-only, not Linux
  - `apps/mac/docs/superpowers/plans/2026-09-05-team-lock.md:1129` pkill: `cd /Users/deathemperor/death/limitless-t-lock && pkill -f "\.build/debug/Infinitus$" 2>/dev/null; \`
  - `apps/mac/docs/superpowers/plans/2026-09-05-team-lock.md:1133` pkill: `Expected: ´{"enabled":false,"locked":false,"relock":"1 h"}´ (the debug binary's own ´Infinitus´ prefs domain, default of`
- **outside_tree** [comm+cmdline] `apps/mac/docs/superpowers/plans/2026-09-06-settings-accounts.md` (doc): macOS app dev/e2e scripts: pkill -x Infinitus, pkill -f app paths, pgrep -x sim tools; macOS-only, not Linux
  - `apps/mac/docs/superpowers/plans/2026-09-06-settings-accounts.md:449` pkill: `Open Settings → Accounts, drag row 2 above row 1, confirm the order changes and that the section is as tall as its rows `
- **outside_tree** [comm+cmdline] `apps/mac/packaging/omarchy/waybar-infinitus.jsonc` (source): macOS app dev/e2e scripts: pkill -x Infinitus, pkill -f app paths, pgrep -x sim tools; macOS-only, not Linux
  - `apps/mac/packaging/omarchy/waybar-infinitus.jsonc:11` pkill: `"on-click": "infinitus-tray rotate && pkill -RTMIN+8 waybar",`
- **outside_tree** [comm+cmdline] `apps/mac/packaging/omarchy/README.md` (doc): macOS app dev/e2e scripts: pkill -x Infinitus, pkill -f app paths, pgrep -x sim tools; macOS-only, not Linux
  - `apps/mac/packaging/omarchy/README.md:46` pgrep: `(´pgrep -f "swapd auto"´) — the Linux tray has no supervisor of its own`
- **outside_tree** [exe] `apps/server/src/cloud/pinnedRuntime.ts` (source): t3-family server: before pruning an old pinned runtime, lists running pids and reads /proc/<pid>/exe to see if any still runs it; a runtime started inside a traced vp run task would look unused (exe = launcher). App runtime (the t3 server), not a vp run task; not run by round-1 cases — cases: gha:c2-knip-check (lint), gha:c4-typecheck (typecheck), vm:c2-knip-check (lint), vm:c4-typecheck (typecheck)
  - `apps/server/src/cloud/pinnedRuntime.ts:787` /proc+exe: `const executable = yield* fs.readLink(´/proc/${pid}/exe´).pipe(Effect.option);`
- **self** [-] `apps/server/src/persistence/Sqlite.test.ts` (test): /proc/self/fd — cases: gha:c2-knip-check (lint), gha:c4-typecheck (typecheck), vm:c2-knip-check (lint), vm:c4-typecheck (typecheck)
  - `apps/server/src/persistence/Sqlite.test.ts:42` /proc+exe: `NodeFS.readdirSync("/proc/self/fd").flatMap((fd) => {`
  - `apps/server/src/persistence/Sqlite.test.ts:44` /proc+exe: `const target = NodeFS.readlinkSync(´/proc/self/fd/${fd}´);`
- **inside_tree** [pgid] `apps/server/src/provider/CodexProvider.ts` (source): pgrep -g own group — cases: gha:c2-knip-check (lint), gha:c4-typecheck (typecheck), vm:c2-knip-check (lint), vm:c4-typecheck (typecheck)
  - `apps/server/src/provider/CodexProvider.ts:692` pgrep: `"pgrep",`
  - `apps/server/src/provider/CodexProvider.ts:693` pgrep: `ChildProcess.make("pgrep", ["-g", ´${pid}´]),`
- **outside_tree** [exe] `apps/desktop/src/backend/LinuxProcessIdentity.ts` (source): t3-family desktop app: process identity (exe) of pids it tracks, e.g. its backend; app runtime, the backend is started by the app itself (inside its own tree, untraced); not run by round-1 cases — cases: gha:c2-knip-check (lint), gha:c4-typecheck (typecheck), vm:c2-knip-check (lint), vm:c4-typecheck (typecheck)
  - `apps/desktop/src/backend/LinuxProcessIdentity.ts:42` /proc+exe: `return NodeFS.readlinkSync(´/proc/${pid}/exe´);`
- **inside_tree** [cmdline] `apps/desktop/scripts/electron-launcher.test.mjs` (test): test of own launcher — cases: gha:c2-knip-check (lint), vm:c2-knip-check (lint)
  - `apps/desktop/scripts/electron-launcher.test.mjs:162` pkill: `if (command === "pkill" && args.includes("-f")) pattern = args.at(-1);`
  - `apps/desktop/scripts/electron-launcher.test.mjs:254` pgrep: `// oxlint-disable-next-line t3code/no-global-process-runtime -- Native pgrep is unavailable on Windows.`
  - `apps/desktop/scripts/electron-launcher.test.mjs:288` pgrep: `"pgrep",`
- **inside_tree** [ppid+cmdline] `apps/desktop/scripts/dev-electron.mjs` (script): dev script kills own children — cases: gha:c2-knip-check (lint), vm:c2-knip-check (lint)
  - `apps/desktop/scripts/dev-electron.mjs:96` pkill: `NodeChildProcess.spawnSync("pkill", [´-${signal}´, "-P", String(pid)], { stdio: "ignore" });`
  - `apps/desktop/scripts/dev-electron.mjs:106` pkill: `"pkill",`
  - `apps/desktop/scripts/dev-electron.mjs:240` pkill: `NodeChildProcess.spawnSync("pkill", [´-${signal}´, "-P", String(process.pid)], {`
- **inside_tree** [exe] `packages/provider-acp/src/server/AcpSessionRuntime.ts` (source): exe of ACP processes in its own tree — cases: gha:c2-knip-check (lint), gha:c4-typecheck (typecheck), vm:c2-knip-check (lint), vm:c4-typecheck (typecheck)
  - `packages/provider-acp/src/server/AcpSessionRuntime.ts:597` /proc+exe: `executable = NodeFS.readlinkSync(´/proc/${pid}/exe´);`
- also: 2 doc_mention, 5 not_a_lookup (in AGENTS.md, apps/server/src/provider/acp/AcpSessionRuntime.processTree.test.ts, knip.jsonc)
- round-1 cases: vm:c1-ensure-electron `vp run --filter @infinitus/desktop ensure:electron`; vm:c2-knip-check `vp run knip:check`; vm:c3-generate `vp run --filter @infinitus/source-control-github generate --check`; vm:c4-typecheck `vpr typecheck`; vm:c5-build-desktop `vp run build:desktop`; vm:c6-test `vp run --parallel --concurrency-limit 4 --filter '!t3' --filter '!@inf`; gha:c1-ensure-electron `vp run --filter @infinitus/desktop ensure:electron`; gha:c2-knip-check `vp run knip:check`; gha:c3-generate `vp run --filter @infinitus/source-control-github generate --check`; gha:c4-typecheck `vpr typecheck`; gha:c5-build-desktop `vp run build:desktop`; gha:c6-test `vp run --parallel --concurrency-limit 4 --filter '!t3' --filter '!@inf`

### dimaggi-ai/d4research (779a2d6e8ecb)
- round-1 trace evidence: vm:c3-test-ui-regressions: ReadDir /proc, bin:ps; vm:c4-test-ui-regression-guards: ReadDir /proc, bin:ps; gha:c3-test-ui-regressions: ReadDir /proc, bin:ps; gha:c4-test-ui-regression-guards: ReadDir /proc, bin:ps
- **inside_tree** [exe] `packages/provider-acp/src/server/AcpSessionRuntime.ts` (source): exe of ACP processes in its own tree — cases: gha:c2-build (build), gha:c6-typecheck (typecheck), vm:c2-build (build), vm:c6-typecheck (typecheck)
  - `packages/provider-acp/src/server/AcpSessionRuntime.ts:592` /proc+exe: `executable = NodeFS.readlinkSync(´/proc/${pid}/exe´);`
- **remote** [cmdline] `.repos/alchemy-effect/packages/integration-tests/test/Cloudflare/Container/fixtures/native/object.ts` (test): Cloudflare container fixture
  - `.repos/alchemy-effect/packages/integration-tests/test/Cloudflare/Container/fixtures/native/object.ts:142` pgrep: `// ´30[1]´ keeps pgrep from matching this shell's own command line.`
  - `.repos/alchemy-effect/packages/integration-tests/test/Cloudflare/Container/fixtures/native/object.ts:147` pgrep: `"for i in 1 2 3 4 5 6; do pgrep -f 'sleep 30[1]' >/dev/null || exit 0; sleep 0.5; done; pgrep -f 'sleep 30[1]'",`
- **inside_tree** [cmdline] `.repos/effect/packages/effect/test/process/ChildProcessSpawnerTest.ts` (test): vendored effect test
  - `.repos/effect/packages/effect/test/process/ChildProcessSpawnerTest.ts:1132` pkill: `const handle = yield* ChildProcess.make("bash", ["-c", ´pkill -f '${escaped}' || true´])`
- **inside_tree** [cmdline] `apps/desktop/scripts/electron-launcher.test.mjs` (test): test of own launcher
  - `apps/desktop/scripts/electron-launcher.test.mjs:162` pkill: `if (command === "pkill" && args.includes("-f")) pattern = args.at(-1);`
  - `apps/desktop/scripts/electron-launcher.test.mjs:254` pgrep: `// oxlint-disable-next-line t3code/no-global-process-runtime -- Native pgrep is unavailable on Windows.`
  - `apps/desktop/scripts/electron-launcher.test.mjs:288` pgrep: `"pgrep",`
- **inside_tree** [ppid+cmdline] `apps/desktop/scripts/dev-electron.mjs` (script): dev script kills own children
  - `apps/desktop/scripts/dev-electron.mjs:96` pkill: `NodeChildProcess.spawnSync("pkill", [´-${signal}´, "-P", String(pid)], { stdio: "ignore" });`
  - `apps/desktop/scripts/dev-electron.mjs:106` pkill: `"pkill",`
  - `apps/desktop/scripts/dev-electron.mjs:240` pkill: `NodeChildProcess.spawnSync("pkill", [´-${signal}´, "-P", String(process.pid)], {`
- **inside_tree** [pgid] `apps/server/src/provider/CodexProvider.ts` (source): pgrep -g own group — cases: gha:c2-build (build), gha:c6-typecheck (typecheck), vm:c2-build (build), vm:c6-typecheck (typecheck)
  - `apps/server/src/provider/CodexProvider.ts:760` pgrep: `"pgrep",`
  - `apps/server/src/provider/CodexProvider.ts:761` pgrep: `ChildProcess.make("pgrep", ["-g", ´${pid}´]),`
- **self** [-] `apps/server/src/persistence/Sqlite.test.ts` (test): /proc/self/fd — cases: gha:c6-typecheck (typecheck), vm:c6-typecheck (typecheck)
  - `apps/server/src/persistence/Sqlite.test.ts:42` /proc+exe: `NodeFS.readdirSync("/proc/self/fd").flatMap((fd) => {`
  - `apps/server/src/persistence/Sqlite.test.ts:44` /proc+exe: `const target = NodeFS.readlinkSync(´/proc/self/fd/${fd}´);`
- **outside_tree** [exe] `apps/server/src/cloud/pinnedRuntime.ts` (source): t3-family runtime-pruning exe check; app runtime — cases: gha:c4-test-ui-regression-guards (test), gha:c2-build (build), gha:c3-test-ui-regressions (test), gha:c6-typecheck (typecheck), vm:c4-test-ui-regression-guards (test), vm:c2-build (build) …
  - `apps/server/src/cloud/pinnedRuntime.ts:773` /proc+exe: `const executable = yield* fs.readLink(´/proc/${pid}/exe´).pipe(Effect.option);`
- also: 5 not_a_lookup, 3 doc_mention (in AGENTS.md, apps/server/src/provider/acp/AcpSessionRuntime.processTree.test.ts, docs/operations/local-fork-macos-build.md, knip.jsonc)
- round-1 cases: vm:c1-icons-check `vp run icons:check`; vm:c2-build `vp run --filter d4research build`; vm:c3-test-ui-regressions `vp run test:ui-regressions`; vm:c4-test-ui-regression-guards `vp run test:ui-regression-guards`; vm:c5-ensure-electron `vp run --filter @d4research/desktop ensure:electron`; vm:c6-typecheck `vpr typecheck`; gha:c1-icons-check `vp run icons:check`; gha:c2-build `vp run --filter d4research build`; gha:c3-test-ui-regressions `vp run test:ui-regressions`; gha:c4-test-ui-regression-guards `vp run test:ui-regression-guards`; gha:c5-ensure-electron `vp run --filter @d4research/desktop ensure:electron`; gha:c6-typecheck `vpr typecheck`

### dineug/erd-editor (5ac4bef4c034)
- also: 1 doc_mention (in AGENTS.md)
- round-1 cases: vm:c1-build `pnpm exec vp run --filter "@dineug/erd-editor-app..." --filter "vuerd-`; vm:c2-build `pnpm exec vp run --fail-if-no-match --filter @dineug/erd-editor build`; vm:c3-build `pnpm exec vp run --fail-if-no-match --filter @dineug/erd-editor-yjs bu`; vm:c4-build `pnpm exec vp run --fail-if-no-match --filter vuerd-vscode build`; vm:c5-build `pnpm exec vp run --filter @dineug/erd-editor-intellij-webview --fail-i`; vm:c6-test `vp run -r test`; cs:c1-build `pnpm exec vp run --filter "@dineug/erd-editor-app..." --filter "vuerd-`; cs:c2-build `pnpm exec vp run --fail-if-no-match --filter @dineug/erd-editor build`; cs:c3-build `pnpm exec vp run --fail-if-no-match --filter @dineug/erd-editor-yjs bu`; cs:c4-build `pnpm exec vp run --fail-if-no-match --filter vuerd-vscode build`; cs:c5-build `pnpm exec vp run --filter @dineug/erd-editor-intellij-webview --fail-i`; cs:c6-test `vp run -r test`

### dmmulroy/overseer (9810d13bb930)
- **inside_tree** [cmdline] `repos/effect/packages/effect/test/unstable/process/ChildProcessSpawnerTest.ts` (test): vendored effect test
  - `repos/effect/packages/effect/test/unstable/process/ChildProcessSpawnerTest.ts:912` pkill: `const handle = yield* ChildProcess.make("bash", ["-c", ´pkill -f '${escaped}' || true´])`
- round-1 cases: vm:c1-overseer-api-plan-production `vp run @overseer/api#plan:production`; vm:c2-overseer-api-destroy-producti `vp run @overseer/api#destroy:production`; vm:c3-overseer-shared-infrastructur `vp run @overseer/shared-infrastructure#destroy:production`; vm:c4-overseer-shared-infrastructur `vp run @overseer/shared-infrastructure#plan:production`; vm:c5-check `vp run check`; vm:c6-overseer-api-test-e2e-deploye `vp run --no-cache @overseer/api#test:e2e:deployed`; cs:c1-overseer-api-plan-production `vp run @overseer/api#plan:production`; cs:c2-overseer-api-destroy-producti `vp run @overseer/api#destroy:production`; cs:c3-overseer-shared-infrastructur `vp run @overseer/shared-infrastructure#destroy:production`; cs:c4-overseer-shared-infrastructur `vp run @overseer/shared-infrastructure#plan:production`; cs:c5-check `vp run check`; cs:c6-overseer-api-test-e2e-deploye `vp run --no-cache @overseer/api#test:e2e:deployed`

### dr1tch/grove (467abca37cb0)
- also: 2 doc_mention (in docs/handoff-codex.md)
- round-1 cases: vm:c1-grove-landing-build `vp run '@grove/landing#build'`; vm:c2-grove-web-build `vp run '@grove/web#build'`; vm:c3-build `vp run build`; gha:c1-grove-landing-build `vp run '@grove/landing#build'`; gha:c2-grove-web-build `vp run '@grove/web#build'`; gha:c3-build `vp run build`

### eersnington/sideffect (24d2e93d11d6)
- round-1 trace evidence: vm:c1-build: ReadDir /proc, bin:ps; gha:c1-build: ReadDir /proc, bin:ps
- round-1 cases: vm:c1-build `vp run -r build`; vm:c2-sideffect-build `vp run sideffect#build`; vm:c3-test `vp run --filter "./packages/*" test`; gha:c1-build `vp run -r build`; gha:c2-sideffect-build `vp run sideffect#build`; gha:c3-test `vp run --filter "./packages/*" test`

### elecdeer/tsuke (b04ab50db0ae)
- also: 1 doc_mention (in .claude/skills/cloudflare/references/tunnel/gotchas.md)
- round-1 cases: gha:c1-ledger-build-types `vp run "ledger#build:types"`; gha:c2-lint-css `vp run lint:css`; gha:c3-test `vp run -r test`; gha:c4-build `vp run -r build`

### evcc-io/evcc (e206e7201863)
- **outside_tree** [uid] `packaging/scripts/preinstall.sh` (script): package preinstall: pgrep -u evcc user (system service); not a task
  - `packaging/scripts/preinstall.sh:78` pgrep: `process=$(pgrep -u "$EVCC_USER") || true`
  - `packaging/scripts/preinstall.sh:89` pgrep: `echo "Hint: You can list the offending processes using 'pgrep -u $EVCC_USER -a'"`
- round-1 cases: vm:c1-lint-format `vp run lint:format && vp run lint:lint && vp run lint:tsc && vp run li`; vm:c2-lint-lint `vp run lint:format && vp run lint:lint && vp run lint:tsc && vp run li`; vm:c3-lint-tsc `vp run lint:format && vp run lint:lint && vp run lint:tsc && vp run li`; vm:c4-lint-i18n `vp run lint:format && vp run lint:lint && vp run lint:tsc && vp run li`; cs:c1-lint-format `vp run lint:format && vp run lint:lint && vp run lint:tsc && vp run li`; cs:c2-lint-lint `vp run lint:format && vp run lint:lint && vp run lint:tsc && vp run li`; cs:c3-lint-tsc `vp run lint:format && vp run lint:lint && vp run lint:tsc && vp run li`; cs:c4-lint-i18n `vp run lint:format && vp run lint:lint && vp run lint:tsc && vp run li`

### Fausto95/lucent (2fac459d52b3)
- **remote** [-] `scripts/device-check.ts` (script): adb shell pidof
  - `scripts/device-check.ts:692` pidof: `const r = spawnSync("adb", ["shell", "pidof", target.id], { encoding: "utf8" });`
- round-1 cases: vm:c1-build `vp run --filter "./packages/*" build`; vm:c2-lucent-lang-lucent-build `vp run @lucent-lang/lucent#build >&2 && node packages/lucent/bin/lucen`; gha:c1-build `vp run --filter "./packages/*" build`; gha:c2-lucent-lang-lucent-build `vp run @lucent-lang/lucent#build >&2 && node packages/lucent/bin/lucen`

### fguitton/vscode-gedcom (5244259d2d4f)
- round-1 trace evidence: vm:c3-build: pkg:tree-kill; gha:c3-build: pkg:tree-kill
- round-1 cases: vm:c1-grammar `npx vp run grammar`; vm:c2-spec `npx vp run spec`; vm:c3-build `npx vp run build`; gha:c1-grammar `npx vp run grammar`; gha:c2-spec `npx vp run spec`; gha:c3-build `npx vp run build`

### freecorps/freecorpsNFE (fc3a2a4cea92)
- **outside_tree** [exe] `scripts/lib/worktree/exec.mjs` (script): D1-SHAPED: worktree cleanup (stopWorktreeNodeExecutors) scans /proc for Convex's detached Node executors by exe == the worktree's private Node runtime; they outlive `convex dev` and are reparented to init. Misses them only if `convex dev` ran inside a cached (traced) vp run task and the cleanup runs outside vp run; dev servers aren't cached tasks, and no round-1 case reads this file
  - `scripts/lib/worktree/exec.mjs:203` /proc+exe: `if (readlinkSync(´/proc/${pid}/exe´).replace(/ \(deleted\)$/, "") === target)`
- **outside_tree** [exe+cwd] `scripts/lib/worktree/orphans.mjs` (script): D1-SHAPED but robust: reaps processes whose exe OR cwd is inside a deleted worktree; cwd isn't affected by the launcher, so a traced process is still found by cwd; not reached by round-1 cases
  - `scripts/lib/worktree/orphans.mjs:90` /proc+exe: `paths.push(readlinkSync(´/proc/${pid}/${link}´).replace(/ \(deleted\)$/, ""));`
- round-1 cases: gha:c1-ci-boundaries `vp run ci:boundaries`; gha:c2-ci-docs `vp run ci:docs && node scripts/console/console.mjs build`; gha:c3-test-platform `vp run test:platform && vp run test:packages`; gha:c4-test-packages `vp run test:platform && vp run test:packages`

### gannonh/kata-code (9dc3b496ae70)
- **inside_tree** [ppid] `.agents/skills/verify-katacode/SKILL.md` (doc): skill script: pgrep -P
  - `.agents/skills/verify-katacode/SKILL.md:166` pgrep: `Never ´pkill -f´, never ´pgrep | kill´, never kill a pid you found by matching ´katacode´ or the worktree path. This mac`
  - `.agents/skills/verify-katacode/SKILL.md:166` pkill: `Never ´pkill -f´, never ´pgrep | kill´, never kill a pid you found by matching ´katacode´ or the worktree path. This mac`
- **inside_tree** [ppid] `.agents/skills/verify-katacode/bin/lib.sh` (script): skill script: pgrep -P
  - `.agents/skills/verify-katacode/bin/lib.sh:174` pgrep: `kids="$(pgrep -P "$pid" || true)"`
- **inside_tree** [ppid+cmdline] `apps/desktop/scripts/dev-electron.mjs` (script): dev script kills own children — cases: gha:c1-knip-check (lint)
  - `apps/desktop/scripts/dev-electron.mjs:89` pkill: `NodeChildProcess.spawnSync("pkill", [´-${signal}´, "-P", String(pid)], { stdio: "ignore" });`
  - `apps/desktop/scripts/dev-electron.mjs:97` pkill: `NodeChildProcess.spawnSync("pkill", ["-f", "--", ´--katacode-dev-root=${desktopDir}´], {`
  - `apps/desktop/scripts/dev-electron.mjs:229` pkill: `NodeChildProcess.spawnSync("pkill", [´-${signal}´, "-P", String(process.pid)], {`
- **inside_tree** [exe] `apps/server/src/provider/acp/AcpSessionRuntime.ts` (source): exe of ACP processes in its own tree — cases: gha:c2-typecheck (typecheck), gha:c1-knip-check (lint)
  - `apps/server/src/provider/acp/AcpSessionRuntime.ts:597` /proc+exe: `executable = NodeFS.readlinkSync(´/proc/${pid}/exe´);`
- **inside_tree** [cmdline] `apps/server/src/device/sshDeviceScript.test.ts` (test): test: pgrep/pkill -f of the fake binaries it starts — cases: gha:c2-typecheck (typecheck), gha:c1-knip-check (lint)
  - `apps/server/src/device/sshDeviceScript.test.ts:57` pgrep: `const found = await exec("pgrep", ["-f", pattern]).then(`
  - `apps/server/src/device/sshDeviceScript.test.ts:62` pkill: `await exec("pkill", ["-KILL", "-f", pattern]).catch(() => {});`
  - `apps/server/src/device/sshDeviceScript.test.ts:97` pgrep: `const leftover = await exec("pgrep", ["-f", NodePath.join(bin, "first-launch")]).then(`
- also: 9 not_a_lookup (in apps/server/src/provider/acp/AcpSessionRuntime.processTree.test.ts, apps/server/src/terminal/Manager.test.ts, apps/server/src/terminal/Manager.ts, knip.jsonc)
- round-1 cases: gha:c1-knip-check `vp run knip:check`; gha:c2-typecheck `vpr typecheck`; gha:c3-build-desktop `vp run build:desktop`; gha:c4-ensure-electron `vp run --filter @kata-sh/code-desktop ensure:electron`; gha:c5-test `vp run --parallel --concurrency-limit 4 --filter '!@kata-sh/code-cli' `; gha:c6-test `vp run --filter @kata-sh/code-web test`

### garden-co/jazz (b894d4f7092f)
- **self** [-] `crates/jazz-cli/src/heap_profiling/symbols.rs` (source): /proc/self/exe for symbols — cases: gha:c3-lint (lint), gha:c2-format-check (lint)
  - `crates/jazz-cli/src/heap_profiling/symbols.rs:175` /proc+exe: `let symbols = ExecutableSymbols::open(Path::new("/proc/self/exe")).unwrap();`
- **self** [-] `crates/jazz-cli/src/heap_profiling/mod.rs` (source): /proc/self/exe for symbols — cases: gha:c3-lint (lint), gha:c2-format-check (lint)
  - `crates/jazz-cli/src/heap_profiling/mod.rs:115` /proc+exe: `// replaced since; ´/proc/self/exe´ is always the running one.`
  - `crates/jazz-cli/src/heap_profiling/mod.rs:116` /proc+exe: `match ExecutableSymbols::open(Path::new("/proc/self/exe")) {`
- **self** [-] `crates/jazz-cli/src/heap_profiling/pprof.rs` (source): /proc/self/exe for symbols — cases: gha:c3-lint (lint), gha:c2-format-check (lint)
  - `crates/jazz-cli/src/heap_profiling/pprof.rs:352` /proc+exe: `let symbols = ExecutableSymbols::open(Path::new("/proc/self/exe")).unwrap();`
- **remote** [-] `dev/rn-device-acceptance/scripts/android-backtrace.mjs` (script): adb shell pidof on an Android device — cases: gha:c3-lint (lint), gha:c1-format (lint), gha:c2-format-check (lint)
  - `dev/rn-device-acceptance/scripts/android-backtrace.mjs:104` pidof: `pid = run(["shell", "pidof", "dev.jazz.rndeviceacceptance"], 2_000).trim();`
  - `dev/rn-device-acceptance/scripts/android-backtrace.mjs:106` pidof: `// pidof exits 1 when the app is absent; other failures are not proof of exit.`
- **remote** [-] `dev/rn-device-acceptance/scripts/android-postmortem.test.mjs` (test): adb shell pidof on an Android device — cases: gha:c3-lint (lint), gha:c1-format (lint), gha:c2-format-check (lint)
  - `dev/rn-device-acceptance/scripts/android-postmortem.test.mjs:84` pidof: `["shell", "pidof", "dev.jazz.rndeviceacceptance"],`
- **outside_tree** [cmdline] `dev/lanes/lane.sh` (script): pgrep -f "codex exec" + /proc/<pid>/cwd: finds agent processes started outside; by cmdline/cwd, not exe
  - `dev/lanes/lane.sh:28` pgrep: `for p in $(pgrep -f "codex exec" 2>/dev/null || true); do`
  - `dev/lanes/lane.sh:29` /proc+exe: `cwd=$(readlink "/proc/$p/cwd" 2>/dev/null || true)`
- **outside_tree** [cmdline] `.github/workflows/build-jazz-packages.yml` (ci): CI step pkill -f Gradle/Kotlin daemons, pkill -x adb; by cmdline/comm; CI-only — cases: gha:c1-format (lint), gha:c2-format-check (lint)
  - `.github/workflows/build-jazz-packages.yml:1204` pkill: `pkill -f GradleDaemon || true`
  - `.github/workflows/build-jazz-packages.yml:1205` pkill: `pkill -f KotlinCompileDaemon || true`
- **outside_tree** [cmdline] `.github/workflows/rn-device-acceptance.yml` (ci): CI step pkill -f Gradle/Kotlin daemons, pkill -x adb; by cmdline/comm; CI-only — cases: gha:c1-format (lint), gha:c2-format-check (lint)
  - `.github/workflows/rn-device-acceptance.yml:489` pkill: `pkill -f GradleDaemon || true`
  - `.github/workflows/rn-device-acceptance.yml:490` pkill: `pkill -f KotlinCompileDaemon || true`
  - `.github/workflows/rn-device-acceptance.yml:491` pkill: `pkill -x adb || true`
- also: 1 doc_mention (in dev/adopter-gate/README.md)
- round-1 cases: gha:c1-format `vp fmt .`; gha:c2-format-check `vp fmt --check . && cargo fmt --check`; gha:c3-lint `vp lint . && pnpm lint:rust`; gha:c4-test-tooling `node --test dev/gates/test/lint-hook-parity.test.mjs && node --test de`; gha:c5-build-vercel-docs `pnpm --filter docs build`; gha:c6-test-typescript-consumers `node dev/gates/run-ts-consumers.mjs`

### gjermundgaraba/clankersuite (c5072d868a1d)
- **inside_tree** [cmdline] `repos/foldkit/repos/effect/packages/effect/test/process/ChildProcessSpawnerTest.ts` (test): vendored effect test
  - `repos/foldkit/repos/effect/packages/effect/test/process/ChildProcessSpawnerTest.ts:1132` pkill: `const handle = yield* ChildProcess.make("bash", ["-c", ´pkill -f '${escaped}' || true´])`
- round-1 cases: gha:c1-ready `vp run ready`; gha:c2-test `vp check && vp run -r test && vp run -r build`; gha:c3-build `vp check && vp run -r test && vp run -r build`

### go-to-k/cdkd (8b72de38dae2)
- **inside_tree** [ppid] `tests/integration/deploy-force-quit-rollback/verify.sh` (test): pgrep -P of the deploy it started
  - `tests/integration/deploy-force-quit-rollback/verify.sh:247` pgrep: `child="$(pgrep -P "${pid}" | head -n 1)" || return 1`
- also: 109 not_a_lookup (in .claude/hooks/broad-process-kill-gate.sh, .claude/hooks/broad-process-kill-gate.test.sh, .claude/hooks/lib/command-match.sh, .claude/hooks/lib/command-match.test.sh, .claude/hooks/unresolved-target-class.test.sh, .claude/rules/hooks.md, .claude/settings.json, .claude/skills/check/SKILL.md, .claude/s)
- round-1 cases: gha:c1-gen-cfn-schemas-from-zip `vp run gen:cfn-schemas-from-zip 2>&1 \| tee /tmp/refresh.log`; gha:c2-gen-cfn-registry-create-only-p `vp run gen:cfn-registry-create-only-paths 2>&1 \| tee -a /tmp/refresh.`; gha:c3-gen-property-coverage `vp run gen:property-coverage`; gha:c4-format `vp run format`; gha:c5-typecheck-test `vp run typecheck:test`; gha:c6-build `vp run build`

### goat-si/goat (ef346cef7d76)
- **inside_tree** [cmdline] `.repos/effect-smol/packages/effect/test/process/ChildProcessSpawnerTest.ts` (test): vendored effect test — cases: gha:c4-agent-surface-context-budget-c (lint), cs:c4-agent-surface-context-budget-c (lint), vm:c4-agent-surface-context-budget-c (lint)
  - `.repos/effect-smol/packages/effect/test/process/ChildProcessSpawnerTest.ts:907` pkill: `const handle = yield* ChildProcess.make("bash", ["-c", ´pkill -f '${escaped}' || true´])`
- **outside_tree** [exe] `apps/server/src/cloud/pinnedRuntime.ts` (source): t3-family runtime-pruning exe check; app runtime — cases: gha:c5-typecheck (typecheck), gha:c4-agent-surface-context-budget-c (lint), gha:c3-agent-surface-check (lint), cs:c5-typecheck (typecheck), cs:c4-agent-surface-context-budget-c (lint), cs:c3-agent-surface-check (lint) …
  - `apps/server/src/cloud/pinnedRuntime.ts:598` /proc+exe: `const executable = yield* fs.readLink(´/proc/${pid}/exe´).pipe(Effect.option);`
- **inside_tree** [pgid] `apps/server/src/provider/CodexProvider.ts` (source): pgrep -g own group — cases: gha:c5-typecheck (typecheck), gha:c4-agent-surface-context-budget-c (lint), gha:c3-agent-surface-check (lint), cs:c5-typecheck (typecheck), cs:c4-agent-surface-context-budget-c (lint), cs:c3-agent-surface-check (lint) …
  - `apps/server/src/provider/CodexProvider.ts:505` pgrep: `const busy = spawnAndCollect("pgrep", ChildProcess.make("pgrep", ["-g", ´${pid}´])).pipe(`
- **self** [-] `apps/server/src/assets/MediaFile.ts` (source): /proc/self/fd — cases: gha:c5-typecheck (typecheck), gha:c4-agent-surface-context-budget-c (lint), gha:c3-agent-surface-check (lint), cs:c5-typecheck (typecheck), cs:c4-agent-surface-context-budget-c (lint), cs:c3-agent-surface-check (lint) …
  - `apps/server/src/assets/MediaFile.ts:139` /proc+exe: `(await NodeFSP.readlink(´/proc/self/fd/${handle.fd}´)) !== filePath`
- **outside_tree** [exe] `apps/server/src/cua/ComputerUseLeaseProxyCli.ts` (source): computer-use proxy attests the executable of a window's pid (desktop apps started outside); app runtime — cases: gha:c5-typecheck (typecheck), gha:c4-agent-surface-context-budget-c (lint), cs:c5-typecheck (typecheck), cs:c4-agent-surface-context-budget-c (lint), vm:c5-typecheck (typecheck), vm:c4-agent-surface-context-budget-c (lint)
  - `apps/server/src/cua/ComputerUseLeaseProxyCli.ts:313` /proc+exe: `const path = NodeFS.readlinkSync("/proc/" + pid + "/exe");`
- **inside_tree** [ppid] `apps/desktop/scripts/dev-electron.mjs` (script): dev script kills own children — cases: gha:c4-agent-surface-context-budget-c (lint), cs:c4-agent-surface-context-budget-c (lint), vm:c4-agent-surface-context-budget-c (lint)
  - `apps/desktop/scripts/dev-electron.mjs:114` pkill: `NodeChildProcess.spawnSync("pkill", [´-${signal}´, "-P", String(pid)], { stdio: "ignore" });`
  - `apps/desktop/scripts/dev-electron.mjs:220` pkill: `NodeChildProcess.spawnSync("pkill", [´-${signal}´, "-P", String(process.pid)], {`
- **remote** [exe+cwd] `packages/ssh/src/runtimeMaintenanceScripts.ts` (source): shell script run over ssh on a remote host: exe and cwd of pids before deleting a runtime — cases: gha:c5-typecheck (typecheck), gha:c4-agent-surface-context-budget-c (lint), gha:c3-agent-surface-check (lint), cs:c5-typecheck (typecheck), cs:c4-agent-surface-context-budget-c (lint), cs:c3-agent-surface-check (lint) …
  - `packages/ssh/src/runtimeMaintenanceScripts.ts:117` /proc+exe: `if executable="$(readlink "/proc/$pid/exe")" && cwd="$(readlink "/proc/$pid/cwd")"; then`
- **remote** [fd] `packages/ssh/src/launchListenerScripts.ts` (source): remote shell: /proc/<pid>/fd — cases: gha:c5-typecheck (typecheck), gha:c4-agent-surface-context-budget-c (lint), gha:c3-agent-surface-check (lint), cs:c5-typecheck (typecheck), cs:c4-agent-surface-context-budget-c (lint), cs:c3-agent-surface-check (lint) …
  - `packages/ssh/src/launchListenerScripts.ts:79` /proc+exe: `elif [ -d /proc/self/fd ]; then`
  - `packages/ssh/src/launchListenerScripts.ts:81` /proc+exe: `for listen_fd in /proc/"$1"/fd/*; do`
- **inside_tree** [ppid] `packages/ssh/src/remoteDeadline.test.ts` (test): test with stub pgrep and /proc/self/fd — cases: gha:c5-typecheck (typecheck), gha:c4-agent-surface-context-budget-c (lint), cs:c5-typecheck (typecheck), cs:c4-agent-surface-context-budget-c (lint), vm:c5-typecheck (typecheck), vm:c4-agent-surface-context-budget-c (lint)
  - `packages/ssh/src/remoteDeadline.test.ts:355` pgrep: `// Git Bash has no pgrep and a ps without -o. A PID read from a process list can be reused`
  - `packages/ssh/src/remoteDeadline.test.ts:360` pgrep: `pgrep: 'echo "pgrep $*" >> "$GOAT_TEST_DIR/listed"; exit 1',`
  - `packages/ssh/src/remoteDeadline.test.ts:387` pgrep: `name === "pgrep" ||`
  - `packages/ssh/src/remoteDeadline.test.ts:748` /proc+exe: `const script = withRemoteDeadline('readlink /proc/self/fd/3 > "$1/hold"\nexit 7', 60_000);`
  - `packages/ssh/src/remoteDeadline.test.ts:760` /proc+exe: `return NodeFS.readdirSync("/proc/" + pid + "/fd").some((fd) => {`
  - `packages/ssh/src/remoteDeadline.test.ts:762` /proc+exe: `return NodeFS.readlinkSync("/proc/" + pid + "/fd/" + fd) === hold;`
- **inside_tree** [exe] `packages/provider-acp/src/server/posixProcessTree.ts` (source): process-tree walk of its own ACP children — cases: gha:c5-typecheck (typecheck), gha:c4-agent-surface-context-budget-c (lint), gha:c3-agent-surface-check (lint), cs:c5-typecheck (typecheck), cs:c4-agent-surface-context-budget-c (lint), cs:c3-agent-surface-check (lint) …
  - `packages/provider-acp/src/server/posixProcessTree.ts:75` /proc+exe: `executable = NodeFS.readlinkSync(´/proc/${pid}/exe´);`
- **outside_tree** [exe] `packages/shared/src/cuaDriverManifest.ts` (source): computer-use driver manifest matches window pids' exe (desktop apps); app runtime — cases: gha:c5-typecheck (typecheck), gha:c4-agent-surface-context-budget-c (lint), gha:c3-agent-surface-check (lint), cs:c5-typecheck (typecheck), cs:c4-agent-surface-context-budget-c (lint), cs:c3-agent-surface-check (lint) …
  - `packages/shared/src/cuaDriverManifest.ts:189` /proc+exe: `* (/proc/<pid>/exe, session_manifest.rs resource_matches_application). ´names´ are the list_apps`
  - `packages/shared/src/cuaDriverManifest.ts:344` /proc+exe: `const executable = await readlink("/proc/" + pid + "/exe").catch(() => undefined);`
- **inside_tree** [exe] `packages/shared/src/cuaDriverManifest.test.ts` (test): test: realpath /proc/<pid>/exe of the sleep it spawned — cases: gha:c5-typecheck (typecheck), gha:c4-agent-surface-context-budget-c (lint), cs:c5-typecheck (typecheck), cs:c4-agent-surface-context-budget-c (lint), vm:c5-typecheck (typecheck), vm:c4-agent-surface-context-budget-c (lint)
  - `packages/shared/src/cuaDriverManifest.test.ts:589` /proc+exe: `const sleep = await NodeFSP.realpath(´/proc/${pid}/exe´);`
- also: 3 doc_mention, 7 not_a_lookup (in AGENTS.md, apps/server/src/cli/update.pruning.test.ts, apps/server/src/cloud/selfUpdate.pruning.test.ts, apps/server/src/provider/acp/AcpSessionRuntime.processTree.test.ts, devlog/_fin/261011_goat_ci_speedup/010_phase1_test_split.md, knip.jsonc)
- round-1 cases: vm:c1-build `vp run --filter @goat/web build`; vm:c2-ensure-electron `vp run --filter @goat/desktop ensure:electron`; vm:c3-agent-surface-check `vp run agent-surface:check`; vm:c4-agent-surface-context-budget-c `vp run agent-surface:context-budget-check`; vm:c5-typecheck `vpr typecheck`; vm:c6-test `vp run --filter goat-relay test`; cs:c1-build `vp run --filter @goat/web build`; cs:c2-ensure-electron `vp run --filter @goat/desktop ensure:electron`; cs:c3-agent-surface-check `vp run agent-surface:check`; cs:c4-agent-surface-context-budget-c `vp run agent-surface:context-budget-check`; cs:c5-typecheck `vpr typecheck`; cs:c6-test `vp run --filter goat-relay test`; gha:c1-build `vp run --filter @goat/web build`; gha:c2-ensure-electron `vp run --filter @goat/desktop ensure:electron`; gha:c3-agent-surface-check `vp run agent-surface:check`; gha:c4-agent-surface-context-budget-c `vp run agent-surface:context-budget-check`; gha:c5-typecheck `vpr typecheck`; gha:c6-test `vp run --filter goat-relay test`

### halo-dev/halo (ea3de627753c)
- round-1 trace evidence: vm:c1-api-client-gen: pkg:tree-kill
- also: 1 doc_mention (in .codex/skills/verify/references/e2e-playbook.md)
- round-1 cases: vm:c1-api-client-gen `vp run api-client:gen`; vm:c2-build-packages `vp run build:packages`; vm:c3-app-build `vp run app:build`; vm:c4-app-test-unit `vp run app:test:unit`; vm:c5-app-typecheck `vp run app:typecheck`; vm:c6-app-lint `vp run app:lint`; cs:c1-api-client-gen `vp run api-client:gen`; cs:c2-build-packages `vp run build:packages`; cs:c3-app-build `vp run app:build`; cs:c4-app-test-unit `vp run app:test:unit`; cs:c5-app-typecheck `vp run app:typecheck`; cs:c6-app-lint `vp run app:lint`

### heyq02/heyq02 (94c718f2076f)
- round-1 trace evidence: gha:c4-heyq02-site-cbuild: ReadDir /proc, bin:ps; gha:c6-build: ReadDir /proc, bin:ps
- round-1 cases: gha:c1-ccheck `vp run ccheck`; gha:c2-heyq02-site-cvalidate-content `vp run @heyq02/site#cvalidate-content`; gha:c3-heyq02-site-cprepare-content `vp run @heyq02/site#cprepare-content`; gha:c4-heyq02-site-cbuild `vp run @heyq02/site#cbuild`; gha:c5-heyq02-site-crefresh-profile `vp run @heyq02/site#crefresh-profile`; gha:c6-build `vp run -r build`

### hypervel/components (736b4eb92f77)
- **outside_tree** [comm] `.oss-scanner/Dockerfile` (source): container: pgrep -x redis-server (system daemon)
  - `.oss-scanner/Dockerfile:30` pgrep: `'pgrep -x redis-server >/dev/null || redis-server --daemonize yes --dir /tmp' \`
- **outside_tree** [cmdline] `src/horizon/src/ProcessInspector.php` (source): PHP Horizon: pgrep -f horizon (daemon processes) + pgrep -P; app runtime
  - `src/horizon/src/ProcessInspector.php:30` pgrep: `$this->exec->run('pgrep -f [h]orizon'),`
  - `src/horizon/src/ProcessInspector.php:31` pgrep: `$this->exec->run('pgrep -f horizon:purge')`
  - `src/horizon/src/ProcessInspector.php:52` pgrep: `$processes = $processes->merge($this->exec->run('pgrep -P ' . (string) $process));`
- **self** [-] `tests/Foundation/ComposerScriptsTest.php` (test): /proc/self/exe
  - `tests/Foundation/ComposerScriptsTest.php:97` /proc+exe: `$path = '/proc/self/exe';`
- also: 4 not_a_lookup, 1 doc_mention (in docs/plans/2026-09-20-2100-swoole-table-lifecycle.md, tests/Integration/Horizon/Feature/ProcessInspectorTest.php)
- round-1 cases: gha:c1-hypervel-wayfinder-test-cache `vp run @hypervel/wayfinder#test:cached`; gha:c2-hypervel-wayfinder-typecheck `vp run @hypervel/wayfinder#typecheck`; gha:c3-build `vp run --filter @hypervel/horizon --filter @hypervel/telescope --filte`; gha:c4-minify-mcp `vp run --filter @hypervel/horizon --filter @hypervel/telescope --filte`; gha:c5-hypervel-horizon-build `vp run @hypervel/horizon#build`; gha:c6-hypervel-telescope-build `vp run @hypervel/telescope#build`

### ItsWendell/palot (d716301b816b)
- round-1 trace evidence: gha:c2-test: ReadDir /proc
- **inside_tree** [exe] `apps/desktop/scripts/linux-install-lifecycle.test.ts` (test): test (c2-test, the real B4 case): mocked readlink plus a real child it spawns; fixed by #1113 (A7) — cases: gha:c1-build (build), gha:c5-typecheck (typecheck), gha:c6-package (other), gha:c2-test (test), gha:c4-build-renderer-compiler-annota (build), gha:c3-build-renderer-compiler (build)
  - `apps/desktop/scripts/linux-install-lifecycle.test.ts:67` /proc+exe: `if (args[0] === ´/proc/${target.child.pid}/exe´) {`
  - `apps/desktop/scripts/linux-install-lifecycle.test.ts:73` /proc+exe: `if (args[0] === ´/proc/${target.child.pid}/cmdline´) return "sleep\0" + "0.1\0";`
- **outside_tree** [exe] `apps/desktop/scripts/linux-install-lifecycle.ts` (script): install-lifecycle script scans /proc for running instances of the installed app by exe path; in real use the app runs outside any vp run task, so a traced app would be missed only if it was started by vp run and the script runs untraced; c2-test exercises it on its own children (inside, fixed) — cases: gha:c1-build (build), gha:c5-typecheck (typecheck), gha:c6-package (other), gha:c2-test (test), gha:c4-build-renderer-compiler-annota (build), gha:c3-build-renderer-compiler (build)
  - `apps/desktop/scripts/linux-install-lifecycle.ts:13` /proc+exe: `const executable = (await readlink(´/proc/${pid}/exe´)).replace(/ \(deleted\)$/, "");`
  - `apps/desktop/scripts/linux-install-lifecycle.ts:15` /proc+exe: `const args = (await readFile(´/proc/${pid}/cmdline´, "utf8")).split("\0");`
  - `apps/desktop/scripts/linux-install-lifecycle.ts:21` /proc+exe: `// A forked child can exec another binary between the two /proc reads.`
  - `apps/desktop/scripts/linux-install-lifecycle.ts:23` /proc+exe: `const currentExecutable = (await readlink(´/proc/${pid}/exe´)).replace(`
- round-1 cases: gha:c1-build `vp run --filter @palot/desktop build`; gha:c2-test `vp run --filter @palot/desktop test`; gha:c3-build-renderer-compiler `vp run --filter @palot/desktop build:renderer:compiler`; gha:c4-build-renderer-compiler-annota `vp run --filter @palot/desktop build:renderer:compiler:annotation`; gha:c5-typecheck `vp run --filter @palot/desktop typecheck`; gha:c6-package `vp run --filter @palot/desktop package`

### jacobragsdale/basis-ui (aaa5977c08ef)
- **inside_tree** [exe] `packages/parallax/tests/perf/processes.ts` (test): perf test: exe/cgroup of its own browser descendant
  - `packages/parallax/tests/perf/processes.ts:97` /proc+exe: `const executable = readlinkSync(´/proc/${String(pid)}/exe´);`
  - `packages/parallax/tests/perf/processes.ts:99` /proc+exe: `const cgroup = readOrNull(´/proc/${String(pid)}/cgroup´)?.trim() ?? "";`
- round-1 cases: gha:c1-basis-ui-build `vp run @basis/ui#build`; gha:c2-basis-parallax-bench `vp run @basis/parallax#bench --modes plain --rounds 1 --budgets nightl`; gha:c3-basis-ui-test `vp run @basis/ui#test`; gha:c4-basis-gallery-test `vp run @basis/gallery#test`; gha:c5-basis-gallery-test-node `vp run @basis/gallery#test-node`; gha:c6-basis-gallery-build `vp run @basis/gallery#build`

### joelbqz/writer-computer (79b744c17b31)
- also: 1 not_a_lookup (in apps/desktop/e2e/README.md)
- round-1 cases: gha:c1-test `vp fmt && vp lint && vp run test -r && vp run build -r`; gha:c2-build `vp fmt && vp lint && vp run test -r && vp run build -r`

### JPSAUD501/j3-bots (ea309153467d)
- round-1 trace evidence: gha:c5-scripted: ReadDir /proc, bin:ps
- round-1 cases: gha:c1-typecheck `vp run typecheck`; gha:c2-lint `vp run lint`; gha:c3-fmt-check `vp run fmt:check`; gha:c4-test `vp run test`; gha:c5-scripted `vp run --filter @j3-bots/server scripted`; gha:c6-build `vp run --filter @j3-bots/web build`

### junyudev/nodex (ee17249cef14)
- **inside_tree** [exe] `packages/agent-runtime/vendor/provider-acp/src/server/AcpSessionRuntime.ts` (vendored): vendored ACP runtime: exe of processes in its own tree
  - `packages/agent-runtime/vendor/provider-acp/src/server/AcpSessionRuntime.ts:627` /proc+exe: `executable = NodeFS.readlinkSync(´/proc/${pid}/exe´);`
- **outside_tree** [comm] `scripts/install-local-macos.ts` (script): macOS: pgrep -x Nodex (installed app); macOS-only
  - `scripts/install-local-macos.ts:186` pgrep: `const result = spawnSync("/usr/bin/pgrep", ["-x", "Nodex"], {`
- **remote** [cmdline] `src/main/platform/node/CodexSshSession.ts` (source): pkill over ssh on the remote host
  - `src/main/platform/node/CodexSshSession.ts:69` pkill: `return ´if [ "\${CODEX_SSH_SKIP_APP_SERVER_BOOT:-}" = "true" ]; then exit 0; fi; (umask 077; mkdir -p -- ${root} && (pki`
- also: 1 not_a_lookup (in scripts/tooling/linux-browser-resources.test.ts)
- round-1 cases: vm:c1-build-landing `vp run build:landing`; vm:c2-agent-skills-generate `vp run agent-skills:generate`; vm:c3-agent-skills-smoke `vp run agent-skills:smoke`; vm:c4-build-resources-prepare `vp run build-resources:prepare && tsx scripts/testing/run-tests.ts str`; vm:c5-test `vp run test && vp run test:stress`; vm:c6-core-fmt `vp run verify:static && vp run core:fmt && vp run core:clippy && vp ru`; cs:c1-build-landing `vp run build:landing`; cs:c2-agent-skills-generate `vp run agent-skills:generate`; cs:c3-agent-skills-smoke `vp run agent-skills:smoke`; cs:c4-build-resources-prepare `vp run build-resources:prepare && tsx scripts/testing/run-tests.ts str`; cs:c5-test `vp run test && vp run test:stress`; cs:c6-core-fmt `vp run verify:static && vp run core:fmt && vp run core:clippy && vp ru`; gha:c1-build-landing `vp run build:landing`; gha:c2-agent-skills-generate `vp run agent-skills:generate`; gha:c3-agent-skills-smoke `vp run agent-skills:smoke`; gha:c4-build-resources-prepare `vp run build-resources:prepare && tsx scripts/testing/run-tests.ts str`; gha:c5-test `vp run test && vp run test:stress`; gha:c6-core-fmt `vp run verify:static && vp run core:fmt && vp run core:clippy && vp ru`

### k0chiii/Refine-demo (9c4abc27de25)
- **outside_tree** [cmdline] `docs/stack-pr-screenshots/e098/capture.mjs` (source): screenshot script: fuser -k 4173 + pkill -f 'vp preview.*4173' kills a preview server from an earlier run; by cmdline — cases: gha:c1-verify-static (other)
  - `docs/stack-pr-screenshots/e098/capture.mjs:118` pkill: `execSync("pkill -9 -f 'vp preview.*4173' 2>/dev/null || true", {`
- **inside_tree** [ppid] `scripts/dev.mjs` (script): pgrep -P walk of own children — cases: gha:c1-verify-static (other)
  - `scripts/dev.mjs:315` pgrep: `output = execFileSync("pgrep", ["-P", String(current)], { encoding: "utf8" });`
- also: 1 doc_mention (in docs/CLOUDFLARE_BACKEND.md)
- round-1 cases: gha:c1-verify-static `vp run verify-static`; gha:c2-verify-types `vp run -r verify-types`; gha:c3-build `vp run -r build`; gha:c4-mf100-convex-codegen `vp run @mf100/convex#codegen`

### kenn-io/forge (c5d336c85920)
- **inside_tree** [ppid] `internal/server/fleetapi/fleet_tmux_monitor_polling_test.go` (source): Go server: ps/pgrep -P of tmux pane processes it started (and tests listing tools)
  - `internal/server/fleetapi/fleet_tmux_monitor_polling_test.go:93` pgrep: `for _, tool := range []string{"ps", "pgrep"} {`
- **inside_tree** [ppid] `internal/server/fleetapi/fleet_tmux_monitor.go` (source): Go server: ps/pgrep -P of tmux pane processes it started (and tests listing tools)
  - `internal/server/fleetapi/fleet_tmux_monitor.go:322` pgrep: `// The pane listing plus a ps and pgrep per process generation can add up`
  - `internal/server/fleetapi/fleet_tmux_monitor.go:396` pgrep: `// generation costs one ps for the known pids and one pgrep for their children;`
  - `internal/server/fleetapi/fleet_tmux_monitor.go:419` pgrep: `"pgrep", "-P", list)`
  - `internal/server/fleetapi/fleet_tmux_monitor.go:438` pgrep: `// fleetProcessProbeOutput runs one ps or pgrep query through the process`
- **inside_tree** [ppid] `internal/server/fleetapi/fleet_monitor_review_test.go` (source): Go server: ps/pgrep -P of tmux pane processes it started (and tests listing tools)
  - `internal/server/fleetapi/fleet_monitor_review_test.go:197` pgrep: `for _, tool := range []string{"ps", "pgrep", "sh"} {`
- **remote** [comm] `scripts/reboot-sim.sh` (script): in_box (container/VM) pkill/pgrep -x kenn-forge
  - `scripts/reboot-sim.sh:82` pkill: `in_box pkill -TERM -x kenn-forge`
  - `scripts/reboot-sim.sh:83` pgrep: `wait_for "daemon exit" '! in_box pgrep -x kenn-forge >/dev/null'`
  - `scripts/reboot-sim.sh:96` pkill: `in_box pkill -TERM -x kenn-forge || true`
  - `scripts/reboot-sim.sh:103` pkill: `in_box pkill -TERM -f '^/bin/sh .*(kenn-forge-tmux-pane|fake-agent)' || true`
  - `scripts/reboot-sim.sh:105` pkill: `in_box pkill -TERM -x kenn-forge || true`
  - `scripts/reboot-sim.sh:111` pkill: `in_box pkill -TERM -f '^/bin/sh /usr/local/bin/fake-agent' || true`
  - … 1 more
- also: 1 doc_mention (in context/fleet-architecture.md)
- round-1 cases: vm:c1-check `./node_modules/.bin/vp run -w check`; cs:c1-check `./node_modules/.bin/vp run -w check`

### KOU050223/animeishi (b182dd63b5a6)
- **outside_tree** [cmdline] `.agents/skills/cloudflare/references/tunnel/gotchas.md` (doc): agent skill scripts: pkill/pgrep -f emulator/qemu/expo started by earlier runs; by cmdline
  - `.agents/skills/cloudflare/references/tunnel/gotchas.md:64` pkill: `pkill cloudflared`
- **outside_tree** [cmdline] `.agents/skills/expo-skill-eval/SKILL.md` (doc): agent skill scripts: pkill/pgrep -f emulator/qemu/expo started by earlier runs; by cmdline
  - `.agents/skills/expo-skill-eval/SKILL.md:213` pkill: `Each ´snapshot-<platform>.sh´ **frees its Metro port on startup** (kills any stale process left on it by a crashed prior`
- **outside_tree** [cmdline] `.agents/skills/expo-skill-eval/scripts/snapshot-android.sh` (script): agent skill scripts: pkill/pgrep -f emulator/qemu/expo started by earlier runs; by cmdline
  - `.agents/skills/expo-skill-eval/scripts/snapshot-android.sh:93` pkill: `# reset the adb server to drop the stale "offline" entry. pkill is broad (all`
  - `.agents/skills/expo-skill-eval/scripts/snapshot-android.sh:96` pkill: `pkill -9 -f qemu-system-aarch64 2>/dev/null || true`
  - `.agents/skills/expo-skill-eval/scripts/snapshot-android.sh:113` pkill: `pkill -9 -f qemu-system-aarch64 2>/dev/null || true`
  - `.agents/skills/expo-skill-eval/scripts/snapshot-android.sh:141` pgrep: `EMULATOR_PID="$(pgrep -f "emulator.*-avd $AVD" | head -1)"`
  - `.agents/skills/expo-skill-eval/scripts/snapshot-android.sh:154` pgrep: `EMULATOR_PID="$(pgrep -f qemu-system-aarch64 | head -1)"`
- **outside_tree** [cmdline] `.agents/skills/expo-skill-eval/scripts/snapshot-web.sh` (script): agent skill scripts: pkill/pgrep -f emulator/qemu/expo started by earlier runs; by cmdline
  - `.agents/skills/expo-skill-eval/scripts/snapshot-web.sh:32` pkill: `pkill -f "expo start --port $PORT" 2>/dev/null`
- **outside_tree** [cmdline] `apps/mobile/scripts/e2e-ios.sh` (script): macOS iOS e2e: pgrep -f xcodebuild; macOS-only — cases: gha:c1-test (test)
  - `apps/mobile/scripts/e2e-ios.sh:907` pgrep: `pgrep -f "xcodebuild test-without-building.*$UDID" \`
- round-1 cases: gha:c1-test `vp run test`; gha:c2-typecheck `vp run typecheck`; gha:c3-lint `vp run lint`; gha:c4-animeishi-api-contract-check `vp run @animeishi/api-contract#check`; gha:c5-knip `vp run knip`; gha:c6-fmt-check `vp run fmt:check`

### Lingwcy/eta (df04cf0b6135)
- **inside_tree** [cmdline] `.repos/effect-smol/packages/effect/test/unstable/process/ChildProcessSpawnerTest.ts` (test): vendored effect-smol test kills the children it spawned with pkill -f
  - `.repos/effect-smol/packages/effect/test/unstable/process/ChildProcessSpawnerTest.ts:974` pkill: `´pkill -f '${escaped}' || true´,`
- round-1 cases: gha:c1-eta-agent-build `vp run --no-cache @eta/agent#build`; gha:c2-eta-computer-use-build `vp run --no-cache @eta/computer-use#build`; gha:c3-eta-core-build `vp run --no-cache @eta/core#build`; gha:c4-eta-bot-test `vp run @eta/bot#test`; gha:c5-eta-bot-verify-package `vp run @eta/bot#verify-package`; gha:c6-eta-computer-use-typecheck `vp run @eta/computer-use#typecheck`

### ltruchot/seed-pixi-typescript (6af3599d7ee1)
- also: 2 doc_mention (in .claude/skills/vp/references/traps.md, AGENTS.md)
- round-1 cases: gha:c1-ready `vp run ready`; gha:c2-ready `vp check && vp run -r ready`

### mangowm/mangowm.github.io (fa710d40c780)
- also: 3 doc_mention (in apps/docs/content/(git)/bindings/mouse-gestures.md, apps/docs/content/v0.19.2/bindings/mouse-gestures.md, apps/docs/content/v0.19.3/bindings/mouse-gestures.md)
- round-1 cases: vm:c1-ready `vp run ready`; vm:c2-previews-generate `vp run --filter docs previews:generate`; vm:c3-showcase-generate `vp check && vp test && vp run --filter site showcase:generate && vp ru`; vm:c4-build `vp check && vp test && vp run --filter site showcase:generate && vp ru`; gha:c1-ready `vp run ready`; gha:c2-previews-generate `vp run --filter docs previews:generate`; gha:c3-showcase-generate `vp check && vp test && vp run --filter site showcase:generate && vp ru`; gha:c4-build `vp check && vp test && vp run --filter site showcase:generate && vp ru`

### marimo-team/marimohub (ef5e0dd133e3)
- round-1 trace evidence: vm:c2-test: ReadDir /proc, bin:ps; gha:c2-test: ReadDir /proc, bin:ps
- also: 1 not_a_lookup (in packages/compute-modal/src/index.test.ts)
- round-1 cases: vm:c1-test-root `vp run --verbose test:root --configLoader=runner --pool=threads --no-f`; vm:c2-test `vp run --filter '@marimo-hub/*' --filter '!@marimo-hub/web' --concurre`; vm:c3-test `vp run --filter @marimo-hub/web --verbose test --configLoader=runner -`; vm:c4-typecheck `vp run -r typecheck`; vm:c5-build `vp run -r build`; vm:c6-audit-prod `vp run audit:prod`; cs:c1-test-root `vp run --verbose test:root --configLoader=runner --pool=threads --no-f`; cs:c2-test `vp run --filter '@marimo-hub/*' --filter '!@marimo-hub/web' --concurre`; cs:c3-test `vp run --filter @marimo-hub/web --verbose test --configLoader=runner -`; cs:c4-typecheck `vp run -r typecheck`; cs:c5-build `vp run -r build`; cs:c6-audit-prod `vp run audit:prod`; gha:c1-test-root `vp run --verbose test:root --configLoader=runner --pool=threads --no-f`; gha:c2-test `vp run --filter '@marimo-hub/*' --filter '!@marimo-hub/web' --concurre`; gha:c3-test `vp run --filter @marimo-hub/web --verbose test --configLoader=runner -`; gha:c4-typecheck `vp run -r typecheck`; gha:c5-build `vp run -r build`; gha:c6-audit-prod `vp run audit:prod`

### Mr-Dark-debug/Moonfold (5f076301e420)
- **inside_tree** [cmdline] `.repos/effect/packages/effect/test/process/ChildProcessSpawnerTest.ts` (test): vendored effect test
  - `.repos/effect/packages/effect/test/process/ChildProcessSpawnerTest.ts:1132` pkill: `const handle = yield* ChildProcess.make("bash", ["-c", ´pkill -f '${escaped}' || true´])`
- **remote** [cmdline] `.repos/alchemy-effect/packages/integration-tests/test/Cloudflare/Container/fixtures/native/object.ts` (test): Cloudflare container fixture
  - `.repos/alchemy-effect/packages/integration-tests/test/Cloudflare/Container/fixtures/native/object.ts:142` pgrep: `// ´30[1]´ keeps pgrep from matching this shell's own command line.`
  - `.repos/alchemy-effect/packages/integration-tests/test/Cloudflare/Container/fixtures/native/object.ts:147` pgrep: `"for i in 1 2 3 4 5 6; do pgrep -f 'sleep 30[1]' >/dev/null || exit 0; sleep 0.5; done; pgrep -f 'sleep 30[1]'",`
- **outside_tree** [exe] `apps/server/src/cloud/pinnedRuntime.ts` (source): t3-family runtime-pruning exe check; app runtime — cases: gha:c3-typecheck (typecheck), gha:c2-knip-check (lint), vm:c3-typecheck (typecheck), vm:c2-knip-check (lint)
  - `apps/server/src/cloud/pinnedRuntime.ts:521` /proc+exe: `const executable = yield* fs.readLink(´/proc/${pid}/exe´).pipe(Effect.option);`
- **self** [-] `apps/server/src/persistence/Sqlite.test.ts` (test): /proc/self/fd — cases: gha:c3-typecheck (typecheck), gha:c2-knip-check (lint), vm:c3-typecheck (typecheck), vm:c2-knip-check (lint)
  - `apps/server/src/persistence/Sqlite.test.ts:106` /proc+exe: `NodeFS.readdirSync("/proc/self/fd").flatMap((fd) => {`
  - `apps/server/src/persistence/Sqlite.test.ts:108` /proc+exe: `const target = NodeFS.readlinkSync(´/proc/self/fd/${fd}´);`
- **inside_tree** [cmdline] `apps/desktop/scripts/electron-launcher.test.mjs` (test): test of own launcher — cases: gha:c2-knip-check (lint), vm:c2-knip-check (lint)
  - `apps/desktop/scripts/electron-launcher.test.mjs:131` pkill: `if (command === "pkill" && args.includes("-f")) pattern = args.at(-1);`
  - `apps/desktop/scripts/electron-launcher.test.mjs:155` pgrep: `// oxlint-disable-next-line moonfold/no-global-process-runtime -- Native pgrep is unavailable on Windows.`
  - `apps/desktop/scripts/electron-launcher.test.mjs:189` pgrep: `"pgrep",`
- **inside_tree** [ppid+cmdline] `apps/desktop/scripts/dev-electron.mjs` (script): dev script kills own children — cases: gha:c2-knip-check (lint), vm:c2-knip-check (lint)
  - `apps/desktop/scripts/dev-electron.mjs:89` pkill: `NodeChildProcess.spawnSync("pkill", [´-${signal}´, "-P", String(pid)], { stdio: "ignore" });`
  - `apps/desktop/scripts/dev-electron.mjs:99` pkill: `"pkill",`
  - `apps/desktop/scripts/dev-electron.mjs:233` pkill: `NodeChildProcess.spawnSync("pkill", [´-${signal}´, "-P", String(process.pid)], {`
- **inside_tree** [exe] `packages/provider-acp/src/server/AcpSessionRuntime.ts` (source): exe of ACP processes in its own tree — cases: gha:c3-typecheck (typecheck), gha:c2-knip-check (lint), vm:c3-typecheck (typecheck), vm:c2-knip-check (lint)
  - `packages/provider-acp/src/server/AcpSessionRuntime.ts:576` /proc+exe: `executable = NodeFS.readlinkSync(´/proc/${pid}/exe´);`
- also: 2 doc_mention, 5 not_a_lookup (in AGENTS.md, apps/server/src/provider/acp/AcpSessionRuntime.processTree.test.ts, knip.jsonc)
- round-1 cases: vm:c1-ensure-electron `vp run --filter @moonfold/desktop ensure:electron`; vm:c2-knip-check `vp run knip:check`; vm:c3-typecheck `vpr typecheck`; vm:c4-build-desktop `vp run build:desktop`; vm:c5-test `vp run --parallel --concurrency-limit 4 --filter '!moonfold' --filter `; vm:c6-test `vp run --filter @moonfold/web test`; gha:c1-ensure-electron `vp run --filter @moonfold/desktop ensure:electron`; gha:c2-knip-check `vp run knip:check`; gha:c3-typecheck `vpr typecheck`; gha:c4-build-desktop `vp run build:desktop`; gha:c5-test `vp run --parallel --concurrency-limit 4 --filter '!moonfold' --filter `; gha:c6-test `vp run --filter @moonfold/web test`

### mubeda/BibCode (b85871770bf3)
- **inside_tree** [cmdline] `.repos/effect-smol/packages/effect/test/process/ChildProcessSpawnerTest.ts` (test): vendored effect test
  - `.repos/effect-smol/packages/effect/test/process/ChildProcessSpawnerTest.ts:907` pkill: `const handle = yield* ChildProcess.make("bash", ["-c", ´pkill -f '${escaped}' || true´])`
- **inside_tree** [-] `apps/server/src/production/mcp_tools_tests/clone.rs` (source): Windows/Cygwin /proc/<child>/exename of its own child
  - `apps/server/src/production/mcp_tools_tests/clone.rs:262` /proc+exe: `case \"$(cat /proc/$child/exename 2>/dev/null)\" in *sleep|*sleep.exe) break;; esac; \`
- **self** [-] `apps/server/src/diagnostics/profiler/crash.rs` (source): /proc/self/exe
  - `apps/server/src/diagnostics/profiler/crash.rs:824` /proc+exe: `None if cfg!(target_os = "linux") => PathBuf::from("/proc/self/exe"),`
- **inside_tree** [cmdline] `apps/server/src/provider_usage/antigravity.rs` (source): test: pgrep -f <fixture path> it spawned
  - `apps/server/src/provider_usage/antigravity.rs:1366` pgrep: `let running = std::process::Command::new("pgrep")`
  - `apps/server/src/provider_usage/antigravity.rs:1370` pgrep: `.expect("pgrep");`
- **inside_tree** [exe] `apps/desktop/src-tauri/src/webview_exit.rs` (source): Tauri app: scans /proc for its own running children (is_running_child) by exe file name (WebKit helpers); app runtime
  - `apps/desktop/src-tauri/src/webview_exit.rs:147` /proc+exe: `let exe = std::fs::read_link(format!("/proc/{pid}/exe")).ok()?;`
  - `apps/desktop/src-tauri/src/webview_exit.rs:414` /proc+exe: `// has switched the executable ´/proc/<pid>/exe´ names. A byte it echoes back proves`
- **outside_tree** [exe] `apps/desktop/src-tauri/src/backend/ui_process_observer/linux.rs` (source): Tauri app observes other UI processes by exe; app runtime
  - `apps/desktop/src-tauri/src/backend/ui_process_observer/linux.rs:16` /proc+exe: `let executable = std::fs::read_link(format!("/proc/{pid}/exe")).map_err(|_| ())?;`
- **inside_tree** [cmdline] `apps/desktop/e2e/support/app-lifecycle.ts` (test): e2e: pgrep -f -x <app binary path> for the app it launched (cmdline)
  - `apps/desktop/e2e/support/app-lifecycle.ts:114` pgrep: `return NodeChildProcess.execFileSync("pgrep", ["-f", "-x", appBinaryPath], {`
  - `apps/desktop/e2e/support/app-lifecycle.ts:122` pgrep: `// pgrep exits 1 when nothing matches.`
- **inside_tree** [cmdline] `scripts/seeded-desktop-upgrade-smoke.ts` (script): smoke script/test: pkill command description for the app it launched
  - `scripts/seeded-desktop-upgrade-smoke.ts:1895` pkill: `command: "pkill",`
- **inside_tree** [cmdline] `scripts/seeded-desktop-upgrade-smoke.test.ts` (test): smoke script/test: pkill command description for the app it launched
  - `scripts/seeded-desktop-upgrade-smoke.test.ts:2014` pkill: `command: "pkill",`
  - `scripts/seeded-desktop-upgrade-smoke.test.ts:2018` pkill: `command: "pkill",`
- also: 1 not_a_lookup, 49 doc_mention (in apps/server/src/diagnostics/profiler/os_records/linux.rs, docs/architecture/measurements/linux-webkitgtk-resource-attribution-20260811.md, docs/plans/2026-10-09-profiler-research-notes/crash_capture_and_symbols.md, docs/plans/2026-10-09-profiler-research-notes/os_crash_facilities.md, docs/skills/bib)
- round-1 cases: gha:c1-check-markdown-links `vp run check:markdown-links`; gha:c2-typecheck `vpr typecheck`; gha:c3-test `vp run -r --concurrency-limit 1 test`; gha:c4-build `vp run --filter @bibcode/web build`; gha:c5-test `vp run --filter @bibcode/desktop test`; gha:c6-test-ui-build `vp run --filter @bibcode/desktop test:ui:build`

### nkzw-tech/fate (2e7cacabb82e)
- **inside_tree** [title] `packages/create-fate/templates/fate/graphql/server/src/index.tsx` (source): dev server sets its own process.title (terminal title); nobody looks it up
  - `packages/create-fate/templates/fate/graphql/server/src/index.tsx:40` process.title=: `process.title = title;`
- **inside_tree** [title] `example/server-graphql/src/index.tsx` (source): dev server sets its own process.title (terminal title); nobody looks it up
  - `example/server-graphql/src/index.tsx:40` process.title=: `process.title = title;`
- round-1 cases: vm:c1-build-all `vp run build:all && vp run build:docs`; vm:c2-build-docs `vp run build:all && vp run build:docs`; vm:c3-build-api-docs `vp install && vp run dev:setup && vp run build:all && vp run build:api`; vm:c4-copy-package-docs `vp install && vp run dev:setup && vp run build:all && vp run build:api`; vm:c5-prisma `vp run --filter '@nkzw/fate-server' prisma`; cs:c1-build-all `vp run build:all && vp run build:docs`; cs:c2-build-docs `vp run build:all && vp run build:docs`; cs:c3-build-api-docs `vp install && vp run dev:setup && vp run build:all && vp run build:api`; cs:c4-copy-package-docs `vp install && vp run dev:setup && vp run build:all && vp run build:api`; cs:c5-prisma `vp run --filter '@nkzw/fate-server' prisma`

### nulab/bee (d0d6bf18c23c)
- transitive (lockfile): find-process@2.1.1
- round-1 cases: gha:c1-build `vp run -r build`; gha:c2-generate-skill-check `vp run --filter @nulab/bee generate:skill:check`; gha:c3-build `vp run --filter @repo/docs build`; gha:c4-build `vp run --filter @nulab/bee build`

### onmax/comark-ui (5d5382cdb6fb)
- round-1 trace evidence: vm:c1-packages-build: pkg:tree-kill; gha:c1-packages-build: pkg:tree-kill
- round-1 cases: vm:c1-packages-build `vp run packages:build`; gha:c1-packages-build `vp run packages:build`

### pdfme/pdfme (edb3663dbe07)
- **inside_tree** [ppid] `.cursor/skills/verify-playground/SKILL.md` (doc): skill script: pgrep -P descendants of the playground it started
  - `.cursor/skills/verify-playground/SKILL.md:125` pgrep: `Each pid file stores ´pid=´ and ´lstart=´ (´LC_ALL=C ps -o lstart=´). Cleanup signals a process only when that pid is st`
  - `.cursor/skills/verify-playground/SKILL.md:125` killall: `Each pid file stores ´pid=´ and ´lstart=´ (´LC_ALL=C ps -o lstart=´). Cleanup signals a process only when that pid is st`
  - `.cursor/skills/verify-playground/SKILL.md:125` pkill: `Each pid file stores ´pid=´ and ´lstart=´ (´LC_ALL=C ps -o lstart=´). Cleanup signals a process only when that pid is st`
  - `.cursor/skills/verify-playground/SKILL.md:125` /proc+exe: `Each pid file stores ´pid=´ and ´lstart=´ (´LC_ALL=C ps -o lstart=´). Cleanup signals a process only when that pid is st`
- **inside_tree** [ppid] `.cursor/skills/verify-playground/scripts/lib.sh` (script): skill script: pgrep -P descendants of the playground it started
  - `.cursor/skills/verify-playground/scripts/lib.sh:4` pgrep: `# Uses bash 3.2 features only, and ps/pgrep/lsof so it works on macOS and Linux.`
  - `.cursor/skills/verify-playground/scripts/lib.sh:107` pgrep: `if command -v pgrep >/dev/null 2>&1; then`
  - `.cursor/skills/verify-playground/scripts/lib.sh:108` pgrep: `pgrep -P "$parent" 2>/dev/null || true`
- round-1 cases: vm:c1-lint `./node_modules/.bin/vp run --filter '@pdfme/*' lint`; vm:c2-fmt `vp run --filter '@pdfme/*' fmt && npm --prefix playground run fmt && n`; vm:c3-test `vp run --filter '@pdfme/*' test`; vm:c4-test `vp run --filter '@pdfme/*' --filter '!@pdfme/cli' test`; cs:c1-lint `./node_modules/.bin/vp run --filter '@pdfme/*' lint`; cs:c2-fmt `vp run --filter '@pdfme/*' fmt && npm --prefix playground run fmt && n`; cs:c3-test `vp run --filter '@pdfme/*' test`; cs:c4-test `vp run --filter '@pdfme/*' --filter '!@pdfme/cli' test`

### Phauks/magna-carta (59a37e901ce9)
- also: 1 doc_mention (in containers/recovery/wordlists/ncsc-100k.txt)
- round-1 cases: gha:c1-typecheck `node tooling/tsconfig-refs/index.mjs --check && pnpm --filter @magna-c`; gha:c2-rust-check `node tooling/tsconfig-refs/index.mjs --check && pnpm --filter @magna-c`

### Phoenixmatrix/timelines (1cb2c6fb659a)
- **outside_tree** [exe+cwd+maps] `tools/agent/browsers.ts` (script): agent tool scans /proc for browser processes by exe/cwd/maps (browsers started outside); untraced targets keep their real exe; maps also name the program
  - `tools/agent/browsers.ts:204` /proc+exe: `const target = await readlink(join("/proc", entry, link)).catch(() => undefined);`
  - `tools/agent/browsers.ts:207` /proc+exe: `const maps = await readText(join("/proc", entry, "maps"));`
- **self** [-] `tools/agent/remote-sync.test.ts` (test): /proc/self/fd
  - `tools/agent/remote-sync.test.ts:355` /proc+exe: `for (const descriptor of await readdir("/proc/self/fd")) {`
  - `tools/agent/remote-sync.test.ts:356` /proc+exe: `const target = await readlink(´/proc/self/fd/${descriptor}´).catch(`
  - `tools/agent/remote-sync.test.ts:486` /proc+exe: `for (const descriptor of await readdir("/proc/self/fd")) {`
  - `tools/agent/remote-sync.test.ts:487` /proc+exe: `const target = await readlink(´/proc/self/fd/${descriptor}´).catch(`
- also: 1 not_a_lookup (in packages/formats/src/rpm/fixtures/createrepo-other.xml)
- round-1 cases: vm:c1-website-semantic-smoke `vp run website#semantic-smoke`; gha:c1-website-semantic-smoke `vp run website#semantic-smoke`

### pingdotgg/t3code (7d13649477b8)
- **inside_tree** [cmdline] `.repos/effect/packages/effect/test/process/ChildProcessSpawnerTest.ts` (test): vendored effect test kills own children
  - `.repos/effect/packages/effect/test/process/ChildProcessSpawnerTest.ts:1132` pkill: `const handle = yield* ChildProcess.make("bash", ["-c", ´pkill -f '${escaped}' || true´])`
- **remote** [cmdline] `.repos/alchemy-effect/packages/integration-tests/test/Cloudflare/Container/fixtures/native/object.ts` (test): Cloudflare container fixture
  - `.repos/alchemy-effect/packages/integration-tests/test/Cloudflare/Container/fixtures/native/object.ts:142` pgrep: `// ´30[1]´ keeps pgrep from matching this shell's own command line.`
  - `.repos/alchemy-effect/packages/integration-tests/test/Cloudflare/Container/fixtures/native/object.ts:147` pgrep: `"for i in 1 2 3 4 5 6; do pgrep -f 'sleep 30[1]' >/dev/null || exit 0; sleep 0.5; done; pgrep -f 'sleep 30[1]'",`
- **outside_tree** [exe] `apps/server/src/cloud/pinnedRuntime.ts` (source): t3-family server: before pruning an old pinned runtime, lists running pids and reads /proc/<pid>/exe to see if any still runs it; a runtime started inside a traced vp run task would look unused (exe = launcher). App runtime (the t3 server), not a vp run task; not run by round-1 cases — cases: cs:c2-knip-check (lint), cs:c4-typecheck (typecheck), vm:c2-knip-check (lint), vm:c4-typecheck (typecheck)
  - `apps/server/src/cloud/pinnedRuntime.ts:787` /proc+exe: `const executable = yield* fs.readLink(´/proc/${pid}/exe´).pipe(Effect.option);`
- **self** [-] `apps/server/src/persistence/Sqlite.test.ts` (test): /proc/self/fd — cases: cs:c2-knip-check (lint), cs:c4-typecheck (typecheck), vm:c2-knip-check (lint), vm:c4-typecheck (typecheck)
  - `apps/server/src/persistence/Sqlite.test.ts:42` /proc+exe: `NodeFS.readdirSync("/proc/self/fd").flatMap((fd) => {`
  - `apps/server/src/persistence/Sqlite.test.ts:44` /proc+exe: `const target = NodeFS.readlinkSync(´/proc/self/fd/${fd}´);`
- **inside_tree** [pgid] `apps/server/src/provider/CodexProvider.ts` (source): pgrep -g own group — cases: cs:c2-knip-check (lint), cs:c4-typecheck (typecheck), vm:c2-knip-check (lint), vm:c4-typecheck (typecheck)
  - `apps/server/src/provider/CodexProvider.ts:694` pgrep: `"pgrep",`
  - `apps/server/src/provider/CodexProvider.ts:695` pgrep: `ChildProcess.make("pgrep", ["-g", ´${pid}´]),`
- **outside_tree** [exe] `apps/desktop/src/backend/LinuxProcessIdentity.ts` (source): t3-family desktop app: process identity (exe) of pids it tracks, e.g. its backend; app runtime, the backend is started by the app itself (inside its own tree, untraced); not run by round-1 cases — cases: cs:c2-knip-check (lint), cs:c4-typecheck (typecheck), vm:c2-knip-check (lint), vm:c4-typecheck (typecheck)
  - `apps/desktop/src/backend/LinuxProcessIdentity.ts:42` /proc+exe: `return NodeFS.readlinkSync(´/proc/${pid}/exe´);`
- **inside_tree** [cmdline] `apps/desktop/scripts/electron-launcher.test.mjs` (test): test of own launcher — cases: cs:c2-knip-check (lint), vm:c2-knip-check (lint)
  - `apps/desktop/scripts/electron-launcher.test.mjs:162` pkill: `if (command === "pkill" && args.includes("-f")) pattern = args.at(-1);`
  - `apps/desktop/scripts/electron-launcher.test.mjs:254` pgrep: `// oxlint-disable-next-line t3code/no-global-process-runtime -- Native pgrep is unavailable on Windows.`
  - `apps/desktop/scripts/electron-launcher.test.mjs:288` pgrep: `"pgrep",`
- **inside_tree** [ppid+cmdline] `apps/desktop/scripts/dev-electron.mjs` (script): dev script kills own children — cases: cs:c2-knip-check (lint), vm:c2-knip-check (lint)
  - `apps/desktop/scripts/dev-electron.mjs:96` pkill: `NodeChildProcess.spawnSync("pkill", [´-${signal}´, "-P", String(pid)], { stdio: "ignore" });`
  - `apps/desktop/scripts/dev-electron.mjs:106` pkill: `"pkill",`
  - `apps/desktop/scripts/dev-electron.mjs:240` pkill: `NodeChildProcess.spawnSync("pkill", [´-${signal}´, "-P", String(process.pid)], {`
- **inside_tree** [exe] `packages/provider-acp/src/server/AcpSessionRuntime.ts` (source): exe of ACP processes in its own tree — cases: cs:c2-knip-check (lint), cs:c4-typecheck (typecheck), vm:c2-knip-check (lint), vm:c4-typecheck (typecheck)
  - `packages/provider-acp/src/server/AcpSessionRuntime.ts:596` /proc+exe: `executable = NodeFS.readlinkSync(´/proc/${pid}/exe´);`
- also: 2 doc_mention, 5 not_a_lookup (in AGENTS.md, apps/server/src/provider/acp/AcpSessionRuntime.processTree.test.ts, knip.jsonc)
- round-1 cases: vm:c1-ensure-electron `vp run --filter @t3tools/desktop ensure:electron`; vm:c2-knip-check `vp run knip:check`; vm:c3-generate `vp run --filter @t3tools/source-control-github generate --check`; vm:c4-typecheck `vpr typecheck`; vm:c5-build-desktop `vp run build:desktop`; vm:c6-test `vp run --parallel --concurrency-limit 4 --filter '!t3' --filter '!@t3t`; cs:c1-ensure-electron `vp run --filter @t3tools/desktop ensure:electron`; cs:c2-knip-check `vp run knip:check`; cs:c3-generate `vp run --filter @t3tools/source-control-github generate --check`; cs:c4-typecheck `vpr typecheck`; cs:c5-build-desktop `vp run build:desktop`; cs:c6-test `vp run --parallel --concurrency-limit 4 --filter '!t3' --filter '!@t3t`; cs:c1-ensure-electron `vp run --filter @t3tools/desktop ensure:electron`; cs:c2-knip-check `vp run knip:check`; cs:c3-generate `vp run --filter @t3tools/source-control-github generate --check`; cs:c4-typecheck `vpr typecheck`; cs:c5-build-desktop `vp run build:desktop`; cs:c6-test `vp run --parallel --concurrency-limit 4 --filter '!t3' --filter '!@t3t`

### pkishorez/monorepo (1df7ac7f3013)
- also: 2 doc_mention (in .claude/specs/connect.md, apps/connect/docs/dev.md)
- round-1 cases: gha:c1-build `vp run -r build`; gha:c2-test `vp run -r test`; gha:c3-stories `vp run -r stories`

### PluxelJS/pluxel (bca0610a58e2)
- **remote** [-] `projects/host-expo/scripts/check-android.py` (script): adb shell pidof
  - `projects/host-expo/scripts/check-android.py:118` pidof: `initial_pid = adb("shell", "pidof", PACKAGE)`
  - `projects/host-expo/scripts/check-android.py:132` pidof: `installed_pid = adb("shell", "pidof", PACKAGE)`
  - `projects/host-expo/scripts/check-android.py:138` pidof: `cold_pid = adb("shell", "pidof", PACKAGE)`
  - `projects/host-expo/scripts/check-android.py:141` pidof: `removed_pid = adb("shell", "pidof", PACKAGE)`
- round-1 cases: vm:c1-pluxel-internal-plugin-market `vp run @pluxel-internal/plugin-market#check-tests`; vm:c2-pluxel-internal-plugin-market `vp run @pluxel-internal/plugin-market#sandbox:verify`; vm:c3-tegami `vp run tegami ci`; vm:c4-workspace-build `vp run workspace:build`; vm:c5-workspace-test `vp run workspace:test`; vm:c6-workspace-typecheck `vp run workspace:typecheck`; gha:c1-pluxel-internal-plugin-market `vp run @pluxel-internal/plugin-market#check-tests`; gha:c2-pluxel-internal-plugin-market `vp run @pluxel-internal/plugin-market#sandbox:verify`; gha:c3-tegami `vp run tegami ci`; gha:c4-workspace-build `vp run workspace:build`; gha:c5-workspace-test `vp run workspace:test`; gha:c6-workspace-typecheck `vp run workspace:typecheck`

### pondorasti/pondorasti (08e4578dab44)
- **outside_tree** [comm] `packages/cli/src/tools/dock.ts` (script): macOS: killall Dock (system process); macOS-only — cases: gha:c2-build (build), cs:c2-build (build), vm:c2-build (build)
  - `packages/cli/src/tools/dock.ts:10` killall: `Bun.spawnSync(["killall", "Dock"])`
- **outside_tree** [comm] `zold/raycast/add-spacer-to-dock.sh` (script): macOS: killall Dock (system process); macOS-only
  - `zold/raycast/add-spacer-to-dock.sh:18` killall: `killall Dock`
- round-1 cases: vm:c1-test `vp check && vp run -r --cache test && vp run -r --cache build`; vm:c2-build `vp check && vp run -r --cache test && vp run -r --cache build`; cs:c1-test `vp check && vp run -r --cache test && vp run -r --cache build`; cs:c2-build `vp check && vp run -r --cache test && vp run -r --cache build`; gha:c1-test `vp check && vp run -r --cache test && vp run -r --cache build`; gha:c2-build `vp check && vp run -r --cache test && vp run -r --cache build`

### qntx/wallet (f9f6a00fda6f)
- **remote** [-] `apps/harness/scripts/card-surfaces-run.ts` (script): adb shell pidof — cases: gha:c5-test (test)
  - `apps/harness/scripts/card-surfaces-run.ts:130` pidof: `pid = sh(adb, ["shell", "pidof", "org.qntx.wallet.harness"]).trim();`
- **inside_tree** [cmdline] `packages/wallet-engine/tests/lido-fork.test.ts` (test): test cleanup: pkill -f anvil/validator it spawned (after child.kill); by cmdline — cases: gha:c4-typecheck (typecheck), gha:c5-test (test)
  - `packages/wallet-engine/tests/lido-fork.test.ts:150` pkill: `spawnSync("pkill", ["-f", ´anvil.*--port.*${PORT}´]);`
- **inside_tree** [cmdline] `packages/wallet-engine/tests/zerox-fork.test.ts` (test): test cleanup: pkill -f anvil/validator it spawned (after child.kill); by cmdline — cases: gha:c4-typecheck (typecheck), gha:c5-test (test)
  - `packages/wallet-engine/tests/zerox-fork.test.ts:314` pkill: `spawnSync("pkill", ["-f", ´anvil.*--port.*${ANVIL_PORT}´]);`
- **inside_tree** [cmdline] `packages/wallet-engine/tests/solana-e2e.test.ts` (test): test cleanup: pkill -f anvil/validator it spawned (after child.kill); by cmdline — cases: gha:c4-typecheck (typecheck), gha:c5-test (test)
  - `packages/wallet-engine/tests/solana-e2e.test.ts:372` pkill: `spawnSync("pkill", ["-f", VALIDATOR]);`
  - `packages/wallet-engine/tests/solana-e2e.test.ts:785` pkill: `spawnSync("pkill", ["-f", VALIDATOR]);`
  - `packages/wallet-engine/tests/solana-e2e.test.ts:890` pkill: `spawnSync("pkill", ["-f", VALIDATOR]);`
- round-1 cases: gha:c1-qntx-wallet-build `bunx vp run @qntx/wallet#build`; gha:c2-qntx-wallet-engine-build `bunx vp run @qntx/wallet-engine#build`; gha:c3-qntx-wallet-chains-build `bunx vp run @qntx/wallet-chains#build && bunx vp run @qntx/wallet-engi`; gha:c4-typecheck `vp run @qntx/wallet-engine#build && vp run @qntx/playground#build && v`; gha:c5-test `vp run @qntx/wallet-engine#build && vp run @qntx/playground#build && v`; gha:c6-qntx-wallet-check-pkg `bun scripts/check-links.ts && vp run @qntx/wallet#check:pkg && vp run `

### raylee-ai/lancer (78307bfdaf80)
- **outside_tree** [exe] `apps/server/src/cloud/pinnedRuntime.ts` (source): t3-family runtime-pruning exe check (see pingdotgg/t3code); app runtime — cases: cs:c4-typecheck (typecheck), vm:c4-typecheck (typecheck)
  - `apps/server/src/cloud/pinnedRuntime.ts:535` /proc+exe: `const executable = yield* fs.readLink(´/proc/${pid}/exe´).pipe(Effect.option);`
- **self** [-] `apps/server/src/persistence/Sqlite.test.ts` (test): /proc/self/fd — cases: cs:c4-typecheck (typecheck), vm:c4-typecheck (typecheck)
  - `apps/server/src/persistence/Sqlite.test.ts:106` /proc+exe: `NodeFS.readdirSync("/proc/self/fd").flatMap((fd) => {`
  - `apps/server/src/persistence/Sqlite.test.ts:108` /proc+exe: `const target = NodeFS.readlinkSync(´/proc/self/fd/${fd}´);`
- **inside_tree** [cmdline] `apps/desktop/scripts/electron-launcher.test.mjs` (test): test of own launcher
  - `apps/desktop/scripts/electron-launcher.test.mjs:131` pkill: `if (command === "pkill" && args.includes("-f")) pattern = args.at(-1);`
  - `apps/desktop/scripts/electron-launcher.test.mjs:155` pgrep: `// oxlint-disable-next-line lancer/no-global-process-runtime -- Native pgrep is unavailable on Windows.`
  - `apps/desktop/scripts/electron-launcher.test.mjs:189` pgrep: `"pgrep",`
- **inside_tree** [ppid+cmdline] `apps/desktop/scripts/dev-electron.mjs` (script): dev script kills own children
  - `apps/desktop/scripts/dev-electron.mjs:89` pkill: `NodeChildProcess.spawnSync("pkill", [´-${signal}´, "-P", String(pid)], { stdio: "ignore" });`
  - `apps/desktop/scripts/dev-electron.mjs:99` pkill: `"pkill",`
  - `apps/desktop/scripts/dev-electron.mjs:233` pkill: `NodeChildProcess.spawnSync("pkill", [´-${signal}´, "-P", String(process.pid)], {`
- **inside_tree** [exe] `packages/provider-acp/src/server/AcpSessionRuntime.ts` (source): exe of ACP processes in its own tree — cases: cs:c4-typecheck (typecheck), vm:c4-typecheck (typecheck)
  - `packages/provider-acp/src/server/AcpSessionRuntime.ts:577` /proc+exe: `executable = NodeFS.readlinkSync(´/proc/${pid}/exe´);`
- also: 5 not_a_lookup (in apps/server/src/provider/acp/AcpSessionRuntime.processTree.test.ts, knip.jsonc)
- round-1 cases: vm:c1-ensure-electron `vp run --filter @lancer/desktop ensure:electron`; vm:c2-knip-check `vp run knip:check`; vm:c3-generate `vp run --filter @lancer/source-control-github generate --check`; vm:c4-typecheck `vpr typecheck`; vm:c5-build-desktop `vp run build:desktop`; vm:c6-test `vp run --filter @lancer/web test`; cs:c1-ensure-electron `vp run --filter @lancer/desktop ensure:electron`; cs:c2-knip-check `vp run knip:check`; cs:c3-generate `vp run --filter @lancer/source-control-github generate --check`; cs:c4-typecheck `vpr typecheck`; cs:c5-build-desktop `vp run build:desktop`; cs:c6-test `vp run --filter @lancer/web test`

### remoodle/heresy (f99b950a4738)
- round-1 trace evidence: gha:c1-check: pkg:pidtree; gha:c3-test: pkg:pidtree; gha:c4-build: pkg:pidtree; gha:c6-type-check: pkg:pidtree
- round-1 cases: gha:c1-check `vp run check`; gha:c2-lint `vp fmt && vp run lint && vp run -r test && vp run -r build`; gha:c3-test `vp fmt && vp run lint && vp run -r test && vp run -r build`; gha:c4-build `vp fmt && vp run lint && vp run -r test && vp run -r build`; gha:c5-heresy-telegram-bot-paraglide `vp run @heresy/telegram-bot#paraglide:compile`; gha:c6-type-check `vp run -r type-check`

### samebase/samebase (8c8b75aa5ec8)
- round-1 trace evidence: vm:c3-check-workspace-ci: pkg:tree-kill; vm:c4-check: pkg:tree-kill; vm:c6-ci-workspace: pkg:tree-kill; gha:c3-check-workspace-ci: pkg:tree-kill; gha:c4-check: pkg:tree-kill; gha:c6-ci-workspace: pkg:tree-kill
- **inside_tree** [cmdline] `packages/onboarding-video-tools/index.ts` (source): pkill -f Chrome with its own temp profile dir; by cmdline — cases: gha:c6-ci-workspace (other), gha:c4-check (lint), gha:c3-check-workspace-ci (lint), vm:c6-ci-workspace (other), vm:c4-check (lint), vm:c3-check-workspace-ci (lint)
  - `packages/onboarding-video-tools/index.ts:628` pkill: `await runCommand("pkill", ["-f", profilePattern], REPO_ROOT);`
- also: 1 doc_mention (in skills/mac-app-control/SKILL.md)
- round-1 cases: vm:c1-build-app `vp run --filter samebase build:app`; vm:c2-build-ci `vp run --filter samebase build:ci`; vm:c3-check-workspace-ci `vp run check:workspace:ci && pnpm run check:root`; vm:c4-check `pnpm run check:plugin && vp run --fail-if-no-match --filter @samebase/`; vm:c5-typecheck-cached `vp run --filter samebase check && vp run --filter workspace-layout-v2-`; vm:c6-ci-workspace `vp run ci:workspace`; gha:c1-build-app `vp run --filter samebase build:app`; gha:c2-build-ci `vp run --filter samebase build:ci`; gha:c3-check-workspace-ci `vp run check:workspace:ci && pnpm run check:root`; gha:c4-check `pnpm run check:plugin && vp run --fail-if-no-match --filter @samebase/`; gha:c5-typecheck-cached `vp run --filter samebase check && vp run --filter workspace-layout-v2-`; gha:c6-ci-workspace `vp run ci:workspace`

### ScoreSaber/encore (8d052e2a4ae6)
- **outside_tree** [exe] `apps/main/src/modules/stores/main/steam-client.ts` (source): desktop app reads /proc/<steam.pid>/exe of the running Steam client (started outside); target untraced so exe is real; app runtime, not run by round-1 build cases — cases: gha:c1-build (build), gha:c2-encore-daemon-build (build), gha:c3-encore-mobile-build (build), vm:c1-build (build), vm:c2-encore-daemon-build (build), vm:c3-encore-mobile-build (build)
  - `apps/main/src/modules/stores/main/steam-client.ts:63` /proc+exe: `const client = Result.isOk(pid) ? await Result.tryPromise(() => readlink(´/proc/${pid.value.trim()}/exe´)) : null;`
- **remote** [-] `apps/main/src/lib/android/adb.ts` (source): adb shell pidof — cases: gha:c1-build (build), gha:c2-encore-daemon-build (build), gha:c3-encore-mobile-build (build), vm:c1-build (build), vm:c2-encore-daemon-build (build), vm:c3-encore-mobile-build (build)
  - `apps/main/src/lib/android/adb.ts:356` pidof: `return Result.map(await shell(serial, ´pidof ${quoteShellArg(packageId)} || true´), (output) => /\d/.test(output));`
- round-1 cases: vm:c1-build `vp run build`; vm:c2-encore-daemon-build `vp run @encore/daemon#build`; vm:c3-encore-mobile-build `vp run @encore/mobile#build`; gha:c1-build `vp run build`; gha:c2-encore-daemon-build `vp run @encore/daemon#build`; gha:c3-encore-mobile-build `vp run @encore/mobile#build`

### Sdju/projector (2507350f236c)
- **inside_tree** [cwd] `packages/core/modules/os/modules/linux/processes.ts` (source): reads /proc/<pid>/cwd of its own terminal's foreground process; cwd unaffected — cases: gha:c4-build-app (build), gha:c5-architecture (other)
  - `packages/core/modules/os/modules/linux/processes.ts:63` /proc+exe: `return await readlink(´/proc/${foreground > 0 ? foreground : pid}/cwd´);`
  - `packages/core/modules/os/modules/linux/processes.ts:66` /proc+exe: `return await readlink(´/proc/${pid}/cwd´);`
- **inside_tree** [cwd] `docs/performance.md` (doc): reads /proc/<pid>/cwd of its own terminal's foreground process; cwd unaffected
  - `docs/performance.md:58` pgrep: `- Не используйте ´pkill -f´/´pgrep -f´ с именем скрипта в той же оболочке: совпадёт и она сама.`
  - `docs/performance.md:58` pkill: `- Не используйте ´pkill -f´/´pgrep -f´ с именем скрипта в той же оболочке: совпадёт и она сама.`
- round-1 cases: vm:c1-check `vp run check`; vm:c2-build-distribution `vp run build:distribution`; vm:c3-build-prepare `vp run build:prepare && vp run --cache build:app`; vm:c4-build-app `vp run build:prepare && vp run --cache build:app`; vm:c5-architecture `vp run --cache architecture && vp run gtk:types && vp run --cache type`; vm:c6-gtk-types `vp run --cache architecture && vp run gtk:types && vp run --cache type`; gha:c1-check `vp run check`; gha:c2-build-distribution `vp run build:distribution`; gha:c3-build-prepare `vp run build:prepare && vp run --cache build:app`; gha:c4-build-app `vp run build:prepare && vp run --cache build:app`; gha:c5-architecture `vp run --cache architecture && vp run gtk:types && vp run --cache type`; gha:c6-gtk-types `vp run --cache architecture && vp run gtk:types && vp run --cache type`

### sergiodxa/monorepo (a02e72f0baab)
- also: 2 doc_mention (in .agents/skills/cloudflare/references/tunnel/gotchas.md, docs/adr/r3-uptime/AUTONOMOUS-SESSION-DECISIONS.md)
- round-1 cases: vm:c1-check-all `vp run check:all`; gha:c1-check-all `vp run check:all`

### skygenesisenterprise/astron-collection (a603b78ad4a8)
- **outside_tree** [cmdline] `apps/astron/server/queues/queueSetup.ts` (source): server: pkill -2 -f "docker build"/"docker compose"; by cmdline; app runtime
  - `apps/astron/server/queues/queueSetup.ts:180` pkill: `const command = ´pkill -2 -f "docker build"´;`
  - `apps/astron/server/queues/queueSetup.ts:188` pkill: `const command = ´pkill -2 -f "docker compose"´;`
- round-1 cases: gha:c1-build `pnpm -r run build`; gha:c2-build-app `pnpm --filter=@astron-collection/app run build`; gha:c3-test `pnpm --filter=@astron-collection/app run test`; gha:c4-check-bots `node scripts/check-bots.mjs`; gha:c5-typecheck `pnpm -r run typecheck`; gha:c6-docs-generate `node scripts/docs/cli.mjs generate`

### supabitapp/supaterm (caa5789b33c2)
- **self** [-] `apps/server/src/persistence/Sqlite.test.ts` (test): /proc/self/fd
  - `apps/server/src/persistence/Sqlite.test.ts:53` /proc+exe: `NodeFS.readdirSync("/proc/self/fd").flatMap((fd) => {`
  - `apps/server/src/persistence/Sqlite.test.ts:55` /proc+exe: `const target = NodeFS.readlinkSync(´/proc/self/fd/${fd}´);`
- **inside_tree** [pgid] `apps/server/src/provider/CodexProvider.ts` (source): pgrep -g own group
  - `apps/server/src/provider/CodexProvider.ts:684` pgrep: `"pgrep",`
  - `apps/server/src/provider/CodexProvider.ts:685` pgrep: `ChildProcess.make("pgrep", ["-g", ´${pid}´]),`
- **outside_tree** [exe] `apps/server/src/service/pinnedRuntime.ts` (source): t3-family runtime-pruning exe check; app runtime
  - `apps/server/src/service/pinnedRuntime.ts:801` /proc+exe: `const executable = yield* fs.readLink(´/proc/${pid}/exe´).pipe(Effect.option);`
- **outside_tree** [exe] `apps/desktop/src/backend/LinuxProcessIdentity.ts` (source): t3-family desktop identity check; app runtime
  - `apps/desktop/src/backend/LinuxProcessIdentity.ts:42` /proc+exe: `return NodeFS.readlinkSync(´/proc/${pid}/exe´);`
- **inside_tree** [exe] `packages/provider-acp/src/server/AcpSessionRuntime.ts` (source): exe of ACP processes in its own tree
  - `packages/provider-acp/src/server/AcpSessionRuntime.ts:607` /proc+exe: `executable = NodeFS.readlinkSync(´/proc/${pid}/exe´);`
- also: 2 doc_mention, 5 not_a_lookup (in AGENTS.md, apps/server/src/provider/acp/AcpSessionRuntime.processTree.test.ts, knip.jsonc)
- round-1 cases: vm:c1-ensure-electron `vp run --filter @supaterm/desktop ensure:electron`; vm:c2-knip-check `vp run knip:check`; vm:c3-generate `vp run --filter @supaterm/source-control-github generate --check`; vm:c4-build-desktop `vp run build:desktop`; vm:c5-typecheck `vp run typecheck`; vm:c6-test `vp run --parallel --concurrency-limit 4 --filter '!supaterm' --filter `; gha:c1-ensure-electron `vp run --filter @supaterm/desktop ensure:electron`; gha:c2-knip-check `vp run knip:check`; gha:c3-generate `vp run --filter @supaterm/source-control-github generate --check`; gha:c4-build-desktop `vp run build:desktop`; gha:c5-typecheck `vp run typecheck`; gha:c6-test `vp run --parallel --concurrency-limit 4 --filter '!supaterm' --filter `

### syumai/void-docs-ja-unofficial (39812a3849b8)
- **inside_tree** [ppid] `test/integration-helpers.ts` (test): test helper: pgrep -P of the server it spawned — cases: gha:c3-check (lint), gha:c5-build (build), gha:c4-build-core (build), gha:c1-build-all (build), gha:c6-typecheck (typecheck)
  - `test/integration-helpers.ts:368` pgrep: `// parent dies its children are reparented to init and pgrep -P won't`
  - `test/integration-helpers.ts:372` pgrep: `childPids = execSync(´pgrep -P ${pid}´, { encoding: 'utf8' })`
  - `test/integration-helpers.ts:378` pgrep: `// pgrep exits 1 when no children are found`
- also: 1 not_a_lookup (in platform/packages/api/container/build-agent.mjs)
- round-1 cases: gha:c1-build-all `vp run build:all`; gha:c2-build-docs `vp run build:docs`; gha:c3-check `vp run check`; gha:c4-build-core `vp run build:core`; gha:c5-build `vp run build`; gha:c6-typecheck `vp run --filter './**' --filter '!./playground-local/**' --parallel --`

### ted-too/relayit (cd49daf12216)
- also: 2 doc_mention (in AGENTS.md)
- round-1 cases: gha:c1-knip `vp run knip`; gha:c2-typecheck `vp run typecheck`; gha:c3-build `vp run build`; gha:c4-test `vp run test`; gha:c5-build `vp run --filter './apps/*' build`; gha:c6-typecheck `vp run -r typecheck`

### tedix-hq/tedix (5d0695945d1e)
- **outside_tree** [comm] `apps/desktop/src/main.ts` (source): macOS-only (darwin guard): pgrep -n -x -u Dock — cases: gha:c3-type-check (typecheck), vm:c3-type-check (typecheck)
  - `apps/desktop/src/main.ts:2210` pgrep: `await run("/usr/bin/pgrep", [`
- **outside_tree** [cmdline] `apps/desktop/src/status.ts` (source): desktop app: pgrep -f --machine-tools-only (finds a helper possibly started elsewhere); by cmdline — cases: gha:c3-type-check (typecheck), vm:c3-type-check (typecheck)
  - `apps/desktop/src/status.ts:149` pgrep: `(await run("pgrep", ["-f", "--", "--machine-tools-only"])).ok,`
- **outside_tree** [cmdline] `scripts/cleanup-dev.sh` (script): dev cleanup: pgrep -f pattern of dev processes from earlier runs; by cmdline
  - `scripts/cleanup-dev.sh:10` pgrep: `for pid in $(pgrep -f "$pattern" 2>/dev/null || true); do`
- round-1 cases: vm:c1-build `vp run -r build`; vm:c2-test-ci `vp run -r --concurrency-limit 1 test:ci`; vm:c3-type-check `vp run -r --concurrency-limit 4 type-check`; gha:c1-build `vp run -r build`; gha:c2-test-ci `vp run -r --concurrency-limit 1 test:ci`; gha:c3-type-check `vp run -r --concurrency-limit 4 type-check`

### theogmiguel/houston (028fea51efc6)
- **outside_tree** [exe] `apps/server/src/cloud/pinnedRuntime.ts` (source): t3-family runtime-pruning exe check; app runtime — cases: gha:c2-build (build), gha:c4-build (build), vm:c2-build (build), vm:c4-build (build)
  - `apps/server/src/cloud/pinnedRuntime.ts:500` /proc+exe: `const executable = yield* fs.readLink(´/proc/${pid}/exe´).pipe(Effect.option);`
- **self** [-] `apps/server/src/persistence/Sqlite.test.ts` (test): /proc/self/fd
  - `apps/server/src/persistence/Sqlite.test.ts:110` /proc+exe: `NodeFS.readdirSync("/proc/self/fd").flatMap((fd) => {`
  - `apps/server/src/persistence/Sqlite.test.ts:112` /proc+exe: `const target = NodeFS.readlinkSync(´/proc/self/fd/${fd}´);`
- **outside_tree** [exe+comm] `apps/desktop/native/houston-v1-cleanup/src/v1_cleanup/v1_daemon.rs` (source): v1 cleanup tool finds a running houston-core daemon (from a v1 install) by exe file name, falls back to comm; daemon runs outside any task; desktop app runtime
  - `apps/desktop/native/houston-v1-cleanup/src/v1_cleanup/v1_daemon.rs:77` /proc+exe: `let exe = std::fs::read_link(format!("/proc/{pid}/exe"))`
- **inside_tree** [ppid] `apps/desktop/scripts/dev-electron.mjs` (script): dev script kills own children
  - `apps/desktop/scripts/dev-electron.mjs:89` pkill: `NodeChildProcess.spawnSync("pkill", [´-${signal}´, "-P", String(pid)], { stdio: "ignore" });`
  - `apps/desktop/scripts/dev-electron.mjs:259` pkill: `NodeChildProcess.spawnSync("pkill", [´-${signal}´, "-P", String(process.pid)], {`
- **inside_tree** [exe] `packages/provider-acp/src/server/AcpSessionRuntime.ts` (source): exe of ACP processes in its own tree — cases: gha:c2-build (build), gha:c4-build (build), vm:c2-build (build), vm:c4-build (build)
  - `packages/provider-acp/src/server/AcpSessionRuntime.ts:582` /proc+exe: `executable = NodeFS.readlinkSync(´/proc/${pid}/exe´);`
- also: 6 doc_mention, 5 not_a_lookup (in AGENTS.md, apps/server/src/provider/acp/AcpSessionRuntime.processTree.test.ts, docs/internals/invariants.md, docs/operations/linux-testbed.md, knip.jsonc)
- round-1 cases: vm:c1-typecheck `(cd "$app" && pnpm exec vp run typecheck) \|\| status=1`; vm:c2-build `vp run --filter './apps/*' build`; vm:c3-build `vp run --filter @houston-app/marketing build`; vm:c4-build `vp run --filter @houston-app/desktop --filter @houston-app/cli build`; vm:c5-knip-check-all `vp run knip:check:all`; vm:c6-test `vp run -r test`; gha:c1-typecheck `(cd "$app" && pnpm exec vp run typecheck) \|\| status=1`; gha:c2-build `vp run --filter './apps/*' build`; gha:c3-build `vp run --filter @houston-app/marketing build`; gha:c4-build `vp run --filter @houston-app/desktop --filter @houston-app/cli build`; gha:c5-knip-check-all `vp run knip:check:all`; gha:c6-test `vp run -r test`

### Threadlines/threadlines (45d293bf356e)
- round-1 trace evidence: gha:c6-test: ReadDir /proc, bin:pgrep, bin:ps
- **outside_tree** [cmdline] `apps/server/src/preview/deviceToolPorts.ts` (source): server runtime: pgrep -f finds device-tool daemons (agent-device, serve-sim) possibly started elsewhere; by command line, which the launcher keeps; not run by a round-1 case (build/test only read the file) — cases: gha:c6-test (test), gha:c5-typecheck (typecheck), gha:c2-build (build), gha:c4-build (build), gha:c1-dist-desktop-artifact (build), vm:c5-typecheck (typecheck) …
  - `apps/server/src/preview/deviceToolPorts.ts:28` pgrep: `* ´pgrep -f´: the hub's entry point, the agent-device daemon's, and`
  - `apps/server/src/preview/deviceToolPorts.ts:41` pgrep: `* none does, or when this machine has no ´pgrep´ (a slim container, where no`
  - `apps/server/src/preview/deviceToolPorts.ts:47` pgrep: `"pgrep",`
  - `apps/server/src/preview/deviceToolPorts.ts:130` pgrep: `* above cannot run (Windows, a machine without ´pgrep´).`
- **inside_tree** [ppid+cmdline] `apps/desktop/scripts/dev-electron.mjs` (script): dev script: pkill -P own children; pkill -f needle for the Electron it started
  - `apps/desktop/scripts/dev-electron.mjs:159` pkill: `spawnSync("pkill", [´-${signal}´, "-P", String(pid)], { stdio: "ignore" });`
  - `apps/desktop/scripts/dev-electron.mjs:176` pkill: `return runToExit("pkill", ["-f", "--", needle]);`
  - `apps/desktop/scripts/dev-electron.mjs:356` pkill: `spawnSync("pkill", [´-${signal}´, "-P", String(process.pid)], { stdio: "ignore" });`
- also: 4 doc_mention, 4 not_a_lookup (in AGENTS.md, apps/web/src/components/chat/shellCommands.ts, docs/design/devices.md, packages/shared/src/shellCommandSafety.ts)
- round-1 cases: vm:c1-dist-desktop-artifact `vp run dist:desktop:artifact --platform linux --target AppImage --arch`; vm:c2-build `vp run --filter './apps/*' --filter './packages/*' --filter './oxlint-`; vm:c3-build `vp run --filter @threadlines/marketing build`; vm:c4-build `vp run --filter @threadlines/desktop --filter @threadlines/server buil`; vm:c5-typecheck `vp run -r --concurrency-limit 2 --cache typecheck`; vm:c6-test `vp run -r --parallel --concurrency-limit 4 --cache test`; gha:c1-dist-desktop-artifact `vp run dist:desktop:artifact --platform linux --target AppImage --arch`; gha:c2-build `vp run --filter './apps/*' --filter './packages/*' --filter './oxlint-`; gha:c3-build `vp run --filter @threadlines/marketing build`; gha:c4-build `vp run --filter @threadlines/desktop --filter @threadlines/server buil`; gha:c5-typecheck `vp run -r --concurrency-limit 2 --cache typecheck`; gha:c6-test `vp run -r --parallel --concurrency-limit 4 --cache test`

### tobimori/dyad (06afa84996ba)
- also: 1 doc_mention (in AGENTS.md)
- round-1 cases: gha:c1-build `vp run -r build`; gha:c2-typecheck `vp fmt --check && vp lint apps packages plugins scripts && vp exec tsc`

### tyler-mitchell/type-atlas (9c06f9f8c375)
- direct deps: find-process (package.json)
- round-1 trace evidence: vm:c1-lint: pkg:find-process; gha:c1-lint: pkg:find-process
- **outside_tree** [port/cmdline] `scripts/commands/stop-dev-servers.ts` (script): `dev-stop` command: find-process (by port/name via ps/lsof) + kill-em-all to stop dev servers started earlier; not run by a round-1 case (c1-lint only loads the module graph) — cases: gha:c1-lint (lint), vm:c1-lint (lint)
  - `scripts/commands/stop-dev-servers.ts:2` import:find-process: `import findProcess from "find-process";`
- also: 1 doc_mention (in AGENTS.md)
- round-1 cases: vm:c1-lint `pnpm exec vp run lint`; vm:c2-check-types `pnpm exec vp run check-types`; vm:c3-build `pnpm exec vp run build`; vm:c4-test `pnpm exec vp run test`; vm:c5-type-atlas-atlascii-test `pnpm exec vp run "@type-atlas/atlascii#test"`; vm:c6-registry-prepare `pnpm exec vp run registry:prepare`; gha:c1-lint `pnpm exec vp run lint`; gha:c2-check-types `pnpm exec vp run check-types`; gha:c3-build `pnpm exec vp run build`; gha:c4-test `pnpm exec vp run test`; gha:c5-type-atlas-atlascii-test `pnpm exec vp run "@type-atlas/atlascii#test"`; gha:c6-registry-prepare `pnpm exec vp run registry:prepare`

### ubugeeei-prod/vize (55aac8bc813e)
- **inside_tree** [exe] `tools/benchmarks/scripts/typecheck-vs-vue-tsc-frozen-command.ts` (script): benchmark/compat scripts read /proc/<pid>/exe of processes they spawned (resource sampling)
  - `tools/benchmarks/scripts/typecheck-vs-vue-tsc-frozen-command.ts:106` /proc+exe: `executable = fs.readlinkSync(´/proc/${pid}/exe´);`
- **inside_tree** [cmdline] `tools/benchmarks/scripts/typecheck-scaling.ts` (script): pkill -f <own cwd/cache path> after its own runs
  - `tools/benchmarks/scripts/typecheck-scaling.ts:144` pkill: `for (const path of [cwd, cacheDir]) spawnSync("pkill", ["-KILL", "-f", path]);`
- **inside_tree** [exe] `tools/benchmarks/scripts/typecheck-owned-pair-run.ts` (script): benchmark/compat scripts read /proc/<pid>/exe of processes they spawned (resource sampling)
  - `tools/benchmarks/scripts/typecheck-owned-pair-run.ts:130` /proc+exe: `executablePaths.add(realpathSync(´/proc/${pid}/exe´));`
- **inside_tree** [exe] `tools/config/pkl/scripts/crates/vize_canon/tests/programs/observe-workspace-project.sh.in.pkl` (test): benchmark/compat scripts read /proc/<pid>/exe of processes they spawned (resource sampling)
  - `tools/config/pkl/scripts/crates/vize_canon/tests/programs/observe-workspace-project.sh.in.pkl:27` /proc+exe: `physical=$(readlink "/proc/$pid/exe" 2>/dev/null) || continue`
  - `tools/config/pkl/scripts/crates/vize_canon/tests/programs/observe-workspace-project.sh.in.pkl:28` /proc+exe: `if [ "$physical" != "$native" ] || ! tr '\0' '\n' < "/proc/$pid/cmdline" | grep -qx -- "$owner"; then`
- **inside_tree** [exe] `tools/support/compat/content-mapper/admission-hosts-process.ts` (script): benchmark/compat scripts read /proc/<pid>/exe of processes they spawned (resource sampling)
  - `tools/support/compat/content-mapper/admission-hosts-process.ts:106` /proc+exe: `const exe = realpathSync("/proc/" + name + "/exe");`
- **inside_tree** [exe] `tools/support/compat/davinci/lib/lsp-resource-corsa-proxy.cjs` (script): benchmark/compat scripts read /proc/<pid>/exe of processes they spawned (resource sampling)
  - `tools/support/compat/davinci/lib/lsp-resource-corsa-proxy.cjs:21` /proc+exe: `executable: fs.realpathSync("/proc/" + pid + "/exe"),`
- **inside_tree** [exe] `tools/support/compat/davinci/lib/lsp-resource-sampler.ts` (script): benchmark/compat scripts read /proc/<pid>/exe of processes they spawned (resource sampling)
  - `tools/support/compat/davinci/lib/lsp-resource-sampler.ts:166` /proc+exe: `return { ...entry, executable: fs.realpathSync(´/proc/${entry.pid}/exe´) };`
- **inside_tree** [exe] `tools/support/compat/davinci/lib/lsp-resource-corsa-gate.ts` (script): benchmark/compat scripts read /proc/<pid>/exe of processes they spawned (resource sampling)
  - `tools/support/compat/davinci/lib/lsp-resource-corsa-gate.ts:280` /proc+exe: `executable: fs.realpathSync(´/proc/${identity.pid}/exe´),`
- **inside_tree** [exe] `crates/vize_canon/src/binding_origins/native_api_probe.rs` (source): native probe/test reads exe of the child it spawned
  - `crates/vize_canon/src/binding_origins/native_api_probe.rs:87` /proc+exe: `let executable = fs::read_link(cstr!("/proc/{pid}/exe").as_str()).unwrap();`
- **inside_tree** [exe] `crates/vize_canon/tests/programs/observe-workspace-project.sh.in` (test): native probe/test reads exe of the child it spawned
  - `crates/vize_canon/tests/programs/observe-workspace-project.sh.in:24` /proc+exe: `physical=$(readlink "/proc/$pid/exe" 2>/dev/null) || continue`
  - `crates/vize_canon/tests/programs/observe-workspace-project.sh.in:25` /proc+exe: `if [ "$physical" != "$native" ] || ! tr '\0' '\n' < "/proc/$pid/cmdline" | grep -qx -- "$owner"; then`
- **inside_tree** [exe] `tests/tooling/github-workflows-js-native-process.test.ts` (test): tests read /proc/<child.pid>/exe of children they spawn (process-identity assertions)
  - `tests/tooling/github-workflows-js-native-process.test.ts:361` /proc+exe: `assert.equal(packet.executable, fs.readlinkSync(´/proc/${child.pid}/exe´));`
  - `tests/tooling/github-workflows-js-native-process.test.ts:365` /proc+exe: `.update(fs.readFileSync(´/proc/${child.pid}/exe´))`
- **inside_tree** [exe] `tests/tooling/support/check-fixtures/process-table.ts` (test): tests read /proc/<child.pid>/exe of children they spawn (process-identity assertions)
  - `tests/tooling/support/check-fixtures/process-table.ts:45` /proc+exe: `/** ´/proc/<pid>/exe´ keeps naming a replaced binary, with this suffix. */`
- **inside_tree** [exe] `tests/tooling/support/lsp/diagnostic-capacity-pidfd.c` (test): tests read /proc/<child.pid>/exe of children they spawn (process-identity assertions)
  - `tests/tooling/support/lsp/diagnostic-capacity-pidfd.c:31` /proc+exe: `snprintf(path, sizeof(path), "/proc/%d/exe", pid);`
- **inside_tree** [exe] `tests/tooling/support/lsp/responsive-lint-native-gate.ts` (test): tests read /proc/<child.pid>/exe of children they spawn (process-identity assertions)
  - `tests/tooling/support/lsp/responsive-lint-native-gate.ts:20` /proc+exe: `const link = ´/proc/${pid}/exe´;`
- **inside_tree** [exe] `tests/performance/support/dual-lsp-operation-oracles.ts` (test): tests read /proc/<child.pid>/exe of children they spawn (process-identity assertions)
  - `tests/performance/support/dual-lsp-operation-oracles.ts:236` /proc+exe: `const executable = fs.realpathSync(´/proc/${member.pid}/exe´);`
- **inside_tree** [exe] `tests/performance/support/warm-type-backed-work.ts` (test): tests read /proc/<child.pid>/exe of children they spawn (process-identity assertions)
  - `tests/performance/support/warm-type-backed-work.ts:32` /proc+exe: `const executable = fs.realpathSync(´/proc/${entry.pid}/exe´);`
  - `tests/performance/support/warm-type-backed-work.ts:54` /proc+exe: `assert.equal(fs.realpathSync(´/proc/${entry.pid}/exe´), executable);`
- **inside_tree** [exe] `tests/performance/support/warm-type-backed-processes.ts` (test): tests read /proc/<child.pid>/exe of children they spawn (process-identity assertions)
  - `tests/performance/support/warm-type-backed-processes.ts:28` /proc+exe: `return fs.realpathSync(´/proc/${entry.pid}/exe´) === executable;`
  - `tests/performance/support/warm-type-backed-processes.ts:75` /proc+exe: `assert.equal(fs.realpathSync(´/proc/${entry.pid}/exe´), executable);`
- **inside_tree** [exe] `tests/performance/support/warm-type-backed-measure.ts` (test): tests read /proc/<child.pid>/exe of children they spawn (process-identity assertions)
  - `tests/performance/support/warm-type-backed-measure.ts:98` /proc+exe: `return { ...entry, executable: fs.realpathSync(´/proc/${entry.pid}/exe´) };`
- **inside_tree** [exe] `tests/performance/support/linux-process-custody.ts` (test): tests read /proc/<child.pid>/exe of children they spawn (process-identity assertions)
  - `tests/performance/support/linux-process-custody.ts:107` /proc+exe: `const executableLink = ´/proc/${anchor.pid}/exe´;`
  - `tests/performance/support/linux-process-custody.ts:131` /proc+exe: `const executableKind = classifyExecutableKind(fs.readlinkSync(´/proc/self/fd/${executableFd}´));`
- **inside_tree** [exe] `tests/performance/support/current-baseline/sample-rss.ts` (test): tests read /proc/<child.pid>/exe of children they spawn (process-identity assertions)
  - `tests/performance/support/current-baseline/sample-rss.ts:163` /proc+exe: `executable = fs.readlinkSync(´/proc/${pid}/exe´);`
  - `tests/performance/support/current-baseline/sample-rss.ts:165` /proc+exe: `const digest = createHash("sha256").update(fs.readFileSync(´/proc/${pid}/exe´));`
- also: 1 doc_mention (in docs/davinci/decisions/2026-10-11-mounted-supplied-slots-custody.md)
- round-1 cases: vm:c1-test-js `vp run --workspace-root test:js`; vm:c2-build-native `vp run --workspace-root build:native`; vm:c3-build-vite-plugin `vp run --workspace-root build:vite-plugin`; vm:c4-package-vscode-extension `vp run --workspace-root package:vscode-extension`; vm:c5-check-vscode-extension `vp run --workspace-root check:vscode-extension`; vm:c6-test-types-real-vite `vp run --filter './npm/builder/vite' test:types:real-vite`; cs:c1-test-js `vp run --workspace-root test:js`; cs:c2-build-native `vp run --workspace-root build:native`; cs:c3-build-vite-plugin `vp run --workspace-root build:vite-plugin`; cs:c4-package-vscode-extension `vp run --workspace-root package:vscode-extension`; cs:c5-check-vscode-extension `vp run --workspace-root check:vscode-extension`; cs:c6-test-types-real-vite `vp run --filter './npm/builder/vite' test:types:real-vite`

### uwu/flora (daf77dacf1c0)
- transitive (lockfile): fkill@9.0.0, process-exists@5.0.0, ps-list@8.1.1
- round-1 cases: vm:c1-test `vp fmt && vp lint && vp run test -r && vp run build -r`; vm:c2-build `vp fmt && vp lint && vp run test -r && vp run build -r`; gha:c1-test `vp fmt && vp lint && vp run test -r && vp run build -r`; gha:c2-build `vp fmt && vp lint && vp run test -r && vp run build -r`

### vadimvalov/zhongwen (56e51ef898b8)
- round-1 trace evidence: gha:c2-build: pkg:tree-kill
- round-1 cases: gha:c1-test `pnpm vp run -r test`; gha:c2-build `pnpm vp run -r build`

### vaebe/ccui (22ad5442b959)
- round-1 trace evidence: gha:c1-predev: pkg:tree-kill
- round-1 cases: gha:c1-predev `vp run --filter docs predev && vp run --filter docs docs:build`; gha:c2-docs-build `vp run --filter docs predev && vp run --filter docs docs:build`; gha:c3-build-lib `vp run --filter ccui-cli build:lib`; gha:c4-generate-meta `vp run --filter ccui-cli generate:meta && vp check`; gha:c5-test `vp run --filter @vaebe/ccui --filter @vaebe/unplugin-vue-components-cc`; gha:c6-test-e2e `pnpm check:e2e-coverage && vp run --filter @vaebe/ccui-e2e test:e2e`

### vite-hub/vitehub (abddfce45b3a)
- **self** [-] `packages/agent/test/provider-agent.test.ts` (test): /proc/self/ns/pid, /proc/self/fd
  - `packages/agent/test/provider-agent.test.ts:2667` /proc+exe: `const processNamespace = await readlink("/proc/self/ns/pid").catch(() => undefined)`
  - `packages/agent/test/provider-agent.test.ts:2696` /proc+exe: `const processNamespace = await readlink("/proc/self/ns/pid").catch(() => undefined)`
  - `packages/agent/test/provider-agent.test.ts:2716` /proc+exe: `const processNamespace = await readlink("/proc/self/ns/pid").catch(() => undefined)`
  - `packages/agent/test/provider-agent.test.ts:2736` /proc+exe: `const processNamespace = await readlink("/proc/self/ns/pid").catch(() => undefined)`
  - `packages/agent/test/provider-agent.test.ts:2763` /proc+exe: `const processNamespace = await readlink("/proc/self/ns/pid").catch(() => undefined)`
  - `packages/agent/test/provider-agent.test.ts:2795` /proc+exe: `const processNamespace = await readlink("/proc/self/ns/pid").catch(() => undefined)`
  - … 1 more
- **self** [-] `packages/agent/src/provider-agent.ts` (source): /proc/self/ns/pid, /proc/self/fd — cases: gha:c2-build (build), gha:c4-build (build), gha:c3-package-metadata (other), vm:c2-build (build), vm:c4-build (build), vm:c3-package-metadata (other)
  - `packages/agent/src/provider-agent.ts:792` /proc+exe: `const codexCredentialProcessNamespace = readlink("/proc/self/ns/pid").catch(() => undefined)`
- **self** [-] `packages/cli/test/setup-deploy-host.test.ts` (test): /proc/self/ns/pid, /proc/self/fd
  - `packages/cli/test/setup-deploy-host.test.ts:96` /proc+exe: `if (process.platform === "linux" && !fs.readlinkSync("/proc/self/fd/0").endsWith(" (deleted)")) throw new Error("stdin f`
- round-1 cases: vm:c1-doctor-typescript `vp run doctor:typescript --format agent`; vm:c2-build `vp run build`; vm:c3-package-metadata `vp run package:metadata`; vm:c4-build `vp run --no-cache --filter "./packages/*" build`; vm:c5-test-consumer `vp run test:consumer`; vm:c6-test-contracts `vp run test:contracts`; gha:c1-doctor-typescript `vp run doctor:typescript --format agent`; gha:c2-build `vp run build`; gha:c3-package-metadata `vp run package:metadata`; gha:c4-build `vp run --no-cache --filter "./packages/*" build`; gha:c5-test-consumer `vp run test:consumer`; gha:c6-test-contracts `vp run test:contracts`

### vuejs-ai/vue-tui (1fa714f054be)
- round-1 trace evidence: gha:c1-check: ReadDir /proc, bin:ps, pkg:tree-kill; gha:c3-tests-vite-test: ReadDir /proc, bin:ps, pkg:tree-kill
- round-1 cases: gha:c1-check `vp run check`; gha:c2-build-packages `vp run build:packages`; gha:c3-tests-vite-test `vp run tests-vite#test -- starter-template-works-outside-workspace.tes`

### x-ryoppippi/nishiki (2e6406556503)
- round-1 trace evidence: gha:c2-test: ReadDir /proc, bin:ps
- round-1 cases: gha:c1-check `check`; gha:c2-test `test`; gha:c3-bench `bench`; gha:c4-bench-compare `bench:compare`

### xaviergonz/mobx-keystone (df94614d0adc)
- transitive (lockfile): ps-list@8.1.1
- round-1 cases: vm:c1-mobx-keystone-build `vp run mobx-keystone#build`; vm:c2-mobx-keystone-build-docs `vp run mobx-keystone#build-docs`; vm:c3-benchmark-build `vp run benchmark#build`; vm:c4-mobx-keystone-test `vp run mobx-keystone#test`; vm:c5-mobx-keystone-test-ci `vp run mobx-keystone#test:ci`; vm:c6-mobx-keystone-yjs-build `vp run mobx-keystone-yjs#build`; cs:c1-mobx-keystone-build `vp run mobx-keystone#build`; cs:c2-mobx-keystone-build-docs `vp run mobx-keystone#build-docs`; cs:c3-benchmark-build `vp run benchmark#build`; cs:c4-mobx-keystone-test `vp run mobx-keystone#test`; cs:c5-mobx-keystone-test-ci `vp run mobx-keystone#test:ci`; cs:c6-mobx-keystone-yjs-build `vp run mobx-keystone-yjs#build`

### yielded-dev/sync (69ee4c3214e1)
- **outside_tree** [comm] `.github/actions/run-ci/action.yml` (ci): CI: pgrep -x apt-get/dpkg (system); CI-only — cases: gha:c6-check (lint), vm:c6-check (lint)
  - `.github/actions/run-ci/action.yml:51` pgrep: `if ! pgrep -x apt-get >/dev/null 2>&1 && ! pgrep -x dpkg >/dev/null 2>&1; then`
- round-1 cases: vm:c1-typecheck `effect-tsgo tsrs --noEmit -p tsconfig.json && vp run -r typecheck`; vm:c2-typecheck `vp check && vp run typecheck`; vm:c3-test `vp run -r --concurrency-limit 4 test`; vm:c4-build `vp run -r build`; vm:c5-build `vp run build && vp run check && vp run test && vp run release:check`; vm:c6-check `vp run build && vp run check && vp run test && vp run release:check`; gha:c1-typecheck `effect-tsgo tsrs --noEmit -p tsconfig.json && vp run -r typecheck`; gha:c2-typecheck `vp check && vp run typecheck`; gha:c3-test `vp run -r --concurrency-limit 4 test`; gha:c4-build `vp run -r build`; gha:c5-build `vp run build && vp run check && vp run test && vp run release:check`; gha:c6-check `vp run build && vp run check && vp run test && vp run release:check`

### yssf-c/glui (7ed03706079d)
- **inside_tree** [exe] `orchestrator/apps/server/src/provider/acp/AcpSessionRuntime.ts` (source): exe of ACP processes in its own tree
  - `orchestrator/apps/server/src/provider/acp/AcpSessionRuntime.ts:591` /proc+exe: `executable = NodeFS.readlinkSync(´/proc/${pid}/exe´);`
- **inside_tree** [ppid+cmdline] `orchestrator/apps/desktop/scripts/dev-electron.mjs` (script): dev script kills own children
  - `orchestrator/apps/desktop/scripts/dev-electron.mjs:89` pkill: `NodeChildProcess.spawnSync("pkill", [´-${signal}´, "-P", String(pid)], { stdio: "ignore" });`
  - `orchestrator/apps/desktop/scripts/dev-electron.mjs:97` pkill: `NodeChildProcess.spawnSync("pkill", ["-f", "--", ´--t3code-dev-root=${desktopDir}´], {`
  - `orchestrator/apps/desktop/scripts/dev-electron.mjs:229` pkill: `NodeChildProcess.spawnSync("pkill", [´-${signal}´, "-P", String(process.pid)], {`
- **outside_tree** [cmdline] `commands/stop.command` (source): stop script: pgrep -f "$REPO_DIR/node_modules/electron" leftovers of an app started earlier; by cmdline
  - `commands/stop.command:37` pgrep: `leftover_pids=$(pgrep -f "$REPO_DIR/node_modules/electron" 2>/dev/null || true)`
  - `commands/stop.command:38` pgrep: `leftover_pids="$leftover_pids $(pgrep -f "$REPO_DIR/dist/main" 2>/dev/null || true)"`
  - `commands/stop.command:58` pgrep: `remaining=$(pgrep -f "$REPO_DIR/node_modules/electron" 2>/dev/null || true)`
  - `commands/stop.command:59` pgrep: `remaining="$remaining $(pgrep -f "$REPO_DIR/dist/main" 2>/dev/null || true)"`
- also: 2 doc_mention, 9 not_a_lookup (in orchestrator/AGENTS.md, orchestrator/apps/server/src/provider/acp/AcpSessionRuntime.processTree.test.ts, orchestrator/apps/server/src/terminal/Manager.test.ts, orchestrator/apps/server/src/terminal/Manager.ts, orchestrator/knip.jsonc)
- round-1 cases: gha:c1-build `vp run --filter './apps/*' build`; gha:c2-build `vp run --filter @t3tools/marketing build`; gha:c3-build `vp run --filter @t3tools/desktop --filter t3 build`; gha:c4-typecheck `vp run -r --concurrency-limit 2 typecheck`; gha:c5-test `vp run -r test`; gha:c6-smoke-test `vp run --filter @t3tools/desktop smoke-test`

### ZelinZhu-Richard/z9code (36529fffddb6)
- **inside_tree** [cmdline] `.repos/effect/packages/effect/test/process/ChildProcessSpawnerTest.ts` (test): vendored effect test kills its own children with pkill -f
  - `.repos/effect/packages/effect/test/process/ChildProcessSpawnerTest.ts:1132` pkill: `const handle = yield* ChildProcess.make("bash", ["-c", ´pkill -f '${escaped}' || true´])`
- **remote** [cmdline] `.repos/alchemy-effect/packages/integration-tests/test/Cloudflare/Container/fixtures/native/object.ts` (test): runs inside a Cloudflare container fixture
  - `.repos/alchemy-effect/packages/integration-tests/test/Cloudflare/Container/fixtures/native/object.ts:142` pgrep: `// ´30[1]´ keeps pgrep from matching this shell's own command line.`
  - `.repos/alchemy-effect/packages/integration-tests/test/Cloudflare/Container/fixtures/native/object.ts:147` pgrep: `"for i in 1 2 3 4 5 6; do pgrep -f 'sleep 30[1]' >/dev/null || exit 0; sleep 0.5; done; pgrep -f 'sleep 30[1]'",`
- **self** [-] `apps/server/src/persistence/Sqlite.test.ts` (test): /proc/self/fd — cases: gha:c3-typecheck (typecheck), gha:c1-knip-check (lint)
  - `apps/server/src/persistence/Sqlite.test.ts:42` /proc+exe: `NodeFS.readdirSync("/proc/self/fd").flatMap((fd) => {`
  - `apps/server/src/persistence/Sqlite.test.ts:44` /proc+exe: `const target = NodeFS.readlinkSync(´/proc/self/fd/${fd}´);`
- **inside_tree** [pgid] `apps/server/src/provider/CodexProvider.ts` (source): pgrep -g <pid> of the provider's own process group — cases: gha:c3-typecheck (typecheck), gha:c1-knip-check (lint)
  - `apps/server/src/provider/CodexProvider.ts:690` pgrep: `"pgrep",`
  - `apps/server/src/provider/CodexProvider.ts:691` pgrep: `ChildProcess.make("pgrep", ["-g", ´${pid}´]),`
- **outside_tree** [exe] `apps/server/src/service/pinnedRuntime.ts` (source): t3-family server: before pruning an old pinned runtime, lists running pids and reads /proc/<pid>/exe to see if any still runs it; a runtime started inside a traced vp run task would look unused (exe = launcher). App runtime (the t3 server), not a vp run task; not run by round-1 cases — cases: gha:c3-typecheck (typecheck), gha:c1-knip-check (lint)
  - `apps/server/src/service/pinnedRuntime.ts:787` /proc+exe: `const executable = yield* fs.readLink(´/proc/${pid}/exe´).pipe(Effect.option);`
- **outside_tree** [exe] `apps/desktop/src/backend/LinuxProcessIdentity.ts` (source): t3-family desktop app: process identity (exe) of pids it tracks, e.g. its backend; app runtime, the backend is started by the app itself (inside its own tree, untraced); not run by round-1 cases — cases: gha:c3-typecheck (typecheck), gha:c1-knip-check (lint), gha:c2-i18n-check (lint)
  - `apps/desktop/src/backend/LinuxProcessIdentity.ts:42` /proc+exe: `return NodeFS.readlinkSync(´/proc/${pid}/exe´);`
- **inside_tree** [cmdline] `apps/desktop/scripts/electron-launcher.test.mjs` (test): test mocks/uses pgrep for the launcher it starts — cases: gha:c1-knip-check (lint)
  - `apps/desktop/scripts/electron-launcher.test.mjs:162` pkill: `if (command === "pkill" && args.includes("-f")) pattern = args.at(-1);`
  - `apps/desktop/scripts/electron-launcher.test.mjs:254` pgrep: `// oxlint-disable-next-line z9code/no-global-process-runtime -- Native pgrep is unavailable on Windows.`
  - `apps/desktop/scripts/electron-launcher.test.mjs:288` pgrep: `"pgrep",`
- **inside_tree** [ppid+cmdline] `apps/desktop/scripts/dev-electron.mjs` (script): dev script kills own children — cases: gha:c1-knip-check (lint)
  - `apps/desktop/scripts/dev-electron.mjs:96` pkill: `NodeChildProcess.spawnSync("pkill", [´-${signal}´, "-P", String(pid)], { stdio: "ignore" });`
  - `apps/desktop/scripts/dev-electron.mjs:106` pkill: `"pkill",`
  - `apps/desktop/scripts/dev-electron.mjs:240` pkill: `NodeChildProcess.spawnSync("pkill", [´-${signal}´, "-P", String(process.pid)], {`
- **inside_tree** [exe] `packages/provider-acp/src/server/AcpSessionRuntime.ts` (source): reads exe of ACP agent processes in its own session tree (process-tree walk) — cases: gha:c3-typecheck (typecheck), gha:c1-knip-check (lint)
  - `packages/provider-acp/src/server/AcpSessionRuntime.ts:595` /proc+exe: `executable = NodeFS.readlinkSync(´/proc/${pid}/exe´);`
- also: 2 doc_mention, 5 not_a_lookup (in AGENTS.md, apps/server/src/provider/acp/AcpSessionRuntime.processTree.test.ts, knip.jsonc)
- round-1 cases: gha:c1-knip-check `pnpm exec vp run knip:check`; gha:c2-i18n-check `pnpm exec vp run i18n:check`; gha:c3-typecheck `pnpm exec vp run typecheck`; gha:c4-build `vp run --filter './apps/*' build`; gha:c5-scenarios `vp run --filter @z9code/scripts scenarios`; gha:c6-test `vp run -r test`

### Zhangdroid/drever (502eff05d9b6)
- also: 12 doc_mention, 4 not_a_lookup (in packages/cli/agent-kit/skills/drever-author-deck/SKILL.md, packages/cli/agent-kit/skills/drever-create-deck/SKILL.md, packages/cli/agent-kit/skills/drever-review-deck/SKILL.md, packages/cli/src/studio-agent-provider.test.ts, packages/cli/src/studio-agent-provider.ts, plugins/drever/skills/drever-aut)
- round-1 cases: vm:c1-test `vp run test`; vm:c2-test-e2e-core `vp run test:e2e:core`; vm:c3-ready `vp run ready`; vm:c4-build `vp run -F './packages/**' -F './plugins/**' --fail-if-no-match build`; vm:c5-build `vp run -r build`; vm:c6-build-packages `vp check && vp exec tsc -p packages/vite/type-tests/tsconfig.json && v`; gha:c1-test `vp run test`; gha:c2-test-e2e-core `vp run test:e2e:core`; gha:c3-ready `vp run ready`; gha:c4-build `vp run -F './packages/**' -F './plugins/**' --fail-if-no-match build`; gha:c5-build `vp run -r build`; gha:c6-build-packages `vp check && vp exec tsc -p packages/vite/type-tests/tsconfig.json && v`

Files: `proc-scan.json` (every hit with a 9-line context in `raw/`), `raw/shard-*/` (scanner output), classifications in `round2/scans-work/classify.tsv`.
