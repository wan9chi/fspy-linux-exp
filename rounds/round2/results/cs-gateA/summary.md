# Gate A on x86-64 (codespace) — cs-gateA summary

Machine: codespace fspy-exp2-5xr9r4wvwr2xq6, x86-64 AMD EPYC, 4 CPU, 15 GiB, Ubuntu 24.04, kernel 6.8.0-1070-azure,
glibc 2.39. Builds: BUILDS.txt (binaries stay in `~/r2/bin` on the codespace). NEW2 `03fbfbff`, NEW1 `e6699521`,
main `1e28c757`, pr13 `500351f3`, pr14 `872cb620`, pr15 `a19441ad`; musl NEW2/NEW1 for later Alpine use.

| Item | Modes | Outcome | Pass/fail |
|---|---|---|---|
| A1 B6 C repro | untracked ×3, NEW2 ×3, main ×3, NEW1 ×3 | NEW2 `ok` 3/3; untracked/main ok; NEW1 SIGSEGV 3/3 | PASS |
| A3 boardsesh c1-typecheck | NEW2 ×6, untracked ×2, main ×1, NEW1 ×3 reference (quiet; harness) | NEW2 6/6 rc 0 (round 1: 0/4); untracked 2/2, main 1/1; NEW1 SIGSEGV 2/3 (trigger live); peak tree RSS 9.2–11.6 GiB, no OOM | PASS |
| A4 Jest + SWC plugin, Next 16.4.6 | untracked ×3, NEW1 ×3, NEW2 ×20, main ×1 | NEW2 ok 20/20; NEW1 SIGSEGV 3/3 | PASS |
| A4 Jest + SWC plugin, Next 15.5.29 | same | NEW2 ok 20/20; NEW1 SIGSEGV 3/3 | PASS |
| A4 `next build` + plugin + 12 s page | untracked ×1, NEW1 ×1, NEW2 ×3 | NEW2 exit 0 3/3; NEW1 SIGSEGV | PASS |
| A6 B4 checks table | untracked, main, NEW1, pr13, pr14, pr15, NEW2 | NEW2 traced-observer rows all = untracked; untracked observer's `exe` = launcher (D1); per-PR attribution as on the VM | PASS |
| A7 palot c2-test | NEW2 ×3, untracked ×1, main ×1 (harness; umask 022 + ACL-free /tmp/opencode) | NEW2 3/3 rc 0, 6244 passed, linux-install-lifecycle 12/12 (round 1: 0/3); untracked, main pass | PASS |
| A8 K1 Landlock | untracked, NEW2 ×2, main ×2, NEW1 ×2 | NEW2: `execv: Permission denied`, child exit 1, immediate; main runs untracked (ld.so preload warning) | PASS (fspy-cli part) |
| A9 earlier fixes D, A + #1104, B; Chromium sandbox | untracked, NEW2, main, NEW1 | all rows as before; Chrome 160 + headless shell with sandbox work under NEW2 (fail under main); TSYNC → EINVAL by design; no map growth over 500 spawns | PASS |
| A11 B2 i386 | untracked, NEW2, main, NEW1 | NEW2 ENOEXEC/126, main SIGSYS/159 (unchanged) | PASS |
| A12 noexec TMPDIR | NEW2, main, NEW1 × {/bin/true, node}; noexec and exec-allowed TMPDIR | noexec: NEW2 `Error: underlying os error: Permission denied (os error 13)`, fspy-cli rc 1, immediate; main runs untracked; exec-allowed: all tracked | PASS (fspy-cli part) |

Skipped as instructed: A2 (CI), A5, A10, A13 (other agents).

Messages recorded for the follow-ups:
- D2 (A8): NEW2 shows only the program's own `execv: Permission denied`; nothing names fspy's launcher or Landlock.
- D6 (A12): fspy-cli NEW2 prints `Error: underlying os error: Permission denied (os error 13)`; nothing names the temp dir.

Deviations (details in decisions-cs-gateA.md):
- A12 used the container's stock noexec tmpfs `/dev/shm` (no CAP_SYS_ADMIN for `mount`).
- A7 needed umask 022 and an ACL-free `/tmp/opencode` (codespace /tmp default ACL + umask 0002 failed 26 tests of
  another palot test file in every mode, untracked included); first attempt void.
- A9: owntrap.c needed `-DSYS_SECCOMP=1`; C rows and headless-shell rows rerun after a build/glob error.

Observations (not Gate A failures):
- A9: `readlinkat(open("/proc/self/exe", O_PATH|O_NOFOLLOW), "")` returns the launcher under NEW2 and NEW1 (untracked
  and main: the program); unchanged since fix D.
- A9: Chromium's sandbox fails under main (zygote "namespace sandbox" exits, SIGSEGV SI_KERNEL); NEW2 works.
- A12 side note: with an unwritable TMPDIR every build (main too) panics in fspy-cli
  (`Failed to initialize global spy: … PermissionDenied`, rc 134).

Machine time: setup 16:43Z, builds done 16:51Z (8 builds, 45–69 s each), last run 18:34Z: about 1 h 55 min of the
codespace. Nothing is left running; `/tmp/r2` holds 16 GB (sources, 8 target dirs, the boardsesh/palot clones, tools,
Playwright browsers) for later agents; binaries in `~/r2/bin` with `~/r2/bin/BUILDS.txt`. Item scripts are in
`~/r2/gA/` on the codespace and in `scripts/gA/` here.
