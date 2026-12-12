#!/bin/bash
# kill-lane.sh LANE -- kill a lane driver and every process it started (tagged EXP_RUN_TAG=LANE-*)
H=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
EXP=${EXP:-$(dirname "$H")}
pid=$(cat "$EXP/logs/lane-$1.pid" 2>/dev/null)
[ -n "$pid" ] && kill "$pid" 2>/dev/null
for p in $(pgrep -f "lane.py run --lane $1 "); do kill "$p" 2>/dev/null; done
sleep 1
for d in /proc/[0-9]*; do
  p=${d#/proc/}
  [ -O "$d" ] || continue
  if tr '\0' '\n' < "$d/environ" 2>/dev/null | grep -q "^EXP_RUN_TAG=$1-"; then kill -9 "$p" 2>/dev/null; fi
done
echo "killed lane $1"
