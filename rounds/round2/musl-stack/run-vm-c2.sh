#!/bin/sh
# INSIDE node:24-alpine: second, independent reproduction (fresh build of spawnstk, N=20) of the release crash
cd /m/src && gcc -O2 -o /m/bin/spawnstk2 spawnstk.c -lpthread || exit 1
S=/m/bin/spawnstk2
for w in /m/bin/fspy-cli-new2-ctrrel /m/bin/fspy-cli-new2-musl /m/bin/fspy-cli-new1-musl; do
  for mode in "popen thread 20" "realfa thread 20" "real thread 20" "popen main 20"; do
    echo "$w $($w -o /dev/null $S $mode 2>&1 | grep -v 'accesses\|^$\|^popen: got' )"
  done
done
