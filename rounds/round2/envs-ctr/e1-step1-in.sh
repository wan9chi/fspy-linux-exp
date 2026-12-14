#!/bin/sh
# Runs INSIDE the node:24-alpine container (E1 step 1): mirror CI's musl job on fspy* crates at NEW2.
# Mounts: /root = $W/e1/home, /src = $W/e1/src-new2, /logs = $W/e1/logs/step1, /work/tmp = $W/e1/tmp
set -u
L=/logs; mkdir -p $L
exec > $L/driver.log 2>&1
echo "start $(date -u +%FT%TZ)"
apk add --no-cache bash curl git musl-dev gcc g++ python3 > $L/apk.log 2>&1; echo "apk rc=$?"
cat /etc/alpine-release; node -v; ldd 2>&1 | head -2
grep Seccomp /proc/self/status
if [ ! -x /root/.cargo/bin/rustup ]; then
  curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y --default-toolchain none > $L/rustup-install.log 2>&1
  echo "rustup install rc=$?"
fi
export PATH=/root/.cargo/bin:$PATH
cd /src
rustup show > $L/rustup-show.log 2>&1; echo "rustup show rc=$?"
rustc -vV
export RUSTFLAGS="-D warnings -C target-feature=-crt-static" RUST_TEST_THREADS=1 PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=1
export CARGO_TARGET_DIR=/src/target TMPDIR=/work/tmp
pk=""
for c in crates/fspy*; do
  c=${c#crates/}
  case $c in fspy_benchmark*|fspy_detours_sys|fspy_preload_windows|fspy_preload_macos) continue;; esac
  pk="$pk -p $c"
done
echo "packages:$pk"
cargo test $pk --no-run -j 2 > $L/build.log 2>&1; echo "build rc=$? $(date -u +%T)"
cargo test $pk --no-fail-fast -j 2 > $L/test.log 2>&1; echo "default rc=$? $(date -u +%T)"
cargo test --release -p fspy_elf_loader_tests --no-fail-fast -j 2 > $L/test-release.log 2>&1; echo "release-elf rc=$? $(date -u +%T)"
# Node part: pnpm via corepack (node:24-alpine ships corepack), as CI: --ignore-scripts then rebuild bun only
export COREPACK_ENABLE_DOWNLOAD_PROMPT=0 COREPACK_HOME=/root/corepack
corepack enable pnpm > $L/corepack.log 2>&1; echo "corepack rc=$?"
pnpm --version
pnpm install --frozen-lockfile --ignore-scripts > $L/pnpm-install.log 2>&1; echo "pnpm install rc=$? $(date -u +%T)"
pnpm --filter vite-task-tools rebuild bun > $L/pnpm-rebuild.log 2>&1; echo "rebuild bun rc=$?"
cargo test $pk --no-fail-fast -j 2 -- --ignored > $L/test-ignored.log 2>&1; echo "ignored rc=$? $(date -u +%T)"
echo "end $(date -u +%FT%TZ)"
echo STEP1-DONE
