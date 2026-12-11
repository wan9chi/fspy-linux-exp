#!/bin/bash
# lane.sh LANE CPUS [extra lane.py args]  -- starts one lane detached, log in $EXP/logs/lane-LANE.log
set -u
EXP=${EXP:-$HOME/exp}
lane=$1; cpus=$2; shift 2
mkdir -p "$EXP/logs"
drv=$(python3 -I -c "import json;print(json.load(open('$EXP/machine.json')).get('driver_cpus',''))" 2>/dev/null)
nohup setsid python3 -I "$EXP/harness/lane.py" run --lane "$lane" --cpus "$cpus" ${drv:+--driver-cpus $drv} "$@" >> "$EXP/logs/lane-$lane.log" 2>&1 < /dev/null &
echo $! > "$EXP/logs/lane-$lane.pid"
echo "started lane $lane pid $!"
