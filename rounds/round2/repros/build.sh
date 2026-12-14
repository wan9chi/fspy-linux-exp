#!/bin/bash
# Build fspy-cli for each stack branch in one source dir and one target dir.
set -e
source ~/.cargo/env
export PATH=$HOME/node-v24.21.0-linux-arm64/bin:$PATH
export CARGO_TARGET_DIR=$HOME/exp/target-chk TMPDIR=/var/tmp/x
mkdir -p /var/tmp/x ~/exp/bin
for b in "$@"; do
  rm -rf ~/exp/src/chk && mkdir -p ~/exp/src/chk && cd ~/exp/src/chk
  tar -xf "$VITE_TASK/target/chk/$b.tar"
  find . -type f -exec touch {} +
  cargo build --release -p fspy --example cli -j 8 2>&1 | tail -3
  cp $CARGO_TARGET_DIR/release/examples/cli ~/exp/bin/fspy-cli-$b
  echo "BUILT $b"
done
echo ALL-BUILT
