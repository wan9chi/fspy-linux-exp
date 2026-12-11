#!/bin/bash
# clean-triage.sh LANE -- delete the working copies of a triage/fixer lane (t1, f1, f2, p1 ...)
EXP=${EXP:-$HOME/exp}
case "$1" in l[0-9]*|c[0-9]*|g[0-9]*) echo "refusing to clean a soak lane"; exit 1;; esac
[ -n "$1" ] && [ -d "$EXP/lanes/$1/work" ] && rm -rf "$EXP/lanes/$1/work" && echo "cleaned $1"
exit 0
