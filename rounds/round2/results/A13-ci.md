# A13 — stack CI at NEW2 (03fbfbff), read only (queried 2026-12-12 ~16:40Z)

Run 48993210781 (pull_request, attempt 2). 27 check runs.
- Linux: Test (linux-gnu) success (steps: Build tests, Run tests, ELF loader tests (release), Install runtime binaries,
  Install browser system dependencies, Run ignored tests — all success). Test (musl) success (node:25-alpine3.21
  container, `cargo test` + release ELF loader tests + `cargo test -- --ignored`). Benchmark (linux) success. Clippy success.
- Other platforms: macos-arm64, macos-x64, windows-1/2, windows-arm64-1/2, windows-ignored, windows-arm64-ignored,
  freebsd build, Windows test builds: all success. Attempt 2 = the rerun after the known Windows x64 Firefox flake.
- Security Analysis: one cancelled + one success (optional check). Cursor Bugbot neutral.
- Verdict: PASS (every Linux job green at 03fbfbff, glibc and musl including ignored tests).
- Note for E3: the musl job runs in a GitHub Actions `container:` (Docker, not privileged, no seccomp option set), so
  the fspy suites and ignored tests already run x86-64 musl under Docker's default seccomp profile on every push.
