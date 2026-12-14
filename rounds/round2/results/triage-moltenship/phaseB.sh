#!/bin/bash
# order-controlled full case runs (vp run --no-cache a11y): restore a saved vitest results cache before each run
T=$HOME/exp/r2/triage/moltenship; R=$T/run.py; C=$T/runs
python3 -I $R full-untracked-0 untracked full
rc=$(tail -1 $C/summary.jsonl | python3 -I -c 'import json,sys;print(json.load(sys.stdin)["rc"])')
if [ "$rc" = 0 ]; then P=$C/cache-after-full-untracked-0
else python3 -I $R full-untracked-00 untracked full $C/cache-after-full-untracked-0; P=$C/cache-after-full-untracked-00; fi
cp -a $P $T/cacheP
python3 -I $R full-new2-P new2 full $T/cacheP
cp -a $C/cache-after-full-new2-P $T/cacheF
python3 -I $R full-new1-P new1 full $T/cacheP
python3 -I $R full-untracked-P untracked full $T/cacheP
python3 -I $R full-main-P main full $T/cacheP
python3 -I $R full-new2-F new2 full $T/cacheF
python3 -I $R full-new1-F new1 full $T/cacheF
python3 -I $R full-untracked-F untracked full $T/cacheF
echo PHASE_B_DONE
