#!/bin/bash
# single-file runs: N=5 per mode, one mode at a time, then pr13/14/15 N=2
R=$HOME/exp/r2/triage/moltenship/run.py
for m in untracked new1 new2 main; do for i in 1 2 3 4 5; do python3 -I $R file-$m-$i $m file; done; done
for m in pr13 pr14 pr15; do for i in 1 2; do python3 -I $R file-$m-$i $m file; done; done
echo PHASE_A_DONE
