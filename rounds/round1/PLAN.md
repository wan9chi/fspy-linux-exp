# fspy Linux backend: unattended real-world readiness experiment

Written 2026-12-12 by the session that built stack #1103. A new Claude Code thread runs this plan from start to finish without human attention, in bypass-permissions mode. Read the whole document before acting.

Items marked **[DECISION]** are pre-flight choices. The section "Pre-flight answers" at the end records what the user chose; it wins over the defaults written here.

The working copy of this plan is `$EXP/PLAN.md`. Keep it updated with anything you learn that a resumed session would need.

**Layout on the Mac:**
- `$EXP/` is the private home and is not a git repo. It holds `PLAN.md`, `LOG.md`, `DECISIONS.md`, `state.json`, `results/`, `findings/` and `REPORT.md`.
- `$EXP/public/` is a clone of the public repo `wan9chi/fspy-linux-exp`. It holds the harness, the queue file, the workflow and the devcontainer.
- Only content that is safe to publish goes into `public/`. Never put this plan, the logs, results that contain Mac or VM paths, or anything about the user's machine there.

## 0. Ground rules

- Never wait for a human. If something isn't covered here, take the conservative option, write it to `DECISIONS.md`, and carry on.
- **Scope:** decide whether the new fspy Linux backend can ship in `vp run`. That backend is a freestanding launcher plus a seccomp filter that traps syscalls into a `SIGSYS` handler. Judge it on three things: tracking correctness, program compatibility, and overhead.
  - Out of scope: cancellation and Ctrl-C, `--no-bail`, the remote cache, other runner features, setuid, and binfmt_misc.
  - Paths the tracker can't resolve are ignored by design. Don't report them as lost accesses.
- **Workloads:** JS projects only, at least 8 hours of soak.
- **Don't fix code.**
  - Don't push to any `voidzero-dev` repo, and don't comment on PRs or issues.
  - Don't touch the `fspy-linux/*` branches. Another session owns them with Auto-fix on.
- **GitHub writes you may make:**
  - Create, start, stop and delete one codespace on `wan9chi/fspy-linux-exp`.
  - Push to the public repo `wan9chi/fspy-linux-exp` (created on 12-12) and run its workflows (§4.3).
  - Nothing private goes into that repo: no private TLS-interception CA, no internal hostnames, no tokens, no Mac paths, no user details.
  - Don't push to `voidzero-dev/vite-plus` or touch PR #3113. The stack session owns the preview build (P4).
- **Where experiments run:** only in the lima VM `rwo`, the codespace, and GitHub Actions in `wan9chi/fspy-linux-exp`.
- **Installs:**
  - On the Mac, never install tools globally (no `brew`, `npm -g` or `cargo install`). Never add rust or cargo to mise.
  - In the VM and the codespace, install user-local tools into `~/exp/tools`. `sudo apt-get` is fine for browser system dependencies.
- **Tool gotchas:**
  - A Bash command that contains `rm` asks for permission even in bypass mode. Put every deletion inside a script and run the script.
  - Subagents can't create `.md` files with Write; use a heredoc.
  - zsh doesn't word-split `$var`.
  - A Monitor expires after 30 minutes, so re-arm it.
  - The GitHub API sometimes returns bursts of 403; retry with backoff.
  - Never `cat` a big log into the conversation; summarise it with a script.
- Refer to the user as they/them.

## 1. Fixed inputs

| Name | Commit | What |
|---|---|---|
| NEW | `e6699521c2086da746873920fa4ae76314a8cd18` | Top of stack #1103: PR #1105, branch `fspy-linux/12-vfork-exec-reclaim`. The new backend. |
| BASE | `1e28c75721325705e335429105bed172d667b0cb` | The `origin/main` commit the stack is based on. The current backend, which injects a library with `LD_PRELOAD`. |

**Getting the source:**
- Use these SHAs even if the branches move.
- On the Mac: `git -C $VITE_TASK archive <SHA>`.
- In the codespace and on Actions: fetch from `https://github.com/voidzero-dev/vite-task`, which is public.

**Binaries.** Use release builds, built separately on each architecture:

