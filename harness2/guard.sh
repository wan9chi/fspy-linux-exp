#!/bin/bash
# guard.sh  -- prune guard, started with the lanes on every machine (VM: start-lanes.sh; Actions: exp2.yml).
# Every 60 s: if free disk under $EXP < prune_below_gb (machine.json, default 12) and no prune is running,
# run prune-store.py (it waits for running installs). Exits when $EXP/STOP exists and no lane is alive, or on
# GUARD_STOP. Log: $EXP/logs/guard.log (one line per prune and one heartbeat line every 30 min).
H=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
EXP=${EXP:-$(dirname "$H")}
mkdir -p "$EXP/logs"
log() { echo "$(date -u +%FT%TZ) $*" >> "$EXP/logs/guard.log"; }
lim=$(python3 -I -c "import json;print(int(float(json.load(open('$EXP/machine.json')).get('prune_below_gb',12))))" 2>/dev/null || echo 12)
log "guard start pid=$$ prune_below=${lim}G"
echo $$ > "$EXP/logs/guard.pid"
i=0
while [ ! -f "$EXP/GUARD_STOP" ]; do
  free=$(df -BG --output=avail "$EXP" | tail -n 1 | tr -dc 0-9)
  if [ "${free:-0}" -lt "$lim" ] && [ ! -f "$EXP/STORE_PRUNE.lock" ]; then
    log "free ${free}G < ${lim}G: prune"
    python3 -I "$H/prune-store.py"
    log "after prune free $(df -BG --output=avail "$EXP" | tail -n 1 | tr -d ' ')"
  fi
  if [ $((i % 30)) -eq 0 ]; then log "heartbeat free=${free}G"; fi
  if [ -f "$EXP/STOP" ] && ! pgrep -af '[l]ane.py run' > /dev/null; then log "STOP and no lane: exit"; break; fi
  i=$((i+1))
  sleep 60
done
log "guard exit"
