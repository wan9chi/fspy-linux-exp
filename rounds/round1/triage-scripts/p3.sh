#!/bin/bash
# P3 driver (VM): wait for the soak lanes to finish their current repo after the deadline (cap 03:15Z, then kill),
# aggregate, select 60 cases, run two timing lanes (CPUs 0-1 and 2-3), report.
cd ~/exp
cap=$(date -u -d "today 03:15" +%s); [ $cap -lt $(date +%s) ] && cap=$(( $(date +%s) + 600 ))
while pgrep -f "lane.py run --lane l" > /dev/null; do
  if [ $(date +%s) -gt $cap ]; then echo "cap reached $(date -u +%H:%MZ); killing lanes"; for l in l1 l2 l3; do bash harness/kill-lane.sh $l; done; sleep 5; fi
  sleep 30
done
echo "lanes gone $(date -u +%H:%MZ)"
pgrep -af "lane.py|prune-store|pnpm" | grep -v pgrep | head
python3 -I harness/analyze.py aggregate ~/exp/agg-p3 ~/exp/results
mkdir -p ~/exp/timing
python3 -I harness/timing.py select ~/exp/agg-p3/cases.csv ~/exp/timing/plan.json 60
echo "P3 START $(date -u +%H:%MZ)"
python3 -I harness/timing.py run --lane T1 --cpus 0-1 --plan ~/exp/timing/plan.json --part 1/2 > ~/exp/timing/T1.log 2>&1 &
python3 -I harness/timing.py run --lane T2 --cpus 2-3 --plan ~/exp/timing/plan.json --part 2/2 > ~/exp/timing/T2.log 2>&1 &
wait
echo "P3 RUNS DONE $(date -u +%H:%MZ)"
python3 -I harness/timing.py report ~/exp/timing/plan.json ~/exp/timing > ~/exp/timing/report.txt 2>&1
echo "P3 REPORT DONE $(date -u +%H:%MZ)"
