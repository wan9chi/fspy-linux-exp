#!/bin/sh
# INSIDE node:24-alpine on a GitHub runner. Scripts at /ms (read-only), results at /out.
# Builds fspy-cli at SHA with vite-task CI's musl RUSTFLAGS (dynamic musl, as vp ships), then runs the
# musl posix_spawn stack repro (spawnstk.c) and the oxlint --type-aware repro, N times each.
# usage: ci-in.sh NAME SHA release|debug [N]
set -u
name=$1; sha=$2; prof=$3; N=${4:-20}
O=/out/$name; mkdir -p "$O" /work/tmp; export TMPDIR=/work/tmp
apk add --no-cache bash curl git gcc g++ musl-dev strace binutils file python3 make linux-headers util-linux > "$O/apk.log" 2>&1
{ uname -a; echo "alpine $(cat /etc/alpine-release)"; apk info -v musl 2>/dev/null | head -1; echo "nproc $(nproc)"
  lscpu | grep -E '^(Model name|Vendor ID|Architecture)'; grep -m1 -E '^(Features|flags)' /proc/cpuinfo
  for f in sve sve2 sme sme2 avx2 avx512f amx_tile; do grep -m1 -qw $f /proc/cpuinfo && echo "has $f"; done; } > "$O/machine.txt" 2>&1
gcc -O2 -o /work/spawnstk /ms/spawnstk.c -lpthread || exit 1
S=/work/spawnstk
$S info >> "$O/machine.txt"; grep -v -E '^(Features|flags)' "$O/machine.txt"

curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal --default-toolchain none > "$O/rustup.log" 2>&1
. "$HOME/.cargo/env"
mkdir -p /src && cd /src && git init -q && git remote add origin https://github.com/voidzero-dev/vite-task \
  && git fetch -q --depth 1 origin "$sha" && git checkout -q FETCH_HEAD || { echo FETCH-FAILED; exit 1; }
rustup show > "$O/toolchain.log" 2>&1 || { echo TOOLCHAIN-FAILED; tail -20 "$O/toolchain.log"; exit 1; }
flag=; [ "$prof" = release ] && flag=--release
t0=$(date +%s)
RUSTFLAGS="-D warnings -C target-feature=-crt-static" cargo build $flag -p fspy --example cli > "$O/build.log" 2>&1 \
  || { echo "BUILD-FAILED $name"; tail -40 "$O/build.log"; exit 1; }
echo "build $name ($prof) took $(( $(date +%s) - t0 ))s"
F=/work/fspy-cli; cp "target/$prof/examples/cli" $F; file $F | sed 's/BuildID[^,]*,//' | tee -a "$O/machine.txt"
cd /work

echo "== spawnstk (N=$N)"
{ for m in main thread; do
    echo "untracked $($S copy $m 16384)"
    echo "tracked $($F -o /dev/null $S copy $m 16384 2>/dev/null)"
    for mode in real realfa popen; do
      echo "untracked $($S $mode $m $N 2>/dev/null)"
      strace -f -qq -s 32 -e trace=execve -e signal=none -o /work/tmp/c.strace $F -o /dev/null $S $mode $m $N > /work/tmp/c.out 2>/dev/null
      echo "tracked $(grep -E '^(real|realfa|popen) ' /work/tmp/c.out) execs_envp_NULL=$(grep -c 'execve("[^"]*", \[.*\], NULL' /work/tmp/c.strace)"
    done
  done; } | tee "$O/spawnstk.txt"

echo "== oxlint --type-aware (N=$N)"
sh /ms/ox-setup.sh /work/ox > "$O/ox-setup.log" 2>&1 || { echo OX-SETUP-FAILED; tail -20 "$O/ox-setup.log"; exit 1; }
sh /ms/ox-run.sh /work/ox "$N" untracked $F | tee "$O/oxlint.txt"
[ -f /work/tmp/ox-wrong-last.out ] && cp /work/tmp/ox-wrong-last.out "$O/"
echo "DONE $name"
