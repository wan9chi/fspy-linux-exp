#!/bin/bash
# After cs-post-soak.sh: rerun the Actions MAPS cases (bun) twice in 4 modes on the codespace; print peak maps per mode.
cd ~/exp
true
export EXP_RESULTS=$HOME/exp/triage/maps2/results; mkdir -p $EXP_RESULTS
for spec in "ueberBrot__monque c3-generate-api" "liangmiQwQ__vue-oxlint-toolkit c1-vue-oxlint-toolkit-build-debug"; do
  set -- $spec
  python3 -I harness/lane.py prep $1 --lane t2 > ~/exp/triage/maps2/prep-$1.log 2>&1 || { echo "$1 PREP FAILED"; continue; }
  for i in 1 2; do
    python3 -I harness/lane.py case $1 $2 --lane t2 --cpus 2-3 --modes untracked,new1,main,new2 > ~/exp/triage/maps2/case-$1-$i.log 2>&1
    python3 -I -c "
import json; r=json.load(open('$EXP_RESULTS/$1/$2/runs.json'))
print('$1 round $i', {m:(v.get('rc'),v.get('wall'),v.get('samples'),v.get('peak_maps'),v.get('peak_maps_comm')) for m,v in r.items() if isinstance(v,dict)})"
    mv $EXP_RESULTS/$1/$2 $EXP_RESULTS/$1/$2.r$i
  done
  rm -rf ~/exp/lanes/t2/work/$1
done
echo MAPS2-DONE
