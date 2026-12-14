#!/bin/bash
# samebase c6-ci-workspace: per run, is alchemy's @alchemy.run/frontend-frameworks/package.json read, and how many
# __vite-optional-peer-dep:@alchemy.run/frontend-frameworks probes happen? untracked (strace) + new1/main/new2, 2 rounds
T=$HOME/exp/triage/samebase; mkdir -p $T; export EXP_RESULTS=$T/results; cd ~/exp
SL=samebase__samebase; C=c6-ci-workspace
python3 -I harness/lane.py prep $SL --lane t1 > $T/prep.log 2>&1
cnt() { zcat $1 | grep -cE "$2"; }
PJ='alchemy@2\.0\.0-beta\.87_[^/"]*/node_modules/@alchemy\.run/frontend-frameworks/package\.json'
OP='__vite-optional-peer-dep:@alchemy\.run/frontend-frameworks'
for i in 1 2; do
  python3 -I harness/lane.py trace $SL $C $T/u$i.strace --lane t1 --cpus 6-7 --strace 'trace=%file' > /dev/null 2>&1
  gzip -f $T/u$i.strace
  echo "round $i untracked(strace): pkg.json=$(cnt $T/u$i.strace.gz "$PJ") optional-peer=$(cnt $T/u$i.strace.gz "$OP")"
  python3 -I harness/lane.py case $SL $C --lane t1 --cpus 6-7 --modes new1,main,new2 > /dev/null 2>&1
  d=$EXP_RESULTS/$SL/$C
  for m in new1 main new2; do echo "round $i $m: pkg.json=$(cnt $d/$m.raw.gz "$PJ") optional-peer=$(cnt $d/$m.raw.gz "$OP")"; done
done
echo DONE
