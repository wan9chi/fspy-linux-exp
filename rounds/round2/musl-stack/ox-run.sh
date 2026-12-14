#!/bin/sh
# usage: ox-run.sh DIR N WRAPPER...   (WRAPPER "untracked" or an fspy-cli path)
# Per wrapper: N runs of `oxlint --type-aware src` under strace; counts tsgolint execs with envp NULL,
# runs whose output lacks the no-floating-promises diagnostic, and (tracked) runs whose fspy CSV lacks types.ts.
d=$1; n=$2; shift 2; cd "$d" || exit 1
export PATH=$d/node_modules/.bin:$PATH
O=$d/node_modules/.bin/oxlint
T=${TMPDIR:-/tmp}
for w in "$@"; do
  nul=0; wrong=0; notypes=0; i=0
  while [ $i -lt $n ]; do i=$((i+1))
    rm -f $T/ox.csv
    if [ "$w" = untracked ]; then strace -f -qq -s 40 -e trace=execve -e signal=none -o $T/ox.strace $O --type-aware src > $T/ox.out 2>&1
    else strace -f -qq -s 40 -e trace=execve -e signal=none -o $T/ox.strace $w -o $T/ox.csv $O --type-aware src > $T/ox.out 2>&1
      grep -q 'src/types.ts' $T/ox.csv 2>/dev/null || notypes=$((notypes+1)); fi
    grep -q 'execve("[^"]*tsgolint[^"]*", \[.*\], NULL' $T/ox.strace && nul=$((nul+1))
    grep -q 'no-floating-promises' $T/ox.out || { wrong=$((wrong+1)); cp $T/ox.out $T/ox-wrong-last.out; }
  done
  echo "oxlint $w: envp_NULL=$nul/$n wrong_result=$wrong/$n csv_without_types_ts=$notypes/$n"
done
