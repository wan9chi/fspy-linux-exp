#!/bin/bash
# After the codespace soak lanes stop: re-run localcut c1-check and boardsesh c1-typecheck alone (no other load).
cd ~/exp
echo "start $(date -u +%H:%MZ) load=$(cut -d' ' -f1 /proc/loadavg) mem=$(free -g | awk '/Mem/{print $7}')G avail"
# localcut: the official 4-mode case twice, via the lane harness (results + classification under triage dir)
export EXP_RESULTS=$HOME/exp/triage/localcut/results; mkdir -p $EXP_RESULTS
python3 -I harness/lane.py prep shenghaoc__localcut --lane t1 > ~/exp/triage/localcut/prep.log 2>&1 || echo "localcut PREP FAILED"
for i in 1 2; do
  python3 -I harness/lane.py case shenghaoc__localcut c1-check --lane t1 --cpus 0-3 --modes untracked,new1,main,new2 > ~/exp/triage/localcut/case$i.log 2>&1
  python3 -I -c "
import json; r=json.load(open('$EXP_RESULTS/shenghaoc__localcut/c1-check/runs.json')); print('localcut round $i', {m:(v.get('rc'),v.get('wall')) for m,v in r.items() if isinstance(v,dict)})"
  grep -h 'expected .* to be less than' $EXP_RESULTS/shenghaoc__localcut/c1-check/*.err | sed 's/^/  /'
  mv $EXP_RESULTS/shenghaoc__localcut/c1-check $EXP_RESULTS/shenghaoc__localcut/c1-check.r$i
done
# boardsesh: prep, then alternate modes; new and untracked once each under signal-recording strace
export EXP_RESULTS=$HOME/exp/triage/boardsesh/results; mkdir -p $EXP_RESULTS ~/exp/triage/boardsesh/runs
python3 -I harness/lane.py prep boardsesh__boardsesh --lane t1 > ~/exp/triage/boardsesh/prep.log 2>&1 || echo "boardsesh PREP FAILED"
R=~/exp/triage/boardsesh/runs
for spec in "new 1" "untracked 1" "main 1" "new 2 strace" "untracked 2 strace" "new 3" "untracked 3" "new 4 strace" "main 2"; do
  set -- $spec
  python3 -I ~/exp/triage/cs-signals.py boardsesh__boardsesh c1-typecheck $1 $R/$1.$2 $3
  grep -ahE "Segmentation fault|Killed|core dumped" $R/$1.$2.err | head -3 | sed 's/^/  /'
  [ -f $R/$1.$2.strace ] && grep -E "SIGSEGV|SIGBUS|SIGABRT|SIGKILL" $R/$1.$2.strace | head -5 | sed 's/^/  strace: /'
done
echo DONE
