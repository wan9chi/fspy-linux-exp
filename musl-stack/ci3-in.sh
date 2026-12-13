#!/bin/sh
# INSIDE node:24-alpine on a GitHub runner (NEW3 re-check). Scripts at /ms (ro), results at /out.
# Builds each LABEL=SHA:PROFILE fspy-cli with vite-task CI's musl RUSTFLAGS (dynamic musl, as vp ships), then per build:
# spawnstk copy/real/realfa/popen (thread, N), oxlint --type-aware (N), spawnstk lend 64 (stack-lend cost).
# usage: ci3-in.sh NAME N LABEL=SHA:PROFILE...
set -u
name=$1; N=$2; shift 2
O=/out/$name; mkdir -p "$O" /work/tmp /work/bin; export TMPDIR=/work/tmp
apk add --no-cache bash curl git gcc g++ musl-dev strace binutils file python3 make linux-headers util-linux > "$O/apk.log" 2>&1
{ uname -a; echo "alpine $(cat /etc/alpine-release)"; apk info -v musl 2>/dev/null | head -1; echo "nproc $(nproc)"
  lscpu | grep -E '^(Model name|Vendor ID|Architecture)'
  for f in sve sve2 sme sme2 avx2 avx512f amx_tile; do grep -m1 -qw $f /proc/cpuinfo && echo "has $f"; done; } > "$O/machine.txt" 2>&1
gcc -O2 -o /work/spawnstk /ms/spawnstk.c -lpthread || exit 1
S=/work/spawnstk; $S info >> "$O/machine.txt"; cat "$O/machine.txt"
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal --default-toolchain none > "$O/rustup.log" 2>&1
. "$HOME/.cargo/env"
builds=""
for spec in "$@"; do
  label=${spec%%=*}; rest=${spec#*=}; sha=${rest%%:*}; prof=${rest#*:}
  src=/src/$label; mkdir -p $src && cd $src && git init -q && git remote add origin https://github.com/voidzero-dev/vite-task \
    && git fetch -q --depth 1 origin "$sha" && git checkout -q FETCH_HEAD || { echo "FETCH-FAILED $label"; continue; }
  rustup show > "$O/toolchain-$label.log" 2>&1
  flag=; [ "$prof" = release ] && flag=--release
  t0=$(date +%s)
  if CARGO_TARGET_DIR=/work/target RUSTFLAGS="-D warnings -C target-feature=-crt-static" cargo build $flag -p fspy --example cli > "$O/build-$label.log" 2>&1; then
    cp /work/target/$prof/examples/cli /work/bin/$label; builds="$builds $label"
    echo "built $label $sha $prof in $(( $(date +%s) - t0 ))s"
  else echo "BUILD-FAILED $label"; tail -20 "$O/build-$label.log"; fi
  cd /work
done
sh /ms/ox-setup.sh /work/ox > "$O/ox-setup.log" 2>&1 || echo OX-SETUP-FAILED
cd /work
for w in untracked $builds; do
  W=; [ $w = untracked ] || W="/work/bin/$w -o /dev/null"
  {
    echo "$w $($W $S copy thread 16384 2>/dev/null | grep '^copy')"
    for mode in real realfa popen; do echo "$w $($W $S $mode thread $N 2>/dev/null | grep -E '^(real|realfa|popen) ')"; done
    $W $S lend 64 2>/dev/null | grep '^lend' | sed "s/^/$w /"
  } | tee -a "$O/spawnstk.txt"
  if [ $w = untracked ]; then sh /ms/ox-run.sh /work/ox "$N" untracked; else sh /ms/ox-run.sh /work/ox "$N" /work/bin/$w; fi | tee -a "$O/oxlint.txt"
done
echo "DONE $name"
