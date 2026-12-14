#!/bin/sh
# tables.sh RESULTDIR : counts + plan-style tables (main run), then per-PR tables, using the public suite copy
S=$HOME/code/fspy-linux-exp/public/gateb/tools/summarize.py
C=$HOME/code/fspy-linux-exp/round2/scripts-gateB-x86/counts.py
d=$1
echo "## Counts (worst verdict per probe; repeats included)"; echo
python3 -I "$C" "$d/main/results.jsonl" | sed '/^$/q'
python3 -I "$S" "$d/main/results.jsonl" untracked,main,new1,new2 45
if [ -f "$d/perpr/results.jsonl" ]; then
  echo; echo "## Per-PR attribution run (untracked, pr13, pr14, pr15)"; echo
  python3 -I "$C" "$d/perpr/results.jsonl" pr13,pr14,pr15 | sed '/^$/q'
  python3 -I "$S" "$d/perpr/results.jsonl" untracked,pr13,pr14,pr15 45 | sed 's/| NEW2 result |/| pr15 result |/'
fi
