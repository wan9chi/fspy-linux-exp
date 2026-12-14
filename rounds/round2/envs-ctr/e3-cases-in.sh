#!/bin/sh
# INSIDE the E3 container: prepare EXP and run the real cases for Node major $N (modes untracked,main,new1,new2).
N=${N:-24}
export EXP=${EXP:-/w/exp} HOME=/root
mkdir -p $EXP/bin
cp /eb/fspy-cli-new1 /eb/fspy-cli-new2 /eb/fspy-cli-main /eb/BUILDS.txt $EXP/bin/
echo '{"env": "e3-bookworm", "arch": "aarch64", "extra_ca": "/etc/ssl/certs/ca-certificates.crt", "tools": "/w/tools", "min_free_gb": 8, "prune_below_gb": 9}' > $EXP/machine.json
STRACE_REPOS=${STRACE_REPOS:-} python3 -I /scripts/cases.py ${PLAN:-/scripts/cases-plan.json} /h/harness/queues/vm.jsonl --modes ${MODES:-untracked,main,new1,new2} --node $N ${ONLY:+--only $ONLY} --lane e$N
