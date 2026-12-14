# Gate A on aarch64, NEW3 (`fb9b87d8`) vs NEW2 (`03fbfbff`)

- **VM:** `rwo`, aarch64, Linux 7.0.0-48-generic, Ubuntu 26.04, glibc 2.43, Node 24.21.0. Run 2026-12-13 08:39–08:53Z.
- **Builds (VM `~/exp/r2/bin/BUILDS.txt`):**
  - `fspy-cli-new3`: gnu, sha256 `4129056172ad04ef…`
  - `fspy-cli-new3-musl`: aarch64 musl, static, `5186b98bdb712efd…`
  - built with `~/exp/r2/vm/build-cli.sh new3 fb9b87d8… [aarch64-unknown-linux-musl]`
- **Reference:** NEW2 (`fspy-cli-new2`, `f33011456f03751b…`).
- **A2's vt_bin e2e:** ran on one `ubuntu-24.04-arm` Actions job (Neoverse-N2, kernel 7.0.0-1020-azure, glibc 2.39), to keep `rwo`'s disk free (decisions-new3-vm.md). The public workflow is `a2-arm-new3.yml`, run 49089907704.
- **Scripts:** copies of vm-gateA's in VM `~/exp/r2/new3vm/` (modes untracked, main, NEW2, NEW3); copies and logs are in `vm-logs/`.

| Item | Modes | Outcome | NEW3 vs NEW2 | Verdict |
|---|---|---|---|---|
| A1: B6 C repro ×3 | untracked, main, NEW1, NEW2, NEW3, NEW3-musl | `ok` 3/3 in every mode except NEW1, which gets SIGSEGV 3/3 (trigger confirmed) | same | **PASS** |
| A2: fspy suites, `--include-ignored` (VM) | NEW3 | 263 passed, 1 failed. `altstack.rs` **7/7**, including #1117's 4 new tests: `spawn_from_thread_without_alternate_stack`, `onstack_handler_without_alternate_stack`, `query_without_alternate_stack`, `register_from_handler_on_autodisarm_stack`. `proc_identity.rs` 7/7. The one failure, `exec_elf::echo_matches_kernel_exec`, is the known uutils `/bin/echo` environment issue, the same as NEW2 and NEW1 (it passes on Actions, which has GNU coreutils) | NEW2: 259/1; the 4 extra are the new altstack tests | **PASS** |
| A2: release ELF loader tests (VM) | NEW3 | 11 passed, 1 failed (the same echo test) | same | **PASS** |
| A2: #1118 launcher-write test (VM) | NEW3 | `cargo test -p vt_materialized_artifact`: 4/4, including `executable_runs_while_a_process_forked_during_the_write_lives`, plus 5 extra reruns of that test, 5/5 | new test | **PASS** |
| A2: fspy suites + release ELF + vt_bin e2e (Actions arm64) | NEW3 | fspy 264/0; release ELF 12/0; e2e **318/0**, ignored included. `jest_worker_threads_swc_plugin`, `ps_list_finds_started_process`, `constrained_dev_shm` and both `vitest_browser_*` (Firefox sandbox) ok | NEW2 on VM: e2e 318/0 | **PASS** |
| A2: `altstack.rs` + `proc_identity.rs` | NEW3 | 7/7 + 7/7 on the VM and on Actions | | **PASS** |
| A4: Jest, Next 16.4.6 (Wasmtime plugin) | untracked 3, main 3, NEW2 3, **NEW3 20**, NEW1 3 | ok 3/3/3, **NEW3 ok 20/20**, NEW1 SIGSEGV 3/3. Plugin applied in every ok run | same | **PASS** |
| A4: Jest, Next 15.5.29 (Wasmer) | same counts | ok 3/3/3, **NEW3 ok 20/20**, NEW1 SIGSEGV 3/3 | same | **PASS** |
| A4: `next build`, plugin + 12 s page | untracked 1, main 1, NEW2 1, **NEW3 3**, NEW1 1 | exit 0, 4/4 pages, 13.7 s (untracked, main, NEW2). **NEW3 exit 0 ×3**, 14.5/15.5/13.8 s, 4/4 pages. NEW1 SIGSEGV at 13.2 s, 3/4 pages | same | **PASS** |
| A6: B4 identity table | untracked, main, NEW2, NEW3 | NEW3's traced-observer rows match untracked: exe, comm/stat/ps, `pgrep -x`, pidof (name and path), killall (name and path), palot scan, `process.title` → `"my-title"`, `FSPY_LAUNCH` 0, sibling-exe exec rc 0, ps-list 9 found. The untracked observer sees exe = launcher (D1), with comm `csleep` and cmdline correct | NEW2 and NEW3 output identical apart from the launcher file name | **PASS** |
| A9: earlier fixes, 3 runs | untracked, NEW2, NEW3, main | NEW3 rows as NEW2 in all 3 runs, see below. main fails Chromium (main-only preload issue, as before) | identical apart from pids, launcher hash and maps at start | **PASS** |
| A12: `noexec` TMPDIR (fspy-cli) | untracked, main, NEW2, NEW3 | NEW3 exits rc 1 at once (0.00 s) for `/bin/true` and node with **`Error: underlying os error: Permission denied (os error 13)`**, the exact NEW2 message. main runs untracked with the ld.so preload warning. With an exec-allowed TMPDIR, all modes run (NEW3: 5 and 30 accesses, as NEW2). Unmounted afterwards | same message | **PASS** (fspy-cli part) |

