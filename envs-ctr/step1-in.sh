#!/bin/bash
# INSIDE the container: fspy* tests at NEW2 (as CI's musl job on Alpine: RUSTFLAGS -crt-static, one test thread).
set -u
SHA=${SHA:?}; L=/w/out/step1; mkdir -p $L
export PATH=/root/.cargo/bin:$PATH CARGO_TARGET_DIR=/w/target-s1 TMPDIR=/w/tmp RUST_TEST_THREADS=1 PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=1
if [ -f /etc/alpine-release ]; then export RUSTFLAGS="-D warnings -C target-feature=-crt-static"; else export RUSTFLAGS="-D warnings"; fi
S=/w/s1; [ -d $S/.git ] || git init -q $S
git -C $S fetch -q --depth 1 https://github.com/voidzero-dev/vite-task.git "$SHA" && git -C $S checkout -q -f FETCH_HEAD
cd $S; rustup show active-toolchain > /dev/null 2>&1 || rustup toolchain install > $L/toolchain.log 2>&1
rustup target add "$(uname -m)-unknown-linux-musl" > /dev/null 2>&1   # fspy builds its launcher for the musl target
rustc -vV | tee $L/rustc.txt
pk=""
for c in crates/fspy*; do c=${c#crates/}
  case $c in fspy_benchmark*|fspy_detours_sys|fspy_preload_windows|fspy_preload_macos) continue;; esac
  # Alpine 3.25's gcc turns the loader fixture's `-fno-pie -static` into static-pie and the link fails: that crate runs
  # on its own below so the rest still builds
  [ -f /etc/alpine-release ] && [ $c = fspy_elf_loader_tests ] && continue
  pk="$pk -p $c"; done
echo "packages:$pk"
cargo test $pk --no-run > $L/build.log 2>&1; echo "build rc=$? $(date -u +%T)"
cargo test $pk --no-fail-fast > $L/test.log 2>&1; echo "default rc=$? $(date -u +%T)"
cargo test -p fspy_elf_loader_tests --no-fail-fast > $L/test-elf.log 2>&1; echo "elf-loader (debug) rc=$? $(date -u +%T)"
cargo test --release -p fspy_elf_loader_tests --no-fail-fast > $L/test-release.log 2>&1; echo "release-elf rc=$? $(date -u +%T)"
export COREPACK_ENABLE_DOWNLOAD_PROMPT=0 COREPACK_HOME=/w/tools/corepack PATH=$(ls -d /w/tools/shims-v24 2>/dev/null):/w/tools/node-v24/bin:$PATH
pnpm install --frozen-lockfile --ignore-scripts > $L/pnpm-install.log 2>&1; echo "pnpm install rc=$? $(date -u +%T)"
pnpm --filter vite-task-tools rebuild bun > $L/pnpm-rebuild.log 2>&1; echo "rebuild bun rc=$?"
cargo test $pk --no-fail-fast -- --ignored > $L/test-ignored.log 2>&1; echo "ignored rc=$? $(date -u +%T)"
for f in test test-elf test-release test-ignored; do
  echo "## $f: $(grep -E '^test result:' $L/$f.log | awk '{p+=$4; f+=$6; i+=$8} END {print p" passed, "f" failed, "i" ignored"}')"
  grep -E '^---- .* stdout ----|^error: (failed|could not)' $L/$f.log | head -10
done
rm -rf $CARGO_TARGET_DIR
echo STEP1-DONE
