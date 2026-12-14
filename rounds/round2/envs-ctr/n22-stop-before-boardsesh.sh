#!/bin/bash
# VM: supervisor deferred boardsesh (memory). Stop the Node-22 driver as soon as spool's record is written, then clean lane c22.
W=~/exp/r2/envs-ctr; L=$W/e1/w/cases-n22.log
until grep -q '"repo": "paperboytm/spool"' $L 2>/dev/null; do
  grep -q CHAIN-DONE $L 2>/dev/null && exit 0
  sleep 1
done
pkill -f '[c]ases.py /scripts/cases-plan.json .* --lane c22'
echo "STOPPED before boardsesh (DEFERRED_MEM) $(date -u +%FT%TZ)" >> $L
sleep 3
$W/scripts/clean.sh e1/w/exp/lanes/c22/work e1/w/exp/lanes/c22/pmcache e1/w/exp/tmp/c22 e1/w/tools/pnpm-store e1/w/tools/npm-cache e1/w/tools/bun-cache e1/home/.rustup e1/home/.cargo e1/home/.local/share/pnpm e1/home/.cache e1/home/.npm >> $L 2>&1
echo STOP-DONE >> $L
