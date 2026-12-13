#!/bin/bash
# A1: B6 C repro. MODES (default "new3 new2 main new1"), 3 runs each, plus untracked.
. "$(dirname "$0")/common.sh"; item a1
gcc -O2 -pthread -o b6 $F/B6-freed-altstack.c
for i in 1 2 3; do echo "untracked run $i: $(./b6 2>&1 | oneline) rc=$?"; done
for m in ${MODES:-new3 new2 main new1}; do for i in 1 2 3; do
  echo "$m run $i: $(timeout -k 5 60 $B/fspy-cli-$m -o /dev/null $PWD/b6 2>&1 | oneline) [cli rc=${PIPESTATUS[0]}]"
done; done
