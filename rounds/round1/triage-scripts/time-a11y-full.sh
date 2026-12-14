#!/bin/bash
# Moltenship/time c2-a11y: the full case (`vp run --no-cache a11y` at the root) per mode in lane t1's copy (CPUs 6-7).
R=~/exp/triage/time/full; mkdir -p $R; cd ~/exp
k=0
for m in ${MODES:-new untracked new main}; do
  k=$((k+1))
  taskset -c 6-7 python3 -I ~/exp/triage/lane-cmd.py Moltenship__time $m $R/$k.$m . -- vp run --no-cache a11y
  echo "  $(grep -aE 'Tests +[0-9]' $R/$k.$m.out $R/$k.$m.err | tail -1 | sed 's/\x1b\[[0-9;]*m//g' | cut -c1-120)"
  grep -a ' FAIL ' $R/$k.$m.err | sed 's/\x1b\[[0-9;]*m//g' | cut -c1-160 | sed 's/^/    /' | head -6
  rm -f $R/$k.$m.csv
done
echo DONE
