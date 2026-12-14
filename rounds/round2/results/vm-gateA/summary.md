# Gate A on aarch64 (VM `rwo`) — vm-gateA

Machine: lima VM `rwo`, aarch64, Ubuntu 26.04, Linux 7.0.0-48-generic, glibc 2.43. Builds: `~/exp/r2/bin/fspy-cli-*`
(NEW2 `03fbfbff`, NEW1 `e6699521`, main `1e28c757`, pr13 `500351f3`, pr14 `872cb620`, pr15 `a19441ad`).
Run 2026-12-12 16:40–17:00 UTC.

| Item | Modes | Outcome | Pass/fail |
|---|---|---|---|
| A1 B6 C repro | untracked, main, NEW1, pr13, NEW2 (3× each) | `ok` 3/3 everywhere except NEW1 SIGSEGV 3/3 | PASS |
| A2 fspy suites + vt_bin e2e (`--include-ignored`) at NEW2 | NEW2 | fspy* 259 pass / 1 fail; elf loader release 11/1; e2e 318/0. The one failure, `echo_matches_kernel_exec`, fails the same way at NEW1 (uutils `/bin/echo`), so it's environmental. `altstack.rs` 3/3, `proc_identity.rs` 7/7, `jest_worker_threads_swc_plugin` and `ps_list_finds_started_process` ok | PASS |
| A4 B6 real tools | Jest Next 16.4.6 / 15.5.29: untracked 3, NEW1 3, NEW2 20, main 3; `next build`: untracked 1, NEW1 1, NEW2 3, main 1 | NEW2 ok 20/20 + 20/20, `next build` 3/3; NEW1 SIGSEGV 3/3 + 3/3 + 1/1; untracked and main ok | PASS |
| A6 B4 checks table | untracked, main, NEW1, pr13, pr14, pr15, NEW2 | NEW2 traced-observer rows all equal untracked (exe, comm, pgrep, pidof, killall name/path, palot scan, `process.title`, no `FSPY_LAUNCH`, sibling-exe exec rc 0, ps-list 9 found). Untracked observer: `exe` = launcher (D1), `comm`/`cmdline` correct | PASS |
| A9 earlier fixes D, A + #1104, B | untracked, NEW1, NEW2, main (3 runs; Chromium 4× NEW2) | owntrap, Firefox, Chromium + headless shell with sandbox on (renderer in its own userns), TSYNC → EINVAL, dotnet, PyInstaller, AppImage, `/proc/self/exe`, ELOOP, comm, vfork (maps flat over 500 spawns) all as NEW1/untracked. main fails Chromium (preload `ESRCH` panic, main-only) | PASS |
| A12 `noexec` TMPDIR (fspy-cli) | untracked, main, NEW2 | NEW2: fspy-cli rc 1 at once, `Error: underlying os error: Permission denied (os error 13)`; main runs untracked with the ld.so preload warning; exec-allowed TMPDIR works for both. Unmounted | PASS (fspy-cli part) |

Not done in this lane: A12's preview `vp run` miss/hit part (needs the preview build). A3/A5/A7/A8/A10/A11/A13 belong
to other lanes.

Files: `A1.md`, `A2.md`, `A4.md`, `A6.md`, `A9.md`, `A12.md` and logs here; VM scripts in `~/exp/r2/vm-gateA/`;
decisions in `round2/decisions-vm-gateA.md`.
