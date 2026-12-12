#!/bin/bash
# INSIDE the container: build fspy-cli (release `-p fspy --example cli`) for each "name:sha" in $BUILDS into /w/bin,
# against the container's own libc (Alpine: the musl host target, static-pie by default; Debian: glibc 2.36).
set -u
export PATH=/root/.cargo/bin:$PATH CARGO_TARGET_DIR=/w/target TMPDIR=/w/tmp
# Alpine: as CI's musl job, override all rustflags (skips .cargo/config.toml's zig cross-linker; dynamic musl as shipped)
[ -f /etc/alpine-release ] && export RUSTFLAGS="-D warnings -C target-feature=-crt-static"
mkdir -p /w/bin /w/tmp /w/logs
command -v rustup >/dev/null || { curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal --default-toolchain none > /w/logs/rustup-install.log 2>&1; }
[ -d /w/src/.git ] || git init -q /w/src
for pair in $BUILDS; do
  n=${pair%%:*}; sha=${pair#*:}
  [ -x /w/bin/fspy-cli-$n ] && { echo "have $n"; continue; }
  git -C /w/src fetch -q --depth 1 https://github.com/voidzero-dev/vite-task.git "$sha" && git -C /w/src checkout -q -f FETCH_HEAD && git -C /w/src clean -qfdx
  test "$(git -C /w/src rev-parse HEAD)" = "$sha" || { echo "sha mismatch $n"; exit 1; }
  cd /w/src
  rustup show active-toolchain > /dev/null 2>&1 || rustup toolchain install > /w/logs/toolchain-$n.log 2>&1
  rustup target add "$(uname -m)-unknown-linux-musl" > /dev/null 2>&1   # fspy builds its launcher for the musl target
  t0=$(date +%s)
  cargo build -q --release -p fspy --example cli > /w/logs/build-$n.log 2>&1; rc=$?
  echo "$n build rc=$rc in $(( $(date +%s) - t0 ))s"
  [ $rc = 0 ] || { tail -30 /w/logs/build-$n.log; mkdir -p /w/out; cp /w/logs/build-$n.log /w/out/; exit 1; }
  cp $CARGO_TARGET_DIR/release/examples/cli /w/bin/fspy-cli-$n
  echo "$n $sha $(rustc -vV | sed -n 's/^host: //p') $(sha256sum /w/bin/fspy-cli-$n | cut -c1-16) $(rustc --version)" | tee -a /w/bin/BUILDS.txt
  rustup show active-toolchain | cut -d' ' -f1 > /w/bin/TOOLCHAIN
done
file /w/bin/fspy-cli-* | sed 's/BuildID[^,]*,//'
echo BUILD-DONE
