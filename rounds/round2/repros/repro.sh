#!/bin/bash
# B6 and B4 repros against round 1's NEW1 build and each fix branch.
export TMPDIR=/var/tmp/x
mkdir -p /var/tmp/x/chk && cd /var/tmp/x/chk
gcc -O2 -pthread -o b6 $EXP/findings/B6-freed-altstack.c
echo "untracked b6: $(./b6 2>&1; echo rc=$?)"
for v in new 13-virtual-altstack 14-proc-comm 15-proc-mm-map 16-other-exe-links; do
  cli=~/exp/bin/fspy-cli-$v
  echo "== $v"
  for i in 1 2 3; do echo "  B6 run $i: $($cli -o /dev/null ./b6 2>&1 | tr '\n' ' ' | tail -c 160)"; done
  echo "  B4 traced observer:"
  $cli -o /dev/null /bin/sh -c 'sleep 3 & sleep 0.5; echo "    exe=$(readlink /proc/$!/exe) comm=$(cat /proc/$!/comm) cmdline=$(tr "\0" " " < /proc/$!/cmdline)"' 2>&1 | grep -v '^fspy'
  $cli -o /dev/null /usr/bin/sleep 3 >/dev/null 2>&1 &
  cpid=$!; sleep 0.5
  t=$(pgrep -P $cpid | head -1)
  echo "  B4 untracked observer: exe=$(readlink /proc/$t/exe) comm=$(cat /proc/$t/comm) cmdline=$(tr '\0' ' ' < /proc/$t/cmdline)"
  wait $cpid
done
echo "== untracked reference"
/bin/sh -c 'sleep 3 & sleep 0.5; echo "    exe=$(readlink /proc/$!/exe) comm=$(cat /proc/$!/comm)"'
