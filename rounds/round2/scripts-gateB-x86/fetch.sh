#!/bin/bash
# fetch.sh RUN_ID : download gateb artifacts into fresh dirs and lay them out under round2/results/gateB/{x86-64-gha,arm64-gha}
set -eu
R=$HOME/code/fspy-linux-exp/round2/results/gateB
dl=$(mktemp -d /tmp/gateb-dl.XXXXXX)
gh run download "$1" -R wan9chi/fspy-linux-exp -D "$dl"
ls -R "$dl" | head -30
for a in X64:x86-64-gha:x86_64 ARM64:arm64-gha:aarch64; do
  art=${a%%:*}; rest=${a#*:}; dst=${rest%%:*}; m=${rest#*:}
  src="$dl/gateb-$art/gateb-$m"
  [ -d "$src" ] || { echo "no $src"; continue; }
  mkdir -p "$R/$dst"
  rsync -a "$src/" "$R/$dst/"
  echo "-> $R/$dst"
done
echo "download dir: $dl"