## A9 per row (each in 3/3 runs; `vm-logs/a9-run{1,2,3}.log`)
| row | untracked | NEW2 | NEW3 | main |
|---|---|---|---|---|
| owntrap (own seccomp trap) | handler ran, ret 4242 / -1 | same | same | same |
| Playwright Firefox (TSYNC fallback) | CONTENT js-ran | same | same | same |
| Chromium 1248 + headless shell, sandbox on | CONTENT; renderer in its own userns | same (filters +1) | same as NEW2 | fails (main-only) |
| TSYNC | EFAULT / 0 / 0 | **EINVAL / EINVAL / 0** (#1104) | same as NEW2 | as untracked |
| dotnet `--list-runtimes`, PyInstaller, AppImage | ok | ok | ok | ok |
| `/proc/self/exe` (selfexe) | 14 lines | 15 lines, same 6-line diff (pids; the `O_PATH|O_NOFOLLOW` readlinkat shows the launcher, as with NEW2) | same as NEW2 | 5-line diff |
| ELOOP for NOFOLLOW exec | ELOOP, exit 7 | same | same | same |
| comm via `pgrep -x` | found | found | found | found |
| 500 posix_spawns, maps | 17 → 17 | 33–34 → 36–37 | **32 → 36** | 26 → 28 |

The only NEW3-vs-NEW2 difference in A9 is about 2 fewer maps before the first spawn, which matches the #1106 rework
(the initial thread no longer gets a pre-installed stack). Maps stay flat over 500 spawns: no vfork leak. Informational
row E (`execstack` tunable): NEW2 and NEW3 both stop with glibc's "cannot enable executable stack" (exit 127) while
untracked and main run, unchanged from round 2.

## Not in this lane
A3, A5, A7, A8, A10, A11 and A13, and A12's preview `vp run` part, belong to other agents.

## Files
`vm-logs/`:
- A1: `a1.log`
- A6: `a6.log`
- A9: `a9-run{1,2,3}.log`
- A12: `a12.log`
- A4: `a4/run.log` (+ `run-new1.log`)
- A2: `a2-fspy.log`, `a2-elf-release.log`, `a2-vma.log` (+ scripts)

`a2-arm-gha/`: Actions logs, gzipped, plus `machine.txt` and `exits.txt`.
