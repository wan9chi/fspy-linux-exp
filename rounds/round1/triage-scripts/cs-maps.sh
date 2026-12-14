#!/bin/bash
# After cs-post-soak.sh: rerun the Actions MAPS cases (bun) twice in 4 modes on the codespace; print peak maps per mode.
cd ~/exp
while ! grep -q '^DONE' ~/exp/triage/cs-post-soak.txt 2>/dev/null; do sleep 30; done
export EXP_RESULTS=$HOME/exp/triage/maps/results; mkdir -p $EXP_RESULTS
for spec in "everton-dgn__boilerplate_solidjs c6-build" "ted-too__relayit c3-build"; do
  set -- $spec
  python3 -I harness/lane.py prep $1 --lane t1 > ~/exp/triage/maps/prep-$1.log 2>&1 || { echo "$1 PREP FAILED"; continue; }
  for i in 1 2; do
    python3 -I harness/lane.py case $1 $2 --lane t1 --cpus 0-1 --modes untracked,new1,main,new2 > ~/exp/triage/maps/case-$1-$i.log 2>&1
    python3 -I -c "
import json; r=json.load(open('$EXP_RESULTS/$1/$2/runs.json'))
print('$1 round $i', {m:(v.get('rc'),v.get('wall'),v.get('samples'),v.get('peak_maps'),v.get('peak_maps_comm')) for m,v in r.items() if isinstance(v,dict)})"
    mv $EXP_RESULTS/$1/$2 $EXP_RESULTS/$1/$2.r$i
  done
  rm -rf ~/exp/lanes/t1/work/$1
done
echo MAPS-DONE
