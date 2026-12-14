#!/bin/sh
# INSIDE node:24-alpine: run the oxlint_type_aware test (NEW2) under strace; record the envp of the oxlint/tsgolint execs
apk add --no-cache bash curl git musl-dev gcc g++ python3 strace > /dev/null 2>&1
export PATH=/root/.cargo/bin:$PATH RUSTFLAGS="-D warnings -C target-feature=-crt-static" RUST_TEST_THREADS=1
export CARGO_TARGET_DIR=/src/target TMPDIR=/work/tmp
cd /src
cargo test -p fspy --test oxlint --no-run -j 2 > /logs/ox3-build.log 2>&1; echo "build rc=$?"
T=/src/$(sed -n "s/.*Executable tests\/oxlint.rs (\(.*\))/\1/p" /logs/ox3-build.log); echo "test bin $T"
cd /src/crates/fspy
CARGO_MANIFEST_DIR=/src/crates/fspy strace -f -qq -v -s 600 -e trace=execve,execveat -e signal=none -o /work/tmp/ox3.strace $T oxlint_type_aware --ignored > /logs/ox3-test.log 2>&1; echo "test rc=$?"
grep -E 'test result' /logs/ox3-test.log
echo "execs: $(grep -c 'execve' /work/tmp/ox3.strace)"
grep -n 'tsgolint' /work/tmp/ox3.strace | head -4 | sed -E 's/"([A-Z_]+)=[^"]{60,}"/"\1=<long>"/g' | cut -c1-900
echo "--- PATH entries per exec of tsgolint"
grep 'tsgolint' /work/tmp/ox3.strace | grep -o '"PATH=[^"]*"' | sort | uniq -c
echo "--- env var names in the first tsgolint exec"
grep -m1 'execve("[^"]*tsgolint' /work/tmp/ox3.strace | grep -o '"[A-Za-z_][A-Za-z0-9_]*=' | tr -d '"=' | tr '\n' ' '
echo; echo OX3-DONE