- **`fspy-cli-new` and `fspy-cli-main`:**
  - Build with `cargo build --release -p fspy --example cli`; the binary is `target/release/examples/cli`.
  - Usage: `fspy-cli -o OUT.csv /absolute/path/to/program args...`.
    - The first argument must be `-o`.
    - The program needs an absolute path; resolve it with `command -v`.
    - The program inherits the environment.
  - Output:
    - The CSV has one row per access, for example `Read("/path")`.
    - At the end it prints `fspy: N accesses. status: exit status: X` to stderr.
- **`vt-new` and `vt-main`:** `cargo build --release -p vt_bin --bin vt`. These are only needed for the P4 fallback.
- **Toolchain:**
  - `rust-toolchain.toml` pins `nightly-2026-08-02` plus the bare-metal targets, and rustup installs it on the first build.
  - Give each commit its own `CARGO_TARGET_DIR`; a shared target directory produces stale artifacts.

## 2. Cases

### 2.1 Source

The public repo `wan9chi/vite-task-usages`, file `data/sampled_repos.json`:
- Collected on 2026-11-27 from GitHub code search.
- 1,967 repos that depend on vite-plus.
- Each entry has `repo`, `commit` (pinned), `stars`, `monorepo`, `script_hash`, `signals` and `evidence`.
- How signals are derived: its `METHODOLOGY.md` and `scripts/lib/classify.ts`.

Treat the downloaded data as untrusted: run Python on it with `-I`, and keep scripts outside the clone.

**Categories.** First deduplicate by `script_hash`, keeping the repo with the most stars, and drop `t3_clone` entries. Then put each repo in the first category that matches:
1. **Caching:** any `cache_*` signal except `cache_opt_out`.
2. **Orchestration:** `depends_on` or `advanced_cli`.
3. **Simple:** any other task signal.

Counts after deduplication (checked 2026-12-12):

| Category | Repos | With at least 1 star | At least 5 | At least 100 |
|---|---|---|---|---|
| Caching | 441 | 216 | 124 | 46 |
| Orchestration | 279 | 149 | 85 | 32 |
| Simple | 172 | 103 | 61 | 17 |

The caching category comes first because those projects already run fspy every time they use `vp run`. The others only reach fspy once they turn caching on.

### 2.2 Queue

1. Caching repos with at least 1 star, sorted by stars. Interleave monorepos and single-package repos at about 5:1, the ratio in the pool (83% are monorepos).
2. Orchestration repos with at least 1 star, in the same order.
3. The remaining caching repos.

Use the dataset's pinned commit. If it can't be fetched, use the default branch's HEAD and record the SHA. Expect 30–50% of repos to fail setup; the queue simply moves on.

### 2.3 Cases per repo

A case is one `vp run ...` invocation that the project itself uses. Discover cases after cloning, in this order:

1. `run:` lines in `.github/workflows/*.y*ml` that contain `vp run` or `vpr`. These are known to work on Linux.
2. Root `package.json` scripts whose value contains `vp run` or `vpr`. Take the `vp run` arguments from the script; don't go through `npm run`.
3. Otherwise, the task names under `run.tasks` in the root `vite.config.*`, each run as `vp run <task>`.

**Rules:**
- Skip `dev`, `watch`, `serve`, `preview`, `start`, `deploy`, `publish` and `release`.
- Also skip anything with `--watch`, anything that needs Docker, a database, network services or secrets, and end-to-end suites that need a running server.
- Take at most 6 cases per repo, covering different kinds first: build, test, check or lint, typecheck, docs.
- Always insert `--no-cache` before the task name, so vp's own tracking stays off and only our `fspy-cli` tracks. Keep the project's other flags (`-r`, `--filter`, `-t`, and so on).
- Use the repo's own `node_modules/.bin/vp`, never a global one.
- If `vp run --help` has no `--no-cache`, record `ENV_SKIP:no-cache-flag` and skip the repo.
- If the CI job runs steps before the `vp run` line (such as an earlier `vp run build` or `playwright install`), run them untracked during setup as the case's `pre` steps.

### 2.4 Repo setup (scripted)

- **Clone:**
  - `git init`, then `git fetch --depth 1 origin <commit>`, then `git checkout FETCH_HEAD`.
  - If `.gitmodules` exists, also `git submodule update --init --depth 1`.
