#!/bin/sh
# INSIDE the container: real cases through harness2 for Node major $N. env: ENVN, MODES, N, PLAN, QUEUE, STRACE_REPOS, ONLY
export EXP=/w/exp HOME=/root MIN_FREE_GB=${MIN_FREE_GB:-6}
mkdir -p $EXP/bin
cp /w/bin/fspy-cli-* /w/bin/BUILDS.txt $EXP/bin/
echo "{\"env\": \"$ENVN\", \"arch\": \"$(uname -m)\", \"tools\": \"/w/tools\", \"min_free_gb\": 5, \"prune_below_gb\": 6}" > $EXP/machine.json
STRACE_REPOS=${STRACE_REPOS:-} python3 -I /scripts/cases.py $PLAN $QUEUE --modes $MODES --node $N ${ONLY:+--only $ONLY} --lane c$N
