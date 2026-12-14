#!/bin/bash
# VM: E3 real cases after E1's Node-22 run: Node 24 then Node 22 (boardsesh deferred: memory), modes untracked,main,new1,new2.
W=~/exp/r2/envs-ctr
until grep -qE 'STOP-DONE|CHAIN-DONE' $W/e1/w/cases-n22.log 2>/dev/null; do sleep 20; done
for N in 24 22; do
  nerdctl exec -e N=$N -e PLAN=/scripts/cases-plan-e3.json envs-ctr-e3 sh /scripts/e3-cases-in.sh > $W/e3/w/cases-n$N.log 2>&1
  echo "e3 n$N rc=$?" >> $W/e3/w/cases-n$N.log
done
echo E3-CHAIN-DONE >> $W/e3/w/cases-n22.log
