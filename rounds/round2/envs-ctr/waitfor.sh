#!/bin/bash
# VM: waitfor.sh FILE MARKER TIMEOUT_SECS  -- waits until FILE contains MARKER; reports either way
f=$1; m=$2; t=${3:-1800}; s=$(date +%s)
until grep -q "$m" "$f" 2>/dev/null; do
  [ $(( $(date +%s) - s )) -gt $t ] && { echo "TIMEOUT waiting for $m in $f"; tail -3 "$f" 2>/dev/null; exit 1; }
  sleep 5
done
echo "OK $m after $(( $(date +%s) - s ))s"