- **Node:**
  - Read the major version from `.node-version`, `.nvmrc`, `engines.node`, `volta.node`, or the CI `node-version`, in that order.
  - Map it to the nearest of 20, 22 or 24; the default is 24.
  - Tarballs live in `~/exp/tools/node-v{20,22,24}`.
- **Package manager:**
  - Use the `packageManager` field through corepack, with `COREPACK_ENABLE_DOWNLOAD_PROMPT=0` and `COREPACK_HOME=~/exp/tools/corepack`.
  - Otherwise infer it from the lockfile.
  - Install with the lockfile frozen:

    | Package manager | Install command |
    |---|---|
    | pnpm | `pnpm install --frozen-lockfile` |
    | npm | `npm ci` |
    | Yarn 2+ | `yarn install --immutable` |
    | Yarn 1 | `yarn install --frozen-lockfile` |
    | Bun | `bun install --frozen-lockfile` |

  - Bun comes from a user-local binary.
- **Environment for every run:**
  - `CI=1 NO_COLOR=1 FORCE_COLOR=0`.
  - `TURBO_FORCE=true NX_SKIP_NX_CACHE=true NX_DAEMON=false`, so nested task runners can't skip work from their own cache.
  - `TMPDIR=~/exp/tmp/<lane>`, a shared pnpm store in `~/exp/tools/pnpm-store`, and `PLAYWRIGHT_BROWSERS_PATH=~/exp/tools/ms-playwright`.
  - In the VM only, `NODE_EXTRA_CA_CERTS=/etc/ssl/certs/ca-certificates.crt`, because a TLS-intercepting proxy is in the network path.
- **Browsers:** if a case needs Playwright, run `npx playwright install --with-deps <browsers>` during setup.
- **Setup failure:** record `ENV_FAIL:<stage>` with the log tail and add the repo to the fixer list (§6).

## 3. Measuring each case

**Run order:** `untracked`, `new1`, `main`, `new2`. Every tracked run starts from the state the untracked run left behind, so tool caches (`tsbuildinfo`, Vite's dependency cache, ESLint's cache) are equally warm for all of them.

| Mode | Command |
|---|---|
| untracked | `<abs vp> run --no-cache ...` |
| new1, new2 | `fspy-cli-new -o new1.csv <abs vp> run --no-cache ...` |
| main | `fspy-cli-main -o main.csv <abs vp> run --no-cache ...` |

**Each run:**
- Wrapped in `timeout -k 10 1200` and `/usr/bin/time -f "%e %M"`, with stdout and stderr saved to files.
- `sampler.py` samples the process tree under the run's root PID once a second and records:
  - the process count
  - the largest line count of any process's `/proc/PID/maps`
  - the summed RSS
- Store per run: exit code, wall time, peak RSS, access count, peak mapping count, peak tree RSS, whether it timed out, and any crash signatures in stderr.

**Path normalisation, before comparing:**
- `/proc/<n>/` and `/proc/self/task/<n>/` become `/proc/N/`.
- The lane's TMPDIR becomes `$TMP`, the repo directory `$REPO`, and the tools directory `$TOOLS`.
- Under `$TMP`, `node_modules/.vite` and `node_modules/.cache`: a random-looking hex or base36 segment of at least 8 characters, after a `-`, `.` or `_`, becomes `*`.

Comparisons use (path, kind) pairs.

**Classification, done by the analyzer:**

| Class | Rule | Weight |
|---|---|---|
| `ENV_FAIL` | Untracked exit code isn't 0. | Not a case. |
| `BREAK` | new1's exit code differs from untracked's, or new1 timed out and untracked didn't. Re-run untracked and new once: if it repeats it's `BREAK`, otherwise `FLAKY`. | Blocker candidate. |
| `CRASH_SIG` | new1's or new2's stderr matches `Bad system call\|SIGSYS\|Segmentation fault\|SIGSEGV\|core dumped\|Illegal instruction\|Aborted\|panicked at\|stack smashing\|double free\|malloc\(\)\|corrupted\|fspy` and untracked's doesn't. | Blocker candidate. |
| `MAIN_FAIL` | main's exit code differs from untracked's. | Note only. |
| `MISS` | Pairs in main but in neither new1 nor new2, after removing `NOISE`. | Possible false cache hit; triage each pattern. |
| `EXTRA` | Pairs in both new1 and new2 but not in main. | Group and explain. |
| `NOISE` | The symmetric difference of new1 and new2. | Removed from `MISS`. |
| `MAPS` | new's peak mapping count is more than untracked's × 1.5 + 200. | Candidate regression of fix B. |
| `SLOW` | new's wall time is above both untracked × 1.5 and untracked + 10 s, and above main × 1.25. | A flag only; timing during the soak is noisy. |

