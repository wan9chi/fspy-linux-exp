#!/bin/sh
# INSIDE node:24-alpine (/m = ~/exp/r2/musl-stack): build spawnstk, run each mode untracked and under each fspy-cli
cd /m/src && gcc -O2 -o /m/bin/spawnstk spawnstk.c -lpthread || exit 1
S=/m/bin/spawnstk; N=${N:-10}
$S info
for w in untracked "$@"; do
  echo "== $w"
  for m in main thread; do
    for mode in "copy $m 16384" "real $m $N" "realfa $m $N" "popen $m $N"; do
      if [ $w = untracked ]; then $S $mode 2>&1; else $w -o /dev/null $S $mode 2>&1 | grep -v 'accesses\|^$'; fi
    done
  done
done
