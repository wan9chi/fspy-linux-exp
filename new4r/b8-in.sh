#!/bin/sh
# INSIDE node:24-alpine (NEW4 re-check, R4 B8). Scripts at /r (ro), results at /out.
# Builds each LABEL=SHA:PROFILE fspy-cli with vite-task CI's musl RUSTFLAGS (dynamic musl, as vp ships), then per mode
# (untracked + builds): spawnstk copy main|thread 16384 (bytes per trap), and popen / realfa (posix_spawn(&fa, NULL))
# from the main thread and from a pthread, N spawns each in one process.
# usage: b8-in.sh NAME N LABEL=SHA:PROFILE...
set -u
name=$1; N=$2; shift 2
O=/out/$name; mkdir -p "$O" /work/tmp /work/bin; export TMPDIR=/work/tmp
apk add --no-cache bash curl git gcc g++ musl-dev binutils file make linux-headers util-linux > "$O/apk.log" 2>&1
{ uname -a; echo "alpine $(cat /etc/alpine-release)"; apk info -v musl 2>/dev/null | head -1; echo "nproc $(nproc)"
  lscpu | grep -E '^(Model name|Vendor ID|Architecture)'
  for f in sve sve2 sme sme2 avx2 avx512f amx_tile; do grep -m1 -qw $f /proc/cpuinfo && echo "has $f"; done; } > "$O/machine.txt" 2>&1
gcc -O2 -o /work/spawnstk /r/musl-stack/spawnstk.c -lpthread || exit 1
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
    echo "built $label $sha $prof in $(( $(date +%s) - t0 ))s $(sha256sum /work/bin/$label | cut -c1-16)" | tee -a "$O/BUILDS.txt"
  else echo "BUILD-FAILED $label"; tail -20 "$O/build-$label.log"; fi
  cd /work
done
cd /work
ulimit -c 0   # crashing children otherwise dump core and take ~6 s each (first arm attempt)
for w in untracked $builds; do
  W=; [ $w = untracked ] || W="/work/bin/$w -o /dev/null"
  for th in main thread; do
    echo "$w $($W $S copy $th 16384 2>/dev/null | grep '^copy')" | tee -a "$O/spawnstk.txt"
    for mode in popen realfa; do
      t0=$(date +%s); r=$(timeout 1200 $W $S $mode $th $N 2>"$O/err-$w-$mode-$th.txt" | grep -E '^(popen|realfa) ')
      echo "$w $r $(( $(date +%s) - t0 ))s" | tee -a "$O/spawnstk.txt"
    done
  done
done
echo "DONE $name"