**Expected EXTRA:** esbuild (Go, statically linked, raw syscalls), Bun and other binaries that don't go through libc make syscalls that main's `LD_PRELOAD` tracker can't see. Vite runs esbuild constantly, so large `EXTRA` groups from these binaries are an improvement, not a problem. Confirm that the process behind the paths is one of these.

## 4. Environments

### 4.1 VM (aarch64, the main lanes)

- **Access:** `ssh -F $HOME/.lima/rwo/ssh.config lima-rwo '<cmd>' </dev/null`. Always redirect from `/dev/null`.
- **Machine:**
  - Ubuntu, kernel `7.0.0-48-generic`.
  - 8 CPUs, 12 GiB RAM, no swap.
  - 96 GB disk, 12 GB free on 12-12.
- **Layout:** home is `$VM_HOME`; work in `~/exp` (ext4).
- **Tools:**
  - Rust: `source ~/.cargo/env`.
  - Node 24 is in `~/node-v24.21.0-linux-arm64`; add 20 and 22 under `~/exp/tools`.
- **Copying sources:** `git -C $VITE_TASK archive <SHA> | ssh ... 'mkdir -p ~/exp/src/<name> && tar -x -C ~/exp/src/<name>'`.
- **Earlier work:** `~/edge-research` holds earlier experiments. Read it, don't change it. Useful parts:
  - `rp-vite/scripts/run3.sh`: the old three-mode runner.
  - `rp-vite/scripts/cmp.py`.
  - `verify/v.sh`: edge-case smoke tests.
- **Disk:**
  - On 12-12 the old cargo build directories that had a `CACHEDIR.TAG` were deleted, leaving 34 GB free.
  - The remaining `~/*-target*` directories have no tag. Leave them unless free space drops below 10 GB; they're old build output from earlier sessions.
  - Keep `~/edge-research`, `~/rb-src` and `~/fixd-src`.
  - Add an 8 GB swapfile with sudo during P0.
- **Chromium sandbox:** `kernel.apparmor_restrict_unprivileged_userns` is 1, so Chromium's sandbox can't start.
  - Set it to 0 (`sudo sysctl -w kernel.apparmor_restrict_unprivileged_userns=0`) for the whole run, and restore 1 at teardown. The user approved this.
  - It has flipped back by itself before, so check it every hour.
- **Lanes:**
  - Three lanes of 2 CPUs each (`taskset -c 0-1`, `2-3`, `4-5`). CPUs 6–7 are left for the sampler, the driver and agents.
  - Don't start a case while `MemAvailable` is below 2.5 GB.

### 4.2 Codespace (x86-64, the first choice)

- **Billing:** charged to wan9chi personally.
  - On 12-12 no compute had been used this month (only 2.5 GB-months of storage from an old codespace on `wan9chi/fspy`; leave that one alone).
  - The free quota is at least 120 core-hours a month. This codespace uses 4 per hour.
  - Read usage with `gh api '/users/wan9chi/settings/billing/usage?year=2026&month=12'` (products matching `odespace`). Check it every 2 hours.
  - When compute for the month passes 100 core-hours, move the remaining x86-64 work to Actions (§4.3).
- **Machine:** `standardLinux32gb` (4 CPUs, 16 GB RAM, 32 GB disk), the only type offered.
- **Source repo:** `wan9chi/fspy-linux-exp`, branch `main`.
  - Its devcontainer is Ubuntu 24.04 with the `sshd`, `node` (24) and `rust` (minimal) features.
  - rustup installs vite-task's nightly toolchain on the first build.
- **Commands:**
  - Create: `gh codespace create -R wan9chi/fspy-linux-exp -b main -m standardLinux32gb --idle-timeout 240m --retention-period 72h --display-name fspy-exp`.
  - Access: `gh codespace ssh -c <name> -- '<cmd>'`.
  - Copy files: `gh codespace cp`.
  - If `ssh` fails because no SSH server is running, rebuild the container once (`gh codespace rebuild`). Then fall back to Actions.
