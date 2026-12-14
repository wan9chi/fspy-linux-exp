#!/bin/bash
# VM rwo: build NEW3 (fb9b87d8) fspy-cli static musl release + debug, and the B7 etxtbsy example (glibc, release).
set -u
source ~/.cargo/env
W=~/exp/r2/musl-stack/new3; mkdir -p $W/bin ~/exp/r2/tmp/musl-stack
export TMPDIR=~/exp/r2/tmp/musl-stack CARGO_TARGET_DIR=$W/target
S=$W/src; rm -rf $S; mkdir -p $S; cd $S; tar -xf $W/new3.tar; find . -type f -exec touch {} +
cp $W/etxtbsy.rs crates/fspy/examples/etxtbsy.rs
T=aarch64-unknown-linux-musl
cargo build --release -p fspy --example cli --target $T -j 4 2>&1 | tail -2 && cp $CARGO_TARGET_DIR/$T/release/examples/cli $W/bin/fspy-cli-new3-musl
cargo build -p fspy --example cli --target $T -j 4 2>&1 | tail -2 && cp $CARGO_TARGET_DIR/$T/debug/examples/cli $W/bin/fspy-cli-new3-musl-dbg
cargo build --release -p fspy --example etxtbsy -j 4 2>&1 | tail -2 && cp $CARGO_TARGET_DIR/release/examples/etxtbsy $W/bin/etxtbsy-new3
ls -la $W/bin; rm -rf $CARGO_TARGET_DIR
echo BUILD-NEW3-DONE
