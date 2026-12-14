#!/bin/bash
T=$HOME/exp/triage/forge; mkdir -p $T/runs; export EXP_RESULTS=$T/results; cd ~/exp
if [ ! -f $T/prepped ]; then nice -n 19 python3 -I harness/lane.py prep kenn-io__forge --lane t1 > $T/prep.log 2>&1 && touch $T/prepped || { echo PREP FAILED; tail -20 $T/prep.log; exit 1; }; fi
echo "prepped $(date -u +%H:%MZ)"
python3 -I ~/exp/triage/forge-effect.py ${N:-8} $T/runs
