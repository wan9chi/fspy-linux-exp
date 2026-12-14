#!/bin/bash
# ultra-ui c1-build under fspy-cli-new inside strace, 8 runs: per run, the src/<dir>/node_modules probes strace saw vs the ones new's CSV recorded
T=$HOME/exp/triage/ultra; cd ~/exp
for i in 1 2 3 4 5 6 7 8; do
  o=$T/n$i.strace; rm -f $o $o.csv
  LANE=t2 TRACE='trace=%file' taskset -c 6-7 python3 -I ~/exp/triage/cs-trace.py /usr/bin/strace cabinet-fe__ultra-ui c1-build $o new > /dev/null 2>&1
  s=$(grep -oE 'packages/utils/src/[^/"]+/node_modules"' $o | sed 's#packages/utils/src/##; s#/node_modules"##' | sort -u | tr '\n' ' ')
  c=$(grep -oE 'packages/utils/src/[^/"]+/node_modules"' $o.csv | sed 's#packages/utils/src/##; s#/node_modules"##' | sort -u | tr '\n' ' ')
  echo "run $i strace: [$s] csv: [$c]"
  gzip -f $o
done
echo DONE
