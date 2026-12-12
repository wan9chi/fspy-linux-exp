#!/bin/bash
# triage-dirs.sh SLUG CASE_ID -- re-prepare SLUG in triage lane t1 (CPUs 6-7), strace the untracked run,
# and classify main's ReadDir-only directories as listed vs only opened.
set -u
H=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
EXP=${EXP:-$(dirname "$H")}
export EXP_RESULTS=$EXP/triage/results
mkdir -p "$EXP_RESULTS" "$EXP/triage/strace"
W=$EXP/lanes/t1/work/$1
if [ ! -d "$W/node_modules" ]; then python3 -I $H/lane.py prep --lane t1 "$1" > "$EXP/triage/prep-$1.json" 2>&1 || true; fi
OUT=$EXP/triage/strace/$1--$2.txt
python3 -I $H/lane.py trace --lane t1 --cpus 6-7 "$1" "$2" "$OUT"
python3 -I $H/strace-dirs.py "$OUT" "$EXP/results/$1/$2" "$W" "$EXP/tmp/t1"
