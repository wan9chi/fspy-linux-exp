#!/bin/bash
# clean-triage.sh LANE -- delete the working copies of a triage/fixer lane (t1, f1, f2, p1 ...)
H=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
EXP=${EXP:-$(dirname "$H")}
case "$1" in v[0-9]*|x[0-9]*|a[0-9]*) echo "refusing to clean a soak lane"; exit 1;; esac
[ -n "$1" ] && [ -d "$EXP/lanes/$1/work" ] && rm -rf "$EXP/lanes/$1/work" && echo "cleaned $1"
exit 0
