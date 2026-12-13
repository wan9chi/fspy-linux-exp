#!/bin/bash
# a4-jest-run.sh DIR MODE N: run the Jest repro N times untracked or under fspy-cli-MODE; tally
. "$(dirname "$0")/common.sh"
D=$1; M=$2; N=$3; cd $D
export TMPDIR=$W/tmp/a4; mkdir -p $TMPDIR
ok=0; seg=0; other=0
for i in $(seq $N); do
  rm -rf .jest-cache
  if [ $M = untracked ]; then timeout -k 5 300 node_modules/.bin/jest > run.log 2>&1; rc=$?; s="exit status: $rc"
  else timeout -k 5 300 $B/fspy-cli-$M -o /dev/null $PWD/node_modules/.bin/jest > run.log 2>&1; s=$(grep -o 'status: .*' run.log | tail -1); fi
  tests=$(grep -E '^Tests:' run.log | tr -s ' ')
  case "$s" in *"exit status: 0"*) if echo "$tests" | grep -q passed && ! grep -q "removed by the plugin" run.log; then ok=$((ok+1)); else other=$((other+1)); echo "  run $i: $s | $tests | plugin-output-seen=$(grep -c 'removed by the plugin' run.log)"; fi;;
    *SIGSEGV*|*"signal: 11"*) seg=$((seg+1));;
    *) other=$((other+1)); echo "  run $i other: $s | $tests | $(grep -m2 -iE 'error|segmentation' run.log | oneline 200)"; cp run.log run-$M-$i.log;; esac
done
echo "$(basename $D) $M: ok=$ok sigsegv=$seg other=$other (of $N)"