- **Lanes:** two of 2 CPUs each. Delete each repo once its cases finish, because the disk is only 32 GB.
- **Idle timeout:** running processes don't count as activity. The Mac-side keepalive (§5) connects every 10 minutes and restarts the lanes if the codespace stopped. Lanes resume from their markers.
- **Hitting the limit:** switch the x86-64 work to Actions (§4.3) and don't retry further if either happens:
  - `create`, `ssh` or `start` fails with a message about billing, spending limit or quota.
  - The codespace fails to start twice within 15 minutes.
- **Chromium:** a container can't change sysctls. Chromium-sandbox cases that fail untracked there are `ENV_FAIL`.

### 4.3 GitHub Actions (x86-64 fallback)

- **Repo:** public `wan9chi/fspy-linux-exp`, already created and cloned at `$EXP/public`. Add the harness, the queue file and the workflow to it. No secrets.
- **Workflow `exp.yml`** (`workflow_dispatch`, inputs `shards`, `budget_minutes`, `queue_offset`):
  - **Job `build`** (ubuntu-24.04):
    1. Check out `voidzero-dev/vite-task` at NEW and at BASE.
    2. Build both release `fspy-cli` binaries.
    3. Upload them as an artifact.
  - **Job `run`** (matrix of shards 1..N, ubuntu-24.04, `timeout-minutes: 355`):
    1. `sudo sysctl -w kernel.apparmor_restrict_unprivileged_userns=0`.
    2. Download the binaries.
    3. `harness/lane.sh --shard i/N --budget-minutes <budget>`.
    4. Upload `results-<i>` with the per-case directories, CSVs gzipped.
- **Limits:** public-repo runners have 4 vCPUs and 16 GB, free minutes, at most 20 concurrent jobs, and a 6-hour cap per job. Use 8 shards × 300 minutes, and start a second wave if x86-64 still has time budget.
- **Collecting results:** run `gh run watch <id>` in the background, then `gh run download <id> -D results/gha/<id>`.
- **Repo choice:** x86-64 takes the same queue from the top, so the first repos run on both architectures, and then carries on with its own share.

## 5. Phases

| Phase | Time | What |
|---|---|---|
| P0 Setup | ~1.5 h | Environments, binaries, harness, smoke tests. |
| P1 Queue | ~0.5 h | Build the queue; runs alongside P0. |
| P2 Soak | at least 8 h | All lanes. |
| P3 Timing | ~1.5 h | VM only, nothing else running. |
| P4 Cache end to end | ~1 h | 15 repos. |
| P5 Triage and report | 1–2 h | Write `REPORT.md`. |
| P6 Teardown | 0.5 h | Clean up. |

Total: about 13–15 hours.

### P0 Setup

1. **Home directory:**
   - `$EXP` (with `PLAN.md`) and `public/` already exist.
   - Start `LOG.md` (timeline), `DECISIONS.md`, and `state.json` (phase and start times; always read times from here, never from memory).
2. **Keep the Mac awake:** call `mcp__ccd_host__request_keep_awake`.
3. **VM:**
   1. Cleanup and swap, per the decisions.
   2. Set the userns sysctl, per the decision.
   3. Tools: Node 20 and 22, corepack, Bun, and `python3`.
   4. NEW and BASE sources, then the binaries.
   5. Smoke test:
      - Run `~/edge-research/verify/v.sh` with `NEW` and `MAIN` pointing at the fresh binaries. The new binary must pass owntrap, firefox, dotnet, pyinstaller, appimage and the 500-spawn row. main may fail some; that's known.
      - Then run 3 repos from the top of the queue end to end.
4. **Harness:** write it in `$EXP/harness` and sync it to every environment:
   - `prep.sh`: clone, set up, discover cases.
   - `case.sh`: the four runs.
   - `sampler.py`.
   - `lane.sh`: pulls repos from the queue under `flock queue.lock`, and writes per-repo `done` or `fail` markers so a restart resumes.
   - `analyze.py`: per-case JSON plus a global CSV.
   - `summary.py`: a progress and anomaly digest.
   - `clean-repo.sh`.
   - `keepalive.sh`: runs on the Mac, started with `nohup`.
