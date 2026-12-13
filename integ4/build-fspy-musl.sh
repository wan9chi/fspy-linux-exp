#!/bin/bash
# build-fspy-musl.sh OUTDIR (static musl build, for the Alpine container) name:sha ... : build fspy-cli for each commit of voidzero-dev/vite-task (one shared target dir),
# skipping names already in OUTDIR. Writes OUTDIR/fspy-cli-<name> and appends to OUTDIR/BUILDS-all.txt.
set -euo pipefail
out=$1; shift
command -v rustup >/dev/null || { curl -fsSL https://sh.rustup.rs | sh -s -- -y --profile minimal --default-toolchain none; }
export PATH="$HOME/.cargo/bin:$PATH" CARGO_TARGET_DIR="$HOME/fspy-target-musl"
mkdir -p "$out"
[ -d ~/fspy-src-musl/.git ] || git init -q ~/fspy-src-musl
for pair in "$@"; do
  name=${pair%%:*}; sha=${pair#*:}
  [ -x "$out/fspy-cli-$name" ] && continue
  git -C ~/fspy-src-musl fetch -q --depth 1 https://github.com/voidzero-dev/vite-task.git "$sha"
  git -C ~/fspy-src-musl checkout -q -f FETCH_HEAD
  git -C ~/fspy-src-musl clean -qfdx
  test "$(git -C ~/fspy-src-musl rev-parse HEAD)" = "$sha"
  ( cd ~/fspy-src-musl
    rustup show active-toolchain > /dev/null 2>&1 || rustup toolchain install   # reads rust-toolchain.toml
    rustup target add "$(uname -m)-unknown-linux-musl"
    t0=$(date +%s)
    cargo build -q --release -p fspy --example cli --target "$(uname -m)-unknown-linux-musl"
    cp "$CARGO_TARGET_DIR/$(uname -m)-unknown-linux-musl/release/examples/cli" "$out/fspy-cli-$name"
    echo "$name $sha $(uname -m) $(sha256sum "$out/fspy-cli-$name" | cut -c1-16) $(rustc --version) built in $(( $(date +%s) - t0 ))s" | tee -a "$out/BUILDS-all.txt" )
done
