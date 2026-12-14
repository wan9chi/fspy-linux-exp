#!/bin/bash
# vean-ui c1-build-ui under fspy-cli-new inside strace, 6 runs: per run, which of the G3 names (@types/node/<name>.js|.jsx probes)
# strace saw vs which new's CSV recorded
T=$HOME/exp/triage/vean3; mkdir -p $T; export EXP_RESULTS=$T/results; cd ~/exp
python3 -I harness/lane.py prep soybeanjs__vean-ui --lane t1 > $T/prep.log 2>&1
names() { grep -oE '@types\+node@[^/]*/node_modules/[a-z0-9_]+\.jsx?"' $1 | sed -E 's#.*/node_modules/##; s#\.jsx?"##' | sort -u | tr '\n' ' '; }
for i in 1 2 3 4 5 6; do
  o=$T/n$i.strace; rm -f $o $o.csv
  LANE=t1 TRACE='trace=%file' taskset -c 6-7 python3 -I ~/exp/triage/cs-trace.py /usr/bin/strace soybeanjs__vean-ui c1-build-ui $o new > /dev/null 2>&1
  s=$(names $o); c=$(names $o.csv)
  echo "run $i strace($(echo $s | wc -w)): [$s]"
  echo "run $i csv($(echo $c | wc -w)):    [$c]"
  gzip -f $o
done
echo DONE