5. **x86-64:** create the codespace (or set up Actions), install tools, build the binaries, run a smoke test.

### P1 Queue

`queue.py` turns the dataset into an ordered `queue.jsonl` with `repo`, `commit`, `category`, `stars` and `monorepo`. Cases are discovered after cloning (§2.3).

### P2 Soak

- **Start:** launch the lanes with `nohup setsid`, one log per lane. The soak clock starts with the first case.
- **When to stop:**
  - Lanes keep taking repos until 8 hours have passed, then finish their current repo and stop.
  - If the queue runs out early, add category 3 next. After that, rerun the top 30 caching repos on Node 22 and label that pass 2.
- **Every 30 minutes** (a Monitor that you re-arm):
  1. Run `summary.py` and append the result to `LOG.md`: repos done and failed per lane, cases per class, new anomalies, disk and memory.
  2. Restart dead lanes.
  3. Sync results to `$EXP/results/{vm,cs,gha}` with rsync and `gh codespace cp`.
- **Anomalies:** triage them as they appear (§6); don't wait for the end.
- **Guards:**
  - Free disk below 6 GB in the VM: pause the lanes, prune (`pnpm store prune`, delete finished repos), then resume.
  - More than 70% `ENV_FAIL` among the last 10 repos in a lane: stop that lane, fix the harness, resume.

### P3 Timing (VM only, quiet machine)

1. Stop all lanes and agents.
2. Pick 60 passing cases with untracked runs of at least 5 s, stratified by duration and package manager. Prepare those repos again.
3. For each case: one warm-up untracked run, then 5 rounds (3 if untracked takes over 60 s) of untracked, new and main in rotating order.
4. Report:
   - Per case, median ratios of new/untracked, main/untracked and new/main.
   - Overall, geometric means and p90.

### P4 Cache end to end

**The preview build.** The stack session (the one that wrote this plan) builds the vite-plus preview containing NEW. You only wait for it and install it.

- **How it's made, for reference:**
  1. PR voidzero-dev/vite-plus#3113 is a "do not merge" PR that exists to publish vite-plus builds pointing at an unreleased vite-task.
  2. Its branch gets vite-plus `main` merged in.
  3. The `rev` of every `vite-task.git` dependency in `Cargo.toml` becomes NEW, followed by `cargo update`.
  4. `crates/vp_command` is adapted to the new fspy API: `Command::spawn()` returns a child and a `Tracker`; wait on the child, then call `tracker.finish()`.
  5. After the push, the `preview-build` label is removed and re-added; only a `labeled` event starts a build.
  6. The build publishes to `https://registry-bridge.viteplus.dev` under version `0.0.0-commit.<PR head SHA>`. A sticky comment on the PR lists the versions and per-package-manager install instructions.
- **Waiting:**
  1. When P4 starts, read the PR: `gh pr view 3113 -R voidzero-dev/vite-plus --json headRefOid,commits,comments`.
  2. The build is the right one if the head commit's message mentions `e6699521`.
  3. Poll `https://registry-bridge.viteplus.dev/vite-plus/0.0.0-commit.<headRefOid>` and `.../@voidzero-dev/vite-plus-core/0.0.0-commit.<headRefOid>` until both return 200, every 10 minutes.
  4. If it isn't published when P4 is due, do P5 triage first, and keep polling for up to 3 hours.
  5. If it's still missing, use the `vt` fallback below and say so in the report.
- **Installing it in a repo:**
  - pnpm with a catalog: set the catalog's `vite-plus` to `0.0.0-commit.<sha>`. If the repo aliases `vite` to the core package, also set `vite` to `npm:@voidzero-dev/vite-plus-core@0.0.0-commit.<sha>`. Otherwise use `pnpm.overrides`.
  - npm and Yarn: use `overrides` or `resolutions`.
  - Set the registry to the bridge for the install (`npm_config_registry=https://registry-bridge.viteplus.dev`; pnpm reads the same variable) and install without a frozen lockfile.
  - If the repo has `trustPolicy: no-downgrade`, add `vite-plus` and `'@voidzero-dev/*'` to `trustPolicyExclude`. Bridge builds have no provenance, and without the `@voidzero-dev/*` entry pnpm silently skips the platform binding, so `vp` fails with "Cannot find native binding".
  - Check that `node_modules/.bin/vp --version` runs before using the repo.

