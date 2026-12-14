# A13 at NEW3 (fb9b87d8), read-only `gh pr checks 1117`

Queried 2026-12-13 ~10:55Z. PR #1117 head = fb9b87d83d2c9b07dfba21b544e47ce1a172a232.

- Green: Test (linux-gnu), Test (macos-arm64), Test (windows-1/-2), Test (windows-arm64-1/-2), Test (windows-ignored), Test (windows-arm64-ignored), Clippy, Format and Check Deps, Benchmark (linux/macos/windows), Build (freebsd), Build Windows tests (x64/arm64), Security Analysis, done.
- Skipped by CI's own conditions: Test (musl), Test (macos-x64), Cursor Bugbot.
- Substitute for the skipped musl job: E1 at NEW3 ran the fspy suites on Alpine/musl, including the ignored tests: debug 205/0/22, release 54/0/22, ignored 22/0 on x86 and aarch64 (`results/envs/E1-*.md` NEW3 sections). The one environmental failure is the elf fixture under Alpine gcc 15, as at NEW1/NEW2.

Verdict: INDETERMINATE for A13 as written (the plan requires the musl job green; CI skipped it, and E1 covered the fspy suites but not vt_bin e2e on musl). Linux glibc job green, which includes vt_bin e2e on x86.
