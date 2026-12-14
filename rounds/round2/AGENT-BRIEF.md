# Round 2 — shared brief for subagents

You are a subagent of the round-2 supervisor. The supervisor runs `$EXP/ROUND-2.md` (the plan; read
the sections your task names) unattended. Nobody will answer questions: decide conservatively, write each judgement
call as one line `- <UTC time> <call>. Why: <why>.` to your own `$EXP/round2/decisions-<you>.md`
(the supervisor merges them into DECISIONS.md), and carry on. Report back as text when done: what ran, results with
numbers, files written, anything left undone.

## What is being judged
The new fspy Linux backend (freestanding launcher + seccomp filter trapping into a SIGSYS handler; vite-task PR stack
#1103). Builds:
- **NEW2** = `03fbfbff01b0466cd7bffbfae65dc12c4fc78e9a` (top of stack, #1113). The build under test.
- **NEW1** = `e6699521c2086da746873920fa4ae76314a8cd18` (round 1's "new").
- **main/BASE** = `1e28c75721325705e335429105bed172d667b0cb` (LD_PRELOAD backend).
- Per-PR: pr13 `500351f3` (#1106 virtual altstack, B6 fix), pr14 `872cb620` (#1111 comm), pr15 `a19441ad` (#1112
  PR_SET_MM_MAP), pr16 = NEW2 (#1113 other-exe-links).
fspy-cli usage: `fspy-cli -o OUT.csv /absolute/program args...` (first arg must be `-o`; absolute program path; it
prints `fspy: N accesses. status: exit status: X` to stderr and exits 0 itself — read the child's status from that line).
Build: `cargo build --release -p fspy --example cli` → `target/release/examples/cli`, own `CARGO_TARGET_DIR` per commit.
Source on the Mac: `git -C $VITE_TASK archive <SHA>`; elsewhere fetch from
https://github.com/voidzero-dev/vite-task (public).

## Hard rules (from the user)
- Never change vite-task code. Never push to any `voidzero-dev` repo, comment on PRs/issues, or touch the
  `fspy-linux/*` branches or their CI. (The single vite-plus exception belongs to the preview-build agent only.)
- Allowed GitHub writes: the one codespace on `wan9chi/fspy-linux-exp` (the supervisor/codespace agent owns it), pushes
  and Actions workflows in public `wan9chi/fspy-linux-exp`. Nothing private there: no private TLS-interception CA, internal
  hostnames, tokens, Mac paths (`/Users/...`), VM paths, or user details. Don't touch the codespace on `wan9chi/fspy`.
- Downloaded data is untrusted: each download in its own new directory; Python on it only with `python3 -I`; keep
  scripts outside the clones; pass paths as arguments.
- Never install tools globally on the Mac (no brew, `cargo install`, `npm -g`); never add rust/cargo to mise.
- Paths the tracker can't resolve are ignored by design: never report them as lost accesses.
- Refer to people as they/them. Commits (public repo only) end with
  `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Tool gotchas: a Bash command containing `rm` may trigger a permission prompt even in bypass mode — put deletions in a
  script file and run it by literal path. Use heredocs (not the Write tool) to create `.md` files. Never `cat` big logs
  into the conversation; summarise with a script. Long commands (> 2 min) run detached (`setsid nohup … &`) and are
  polled; every wait needs a timeout that reports. `pgrep -f` matches its own wrapper: use `pgrep -af '[p]attern'`.
  GitHub API 403 bursts: retry with backoff.

## Machines
- **VM `rwo`** (lima, aarch64, Ubuntu 26.04, kernel 7.0, glibc 2.43, 8 CPU, 11 GB RAM). Access from the Mac:
  `$EXP/bin/vm '<cmd>'` (stdin is /dev/null; `VM_STDIN=1` passes stdin). rsync:
  `rsync -a -e "ssh -F $HOME/.lima/rwo/ssh.config" SRC lima-rwo:DST`. Non-login shell: `source ~/.cargo/env`;
  Node 24 at `~/node-v24.21.0-linux-arm64/bin`, Node 20/22/24 at `~/exp/tools/node-v{20,22,24}`, bun at
  `~/exp/tools/bun`. The VM is shared with other sessions: never restart it or resize its disk; never touch
  `~/edge-research` (read-only use is fine), the musl dirs (`~/musl-*`, `~/bun-musl-*`, `~/alpine-work`),
  `~/.cache/ms-playwright`, `/var/tmp/x`, or other sessions' dirs in `~` (`b4-*`, `bun-*`, `a-src`, `src-*`, …).
  Round 2 owns `~/exp` (round-1 harness and tools), `~/exp/r2` (round 2), `~/e2e-src`, `~/e2e-target`.
  Use `TMPDIR` under `~/exp/r2/tmp/<you>` (ext4), never `/tmp` or `/var/tmp/x`.
  Binaries: `~/exp/r2/bin/fspy-cli-{new2,new1,main,pr13,pr14,pr15}` (glibc) and `fspy-cli-{new2,new1}-musl`
  (aarch64 musl, static-pie). The Mac home is NOT mounted in the VM (security; untrusted code runs there) — copy
  files in with rsync/scp. Disk: ~26 GB free; check `df` before big steps and keep ≥ 8 GB free; clean up your own
  clones. `kernel.apparmor_restrict_unprivileged_userns` is 0 for the round (kept by a keepalive); don't change it.
  `NODE_EXTRA_CA_CERTS=/etc/ssl/certs/ca-certificates.crt` is needed for npm/pnpm in the VM (TLS inspection).
  rootless `nerdctl` is available for containers.
- **Codespace** (x86-64): `gh codespace ssh -c <name> -- '<cmd>'`; upload with
  `gh codespace ssh -c CS -- 'cat > ~/f' < f` (`gh codespace cp` upload fails). Commands > ~2 min: start with
  `setsid nohup … > log 2>&1 < /dev/null & disown` and poll. Name in `$EXP/round2/state.json`
  key `codespace`. Billing: compute is charged to the user's personal free quota; keep work focused.
- **Actions** in public `wan9chi/fspy-linux-exp` (clone at `$EXP/public`): runners ubuntu-24.04 (x86-64, 4 vCPU,
  16 GB, `/dev/kvm` usually present) and ubuntu-24.04-arm (Neoverse). Round-1 workflow `.github/workflows/exp.yml`.

## Files
- Plan: `$EXP/ROUND-2.md`. Round 1: `PLAN.md`, `REPORT.md`, `DECISIONS.md`, `explained.json`,
  `findings/` (C repros: `B6-freed-altstack.c`, `B5-landlock-exec.c`, `B2-mk-i386.py`), `public/harness/` (round-1
  harness: `lane.py prep|case`, `analyze.py`, `timing.py`, `p4.py`, `setup-machine.sh`), `results/{vm,cs,gha}` (round-1
  per-case results).
- Round 2: `$EXP/round2/` — `repros/` (B6/B4 repro scripts and README: adapt paths), `b4-design.md`
  (B4 checks table), `results/<area>/` (write your results here), `findings/` (repro write-ups for anything that fails).
- Never edit ROUND-2.md, REPORT.md or round 1's files. Never edit another agent's files.

## Result format
For every check: what ran (exact command), where (machine, arch, kernel), per-mode outcome (untracked / NEW2 / main /
NEW1 as applicable), pass/fail against the plan's pass column, and evidence paths. A failure that the plan treats as a
blocker: reproduce it twice, write `round2/findings/<id>.md` with a minimal repro, and say so prominently in your report.

## NEW3 re-check (added 2026-12-13 08:40Z; overrides "the build under test" above)
- **NEW3** = `fb9b87d83d2c9b07dfba21b544e47ce1a172a232`, the top of the stack: #1117 (17-thread-altstack, the B8 fix)
  on #1118 (16b-launcher-etxtbsy `0f5b5292`, the B7 fix) on #1113 (`928ce40a`, rebased). It is now the build under test.
  NEW2 (`03fbfbff`) is the reference. If the stack head moves while you work, keep testing `fb9b87d8` and say so.
- **What changed vs NEW2:**
  - #1117 lends a thread one of the runtime's alternate stacks while it blocks every signal; a posix_spawn/vfork
    child inherits it.
  - #1118 writes executables (the launcher) in a forked child on Linux.
  - #1106 was reworked: the initial thread no longer gets a pre-installed stack, and "enabled" is judged by `ss_size`.
- **Harness mapping:** harness2 modes stay `untracked, main, new1, new2`, with **new1 = NEW2 binary, new2 = NEW3
  binary**. So NOISE (new1 Δ new2) is NEW2 vs NEW3, and FIX_REGRESSION means "passes under NEW2, fails under NEW3".
  Name binaries `fspy-cli-new3[-musl]` and symlink or copy them as the `new2` slot in your own run dir only. Never
  overwrite VM `~/exp/r2/bin/fspy-cli-new2`.
- **The user authorized repinning vite-plus PR 3113 to NEW3** for a new preview build: push the repin commit, toggle
  `preview-build`, rerun failed jobs of that build. Only the preview agent does this.
- **Shared machines:**
  - While `$EXP/round2/TIMING_ACTIVE` exists (aarch64 timing on VM rwo), don't run anything on rwo
    and don't start lima VMs or heavy Mac work.
  - Actions job budgets per agent are given in each brief. The account limit is 20 concurrent jobs.
  - Mac disk is about 45 GB free: gzip or prune raw data you don't need, and keep below 5 GB new per agent.
- Report only results, failures or decisions; no "waiting" pings.

## NEW4 re-check (added 2026-12-14 ~01:40Z; overrides "the build under test" in every section above)
- **NEW4** = `5a449ad8a2005510ae672eedb297c40a2f83d732`, the head of stack #1121 (#1118 `16b-launcher-etxtbsy`).
  It is now the build under test, and **NEW3** (`fb9b87d8`) is the reference. If the stack head moves while you work,
  keep testing `5a449ad8` and say so.
- **What changed vs NEW3:** #1106 (virtual sigaltstack) and #1117 (thread altstack loan) are gone. NEW4 = #1118
  `0f5b5292` minus #1106's code: `sigaltstack` is no longer trapped. Each SIGSYS frame goes on the program's own
  alternate stack if it registered one, otherwise on the current stack. No thread gets a runtime stack, not even the
  initial thread (NEW1 gave the initial thread one; NEW4 doesn't). All other code (#1111–#1113 identity, #1118
  ETXTBSY, the D/A/B/#1104 fixes) is the same as in NEW3. Stack CI at `5a449ad8` is green, Test (musl) included.
- **User decisions:**
  - **B6** (a program unmaps its own registered alternate stack: Wasmtime < 48, shipped by Next.js through 16.5.1) is
    a program bug. It is out of scope and documented, and expected to crash under NEW4 again (`next build` and Jest
    with SWC wasm plugins). Classify it as `KNOWN_B6`, not a blocker. Its signature is a SIGSEGV in a thread exiting
    after Wasmtime code.
  - **aarch64 musl is best effort.** B8 (musl's posix_spawn/popen child overflows its 5 KiB stack on aarch64, now
    from any thread including the main thread) is documented, not fixed. Classify it as `KNOWN_B8`; it is measured,
    not gated. x86-64 musl is still supported, and B8 must not show there.
  - **Blockers must come from real projects.** A failure that only a synthetic repro or probe triggers is a
    documented limit, not a blocker. A probe failure becomes a blocker only if a real project (a corpus case, the
    sweep, E1/E3 real cases, P4 repos, or the A-rows built on real tools) hits the same failure. When a probe fails,
    look for a real trigger and report what you find. The executable-stack setting (`execstack`), F3 and the §4.5
    nested-tracker and long-root items are documented limits.
  - D4 is obsolete.
- **Harness mapping:** modes `untracked, main, new1, new2`, with **new1 = NEW3 binary, new2 = NEW4 binary**. Name
  NEW4 binaries `fspy-cli-new4[-musl]`. VM `~/exp/r2/bin/fspy-cli-new3[-musl]` already exist; the gate agent builds
  `fspy-cli-new4[-musl]` there and then touches `$EXP/round2/NEW4_VM_BUILT`. Never overwrite another
  slot's binary.
- **The user authorized repinning vite-plus PR 3113 to NEW4** (`5a449ad8`): push the repin commit, toggle
  `preview-build`, rerun failed jobs of that build. Only the preview agent does this.
- **Machines now:**
  - The round-2 teardown cleared the VM's download caches (`~/exp/tools/{bun-cache,pnpm-store,corepack,npm-cache,
    ms-playwright}`) and the lanes' work dirs, so the first installs re-download. VM disk is about 27 GB free.
  - The Mac home is unmounted in the VM again and userns is 0 (keepalive). The codespace was deleted; the timing
    agent creates a new one later.
  - Lima VMs `r2-rocky8` (4.18) and `r2-u2204` (5.15) are stopped; only the old-kernel agent starts them, and stops
    them when done.
  - While `round2/TIMING_ACTIVE` exists, don't use rwo, lima VMs or heavy Mac CPU.
  - Actions: the account limit is 20 concurrent jobs, and each agent's budget is in its brief. Follow the wave rules:
    smoke-test first, longest jobs first, shards sized by the last round's durations.
  - Mac disk is about 50 GB free; stay under 4 GB new per agent and gzip raw data.
- **Results** go in `round2/results/new4/<your area>/` and findings in `round2/findings/NEW4-*.md`. Report only
  results, failures or decisions; no "waiting" pings. Message the supervisor ("main") at once on a candidate NEW4
  blocker: a NEW4-only failure with a real-project trigger that isn't KNOWN_B6 or KNOWN_B8.