**The check**, on 15 caching-category repos that passed P2:

1. Install the preview build as above.
2. Run 1: `vp run <case>` without `--no-cache`. Expect the tasks to execute.
3. Run 2: expect every task to hit the cache.
4. Append a comment to a source file that run 1 recorded as read. Expect that task and its dependents to miss.
5. Create a new file in an unrelated directory. Expect every task to hit.
6. An unexpected hit is a false hit, which blocks release. An unexpected miss is a false miss; explain it.

`vp run --last-details` and `-v` show why a task hit or missed.

**Without the preview build:** do the same steps with `vt-new`. Add a root `vite-task.json` containing `{ "cache": true }` and run package.json scripts with `vt run <script>` (check `vt run --help` for the syntax). Compare with `vt-main`.

### P5 Triage and report

Write `$EXP/REPORT.md` with:
- A verdict for each criterion in §7, with numbers.
- Cases per architecture and per class.
- Blockers, each with a repro command.
- `MISS` and `EXTRA` pattern groups with explanations.
- The overhead table and the `MAPS` results.
- The top reasons for `ENV_FAIL`.
- Coverage gaps.
- Every repo with its commit.

### P6 Teardown

1. Stop the lanes, the keepalive and the Monitors.
2. VM:
   - Set the userns sysctl back to 1.
   - Delete the repo clones, keeping the results.
   - Leave the VM running.
3. Delete the codespace. Keep `wan9chi/fspy-linux-exp`.
4. Finish with `mcp__ccd_turn__wrap_up`, giving the verdict.

## 5a. Running unattended

- **Everything that must keep running runs outside the session:**
  - Lanes run under `nohup setsid` in the VM and the codespace.
  - The Mac-side `keepalive.sh` runs under `nohup` and writes `keepalive.log`.
  - If the session dies or hits a usage limit, the lanes keep going. A resumed session reads `state.json` and `LOG.md`, then continues.
- **Watching:** use Monitors (re-armed every 30 minutes). Every filter must match failures as well as progress:
  - a lane died
  - disk is low
  - a new `BREAK`, `CRASH_SIG` or `MISS` group appeared
  - the codespace stopped
  - a phase deadline passed
- **Long commands** run in the background.

## 6. Subagents

Use the Agent tool, at most 3 at a time. Don't use the Workflow tool; the user hasn't opted in.

- **Fixer** (at most 2 at a time): for repos in the top 60 of the queue that ended in `ENV_FAIL`.
  - Read the repo's CI workflow and find the missing setup: Node version, a prerequisite build, an environment variable, a system package.
  - Write `overrides/<owner>__<repo>.sh`, test it untracked once, and put the repo back in the queue.
  - Spend at most 20 minutes per repo and never run tracked modes.
- **Triage** (one per anomaly group):
  1. Re-run the single failing case.
  2. Run `strace -f -e trace=file,process` on the untracked run to confirm whether the path is really accessed.
  3. Classify the result as a tracker bug (blocker), a false positive in main, nondeterminism, or the environment.
  4. Write `findings/<id>.txt` with a repro command.
  5. The driver re-checks every blocker itself.
- **Every brief includes:**
  - this plan's path and the agent's exact task
  - the VM access line
  - the forbidden actions from §0
  - where to write output

## 7. Release criteria

1. No `BREAK` or `CRASH_SIG` caused by the new backend.
2. Every `MISS` explained: a false positive in main, nondeterminism, or a known out-of-scope case.
3. P3 overhead: geometric mean of new/main at most 1.10, and no case above 1.25.
4. No `MAPS` growth.
5. P4: no false hits, and every false miss explained.
6. At least 30 passing repos on each of aarch64 and x86-64.

Gaps to state in the report:
- Kernels other than the VM's 7.0 and the codespace or Actions kernels.
- Distributions other than those environments.
- musl and Alpine, which aren't in this JS-focused round.

## 8. Known context (don't re-report)

