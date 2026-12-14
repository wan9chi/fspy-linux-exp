#!/bin/bash
# During P3: when free disk < 5 GB, remove leaked vite-task-fspy-*.shm files (older than 5 min, mapped by no process)
# from the timing lanes' TMPDIRs. Exits when the timing lanes are gone.
while pgrep -f "^python3 -I harness/timing.py run" > /dev/null; do
  if [ "$(df -BG --output=avail ~ | tail -1 | tr -dc 0-9)" -lt 5 ]; then
    mapped=$(cat /proc/[0-9]*/maps 2>/dev/null | grep -o "vite-task-fspy-[0-9a-f]*\.shm" | sort -u)
    for f in ~/exp/tmp/T1/vite-task-fspy-*.shm ~/exp/tmp/T2/vite-task-fspy-*.shm; do
      [ -e "$f" ] || continue
      echo "$mapped" | grep -qx "$(basename $f)" && continue
      [ $(( $(date +%s) - $(stat -c %Y "$f") )) -lt 300 ] && continue
      rm -f "$f" && echo "$(date -u +%H:%MZ) removed $(basename $f)"
    done
  fi
  sleep 120
done
