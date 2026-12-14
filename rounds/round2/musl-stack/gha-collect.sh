#!/bin/bash
# Download run 49010020428's artifacts into round2/results/musl-stack/gha/ (own dir; untrusted) and print key lines.
# usage: gha-collect.sh [RUN_ID]
set -u
run=${1:-49010020428}
D=$HOME/code/fspy-linux-exp/round2/results/musl-stack/gha
mkdir -p "$D" && cd "$D" || exit 1
gh run download "$run" -R wan9chi/fspy-linux-exp -D "$D" 2>&1 | tail -3
for d in "$D"/out-*; do
  [ -d "$d" ] || continue
  echo "=== ${d##*/}"
  for f in "$d"/*/machine.txt; do [ -f "$f" ] && grep -E 'Model name|^has |AT_MINSIGSTKSZ|^Linux|ELF' "$f"; done
  cat "$d"/*/spawnstk.txt "$d"/*/oxlint.txt "$d"/*/vp-lint.txt "$d"/*/vp-tasks.txt 2>/dev/null | cut -c1-300
  grep -h -E 'BUILD-FAILED|FAILED|^build ' "$d"/run-*.log 2>/dev/null | head -3
done
