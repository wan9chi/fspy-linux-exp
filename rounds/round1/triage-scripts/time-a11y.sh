#!/bin/bash
# Moltenship/time c2-a11y BREAK: run only tests/overlap-layout.a11y.tsx per mode in lane t1's copy (CPUs 6-7).
R=~/exp/triage/time/runs; mkdir -p $R; cd ~/exp
k=0
for m in ${MODES:-untracked new main new untracked new}; do
  k=$((k+1))
  taskset -c 6-7 python3 -I ~/exp/triage/lane-cmd.py Moltenship__time $m $R/$k.$m tools/a11y -- vp test --run tests/overlap-layout.a11y.tsx
  echo "  $(grep -aE 'Tests +[0-9]' $R/$k.$m.out | tail -1 | sed 's/\x1b\[[0-9;]*m//g')"
  rm -f $R/$k.$m.csv
done
echo DONE
