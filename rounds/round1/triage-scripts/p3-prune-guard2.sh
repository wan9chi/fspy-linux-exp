#!/bin/bash
# P3 pass 2: whenever free disk < 4 GB, run the harness store prune (waits for installs, blocks new ones); 10 min cooldown.
while pgrep -f "^python3 -I harness/timing.py run" > /dev/null; do
  if [ "$(df -BG --output=avail ~ | tail -1 | tr -dc 0-9)" -lt 4 ]; then
    echo "$(date -u +%H:%MZ) prune start"; python3 -I ~/exp/harness/prune-store.py; echo "$(date -u +%H:%MZ) prune done $(df -BG --output=avail ~ | tail -1)"; sleep 600
  fi
  sleep 60
done
