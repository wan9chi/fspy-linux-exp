#!/bin/bash
# lane.sh LANE CPUS [extra lane.py args]  -- verify the harness copy, then start one lane detached
# (log $EXP/logs/lane-LANE.log, pid $EXP/logs/lane-LANE.pid). Refuses to start if verify-copy fails.
set -u
H=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
EXP=${EXP:-$(dirname "$H")}
lane=$1; cpus=$2; shift 2
mkdir -p "$EXP/logs"
if ! bash "$H/verify-copy.sh" "$H" >> "$EXP/logs/lane-$lane.log" 2>&1; then
  echo "lane $lane NOT started: harness copy failed verification (see $EXP/logs/lane-$lane.log)"; exit 1
fi
drv=$(python3 -I -c "import json;print(json.load(open('$EXP/machine.json')).get('driver_cpus',''))" 2>/dev/null)
nohup setsid python3 -I "$H/lane.py" run --lane "$lane" --cpus "$cpus" ${drv:+--driver-cpus $drv} "$@" >> "$EXP/logs/lane-$lane.log" 2>&1 < /dev/null &
echo $! > "$EXP/logs/lane-$lane.pid"
echo "started lane $lane pid $!"
