#!/bin/bash
# A8: K1 Landlock repro; exact messages per mode
. "$(dirname "$0")/common.sh"; item a8
gcc -O2 -o landlock-exec $F/B5-landlock-exec.c
ARGS="/usr:/lib:/lib64:/etc -- /usr/bin/echo hello"
t0=$(date +%s.%N); out=$(timeout -k 5 60 ./landlock-exec $ARGS 2>&1); rc=$?
echo "untracked: rc=$rc $(echo "$out" | oneline) ($(echo "$(date +%s.%N) - $t0" | bc | cut -c1-5)s)"
for m in new3 new2 main; do for i in 1 2; do
  t0=$(date +%s.%N); out=$(timeout -k 5 60 $B/fspy-cli-$m -o $PWD/$m.$i.csv $PWD/landlock-exec $ARGS 2>&1); rc=$?
  echo "$m run $i: [cli rc=$rc] ($(echo "$(date +%s.%N) - $t0" | bc | cut -c1-5)s) csv-rows=$(wc -l < $m.$i.csv 2>/dev/null || echo none)"
  echo "$out" | sed 's/^/    | /'
done; done
