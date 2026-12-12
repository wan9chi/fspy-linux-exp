#!/bin/bash
# lanes-ctl.sh status|ensure  -- lane liveness via pid files; `ensure` restarts dead lanes when
# $EXP/WANT_LANES exists and neither STOP nor a passed deadline says otherwise.
H=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
EXP=${EXP:-$(dirname "$H")}
cd "$EXP" || exit 1
# recreate dangling symlink targets (codespace /tmp is wiped on restart)
for l in lanes tmp tools tools/pnpm-store tools/ms-playwright; do
  if [ -L "$l" ] && [ ! -e "$l" ]; then mkdir -p "$(readlink "$l")"; fi
done
lanes=$(python3 -I -c "import json;d=json.load(open('$EXP/machine.json'));print(' '.join(k+':'+v for k,v in d.get('lanes',{}).items()))")
alive=0; dead=""
for lc in $lanes; do
  l=${lc%%:*}; c=${lc#*:}
  pid=$(cat "$EXP/logs/lane-$l.pid" 2>/dev/null)
  if [ -n "$pid" ] && [ -r "/proc/$pid/cmdline" ] && tr '\0' ' ' < "/proc/$pid/cmdline" | grep -q "lane.py run --lane $l "; then
    alive=$((alive+1))
  else
    dead="$dead $l"
    if [ "$1" = ensure ] && [ -f WANT_LANES ] && [ ! -f STOP ]; then
      if [ -f deadline ] && [ "$(date +%s)" -gt "$(cut -d. -f1 deadline)" ]; then continue; fi
      "$H/lane.sh" "$l" "$c" && echo "(re)started $l"
    fi
  fi
done
lim=$(python3 -I -c "import json;print(int(float(json.load(open('$EXP/machine.json')).get('prune_below_gb',12))))" 2>/dev/null || echo 12)
if [ "$1" = ensure ] && [ "$(df -BG --output=avail "$EXP" | tail -n 1 | tr -dc 0-9)" -lt "$lim" ] && [ ! -f "$EXP/STORE_PRUNE.lock" ]; then
  (nohup setsid python3 -I "$H/prune-store.py" > /dev/null 2>&1 < /dev/null &) ; echo "prune started"
fi
echo "alive=$alive dead=${dead:- none} disk=$(df -BG --output=avail "$EXP" | tail -n 1 | tr -d ' ') mem=$(awk '/MemAvailable/{printf "%.1fG", $2/1e6}' /proc/meminfo) userns=$(sysctl -n kernel.apparmor_restrict_unprivileged_userns 2>/dev/null)"
