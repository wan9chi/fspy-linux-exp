#!/bin/bash
# cabinet-fe/ultra-ui c1-build: which packages/utils/src/<dir>/node_modules probes happen per run? untracked (strace) + new1/main/new2, 3 rounds
T=$HOME/exp/triage/ultra; mkdir -p $T; export EXP_RESULTS=$T/results; cd ~/exp
SL=cabinet-fe__ultra-ui; C=c1-build
python3 -I harness/lane.py prep $SL --lane t2 > $T/prep.log 2>&1
dirs() { zcat $1 | grep -oE 'packages/utils/src/[^/"]+/node_modules"' | sed 's#packages/utils/src/##; s#/node_modules"##' | sort -u | tr '\n' ' '; }
for i in 1 2 3; do
  python3 -I harness/lane.py trace $SL $C $T/u$i.strace --lane t2 --cpus 6-7 --strace 'trace=%file' > /dev/null 2>&1
  gzip -f $T/u$i.strace
  echo "round $i untracked(strace): $(dirs $T/u$i.strace.gz)"
  python3 -I harness/lane.py case $SL $C --lane t2 --cpus 6-7 --modes new1,main,new2 > /dev/null 2>&1
  d=$EXP_RESULTS/$SL/$C
  for m in new1 main new2; do echo "round $i $m: $(dirs $d/$m.raw.gz)"; done
done
echo DONE
