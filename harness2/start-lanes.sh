#!/bin/bash
# start-lanes.sh  -- (VM) verify the copies, start the prune guard, then every lane in machine.json "lanes"
# that isn't running. Sets WANT_LANES so lanes-ctl.sh ensure restarts dead lanes.
set -u
H=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
EXP=${EXP:-$(dirname "$H")}
cd "$EXP" || exit 1
bash "$H/verify-copy.sh" "$H" || exit 1
[ -s "$EXP/queue.jsonl" ] || { echo "no queue at $EXP/queue.jsonl"; exit 1; }
rm -f "$EXP/STOP" "$EXP/GUARD_STOP"
gp=$(cat "$EXP/logs/guard.pid" 2>/dev/null)
if [ -z "$gp" ] || ! tr '\0' ' ' < "/proc/$gp/cmdline" 2>/dev/null | grep -q guard.sh; then
  mkdir -p "$EXP/logs"; nohup setsid bash "$H/guard.sh" > /dev/null 2>&1 < /dev/null & echo "guard started pid $!"
fi
touch "$EXP/WANT_LANES"
bash "$H/lanes-ctl.sh" ensure
