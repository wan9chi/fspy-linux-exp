#!/bin/sh
# INSIDE node:24-alpine on VM rwo (/m = ~/exp/r2/musl-stack): B8 on NEW3 vs NEW2 (positive control), N per cell
N=${N:-20}; S=/m/bin/spawnstk; cd /m/tmp
$S info
[ -x /m/work/ox/node_modules/.bin/oxlint ] || sh /m/src/ox-setup.sh /m/work/ox > /m/logs/ox-setup3.log 2>&1
for w in untracked /m/bin/fspy-cli-new2-musl /m/bin/fspy-cli-new3-musl /m/bin/fspy-cli-new3-musl-dbg; do
  W=; [ $w = untracked ] || W="$w -o /dev/null"; n=${w##*/}
  echo "$n $($W $S copy thread 16384 2>/dev/null | grep '^copy')"
  for mode in real realfa popen; do echo "$n $($W $S $mode thread $N 2>/dev/null | grep -E '^(real|realfa|popen) ')"; done
  for mode in realfa popen; do echo "$n $($W $S $mode main $N 2>/dev/null | grep -E '^(real|realfa|popen) ')"; done
  $W $S lend 64 2>/dev/null | grep '^lend' | sed "s/^/$n /"
  sh /m/src/ox-run.sh /m/work/ox $N $w
done