- When a directory shadows a command in PATH, exec misreports the error. main does the same.
- Opens with `O_DIRECTORY` aren't recorded (#991). main behaves the same.
- Setuid and binfmt_misc are out of scope.
- Paths that can't be resolved are ignored.
- The stack fixes these, so if they show up again they are regressions:
  - `/proc/self/exe` naming the launcher (fix D)
  - the program's own seccomp filter being disturbed (fix A)
  - seccomp filters synced to every thread: the tracker now rejects them with `EINVAL`, as an older kernel does (#1104)
  - mappings left behind by vfork-style spawns (fix B)
- Chromium may need filters synced to every thread. If Chromium-sandbox cases break only in new, that's the #1104 behaviour, and it's a blocker to report.

## Pre-flight answers

The user approved all of these on 2026-12-12:

1. **Permissions:** the executing session runs in bypass-permissions mode.
2. **The Mac:** stays plugged in and on its usual network. Still call keep-awake.
3. **Chromium sandbox:** set `kernel.apparmor_restrict_unprivileged_userns=0` in the VM for the whole run, and restore 1 at teardown.
4. **Public repo:** `wan9chi/fspy-linux-exp` was created up front (devcontainer only). The codespace is created from it, and it's also the Actions fallback.
5. **Quota visibility:** `gh` has the `user` permission, so Codespaces usage is readable.
6. **Preview build:** the stack session builds the vite-plus preview containing NEW through voidzero-dev/vite-plus#3113. You wait for it in P4.
7. **VM disk:** old cargo build directories were deleted; 34 GB is free.
8. **VM use:** the VM is reserved for this experiment. The stack session won't use it during the run.

## Executor notes (for a resumed session; added 2026-12-12 by the executing session)

- Read `state.json`, the tail of `LOG.md`, `DECISIONS.md` and `keepalive.log` first. Times are UTC.
- Mac helpers in `bin/`: `vm '<cmd>'` (VM ssh, stdin from /dev/null), `sync-vm` (harness+queue+overrides → VM), `sync-cs` (→ codespace), `keepalive.sh` (nohup, pid in `keepalive.pid`; stop with `touch KEEPALIVE_STOP`), `watch.sh` (Monitor event stream; re-arm every 30 min).
- Flags on the Mac: `WANT_VM`, `WANT_CS` (keepalive restarts dead lanes), `USERNS_ZERO` (keepalive re-applies sysctl 0), `CS_FAILED` (keepalive gave up on the codespace → use Actions).
- Machines: VM `~/exp` (lanes l1 l2 l3, driver CPUs 6-7), codespace `fspy-exp-645p5rjw56fgpq` `~/exp` (lanes c1 c2; heavy dirs symlinked into /tmp). Each has `machine.json`, `queue.jsonl`, `claims.jsonl`, `results/<owner>__<repo>/`, `logs/lane-*.log`, control files `STOP`, `PAUSE`, `deadline`, `WANT_LANES`.
- Harness entry points (public repo `harness/`): `lane.py run|prep|case|trace`, `lanes-ctl.sh status|ensure`, `kill-lane.sh L`, `summary.py`, `groups.py RESULTS`, `analyze.py aggregate OUT RESULTS... | case DIR`, `triage-dirs.sh SLUG CASE` (strace check of ReadDir>Read), `timing.py select|run|report` (P3).
- Results sync to `results/{vm,cs}` (keepalive every 30 min). Smoke results (not counted) in VM `~/exp/smoke/`.
- Triage repo copies use lane `t1` and `EXP_RESULTS=~/exp/triage/results` so official results are never overwritten.

## Preview build status (added by the stack session, 2026-12-12)

PUBLISHED-PREVIEW: `vite-plus@0.0.0-commit.0f3dcd277e88d2c5254a39062a56ebf2341e02f5` is on `https://registry-bridge.viteplus.dev`. The `vite` dependency is `npm:@voidzero-dev/vite-plus-core@0.0.0-commit.0f3dcd277e88d2c5254a39062a56ebf2341e02f5`, and the Linux bindings `@voidzero-dev/vite-plus-linux-{arm64,x64}-{gnu,musl}` are published at the same version. It's vite-plus main (7c4814b21) plus vite-task NEW (e6699521). PR #3113's head is `0f3dcd277e88d2c5254a39062a56ebf2341e02f5`. P4 doesn't need to wait.
