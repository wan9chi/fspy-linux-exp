#!/bin/bash
# a4-next-run.sh MODE N: next build untracked or under fspy-cli-MODE
. "$(dirname "$0")/common.sh"
export TMPDIR=$W/tmp/a4 NEXT_TELEMETRY_DISABLED=1; mkdir -p $TMPDIR
cd $W/a4/b6next; M=$1; N=$2
for i in $(seq $N); do
  rm -rf .next; t0=$(date +%s.%N)
  if [ $M = untracked ]; then timeout -k 5 600 node_modules/.bin/next build > build.log 2>&1; s="exit status: $?"
  else timeout -k 5 600 $B/fspy-cli-$M -o /dev/null $PWD/node_modules/.bin/next build > build.log 2>&1; s=$(grep -o 'status: .*' build.log | tail -1); fi
  printf "b6next %s run %s: %s %.1fs | %s\n" $M $i "$s" "$(echo "$(date +%s.%N) - $t0" | bc)" "$(grep -E 'Compiled|Segmentation|Generating static pages \(|Error' build.log | head -3 | oneline 200)"
  cp build.log build-$M-$i.log
done
