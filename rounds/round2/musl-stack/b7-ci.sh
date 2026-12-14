#!/bin/bash
# On a GitHub ubuntu-24.04 runner (host, glibc): build the etxtbsy example at LABEL=SHA pairs and run b7-run.sh.
# usage: b7-ci.sh OUT ITER THREADS LABEL=SHA...
set -u
O=$1; N=$2; T=$3; shift 3; mkdir -p $O; H=$(cd "$(dirname "$0")" && pwd)
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal --default-toolchain none > $O/rustup.log 2>&1
. "$HOME/.cargo/env"
# fspy's dev-dependencies build a static musl test binary (linked with the system cc on Linux hosts)
sudo apt-get install -y -qq musl-tools > $O/apt.log 2>&1 || echo "APT-FAILED"
{ uname -a; lscpu | grep -E '^(Model name|Architecture)'; nproc; } | tee $O/machine.txt
for spec in "$@"; do
  label=${spec%%=*}; sha=${spec#*=}; src=$RUNNER_TEMP/src-$label
  mkdir -p $src && cd $src && git init -q && git remote add origin https://github.com/voidzero-dev/vite-task \
    && git fetch -q --depth 1 origin "$sha" && git checkout -q FETCH_HEAD || { echo "FETCH-FAILED $label"; continue; }
  cp $H/etxtbsy.rs crates/fspy/examples/etxtbsy.rs
  rustup show > $O/toolchain-$label.log 2>&1; rustup target add x86_64-unknown-linux-musl >> $O/toolchain-$label.log 2>&1
  CARGO_TARGET_DIR=$RUNNER_TEMP/target cargo build --release -p fspy --example etxtbsy > $O/build-$label.log 2>&1 \
    && cp $RUNNER_TEMP/target/release/examples/etxtbsy $RUNNER_TEMP/etxtbsy-$label || { echo "BUILD-FAILED $label"; tail -20 $O/build-$label.log; }
done
for spec in "$@"; do label=${spec%%=*}
  [ -x $RUNNER_TEMP/etxtbsy-$label ] && bash $H/b7-run.sh $RUNNER_TEMP/etxtbsy-$label $T $N $RUNNER_TEMP/b7 | tee -a $O/b7.txt
done
echo DONE-B7
