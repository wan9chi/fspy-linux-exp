#!/bin/bash
# build-fspy.sh OUTDIR name:sha ... : build fspy-cli for each commit of voidzero-dev/vite-task (one shared target dir),
# skipping names already in OUTDIR. Writes OUTDIR/fspy-cli-<name> and appends to OUTDIR/BUILDS-all.txt.
set -euo pipefail
out=$1; shift
command -v rustup >/dev/null || { curl -fsSL https://sh.rustup.rs | sh -s -- -y --profile minimal --default-toolchain none; }
export PATH="$HOME/.cargo/bin:$PATH" CARGO_TARGET_DIR="$HOME/fspy-target"
mkdir -p "$out"
[ -d ~/fspy-src/.git ] || git init -q ~/fspy-src
for pair in "$@"; do
  name=${pair%%:*}; sha=${pair#*:}
  [ -x "$out/fspy-cli-$name" ] && continue
  git -C ~/fspy-src fetch -q --depth 1 https://github.com/voidzero-dev/vite-task.git "$sha"
  git -C ~/fspy-src checkout -q -f FETCH_HEAD
  git -C ~/fspy-src clean -qfdx
  test "$(git -C ~/fspy-src rev-parse HEAD)" = "$sha"
  ( cd ~/fspy-src
    rustup show active-toolchain > /dev/null 2>&1 || rustup toolchain install   # reads rust-toolchain.toml
    rustup target add "$(uname -m)-unknown-linux-musl"
    t0=$(date +%s)
    cargo build -q --release -p fspy --example cli
    cp "$CARGO_TARGET_DIR/release/examples/cli" "$out/fspy-cli-$name"
    echo "$name $sha $(uname -m) $(sha256sum "$out/fspy-cli-$name" | cut -c1-16) $(rustc --version) built in $(( $(date +%s) - t0 ))s" | tee -a "$out/BUILDS-all.txt" )
done
