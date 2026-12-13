#!/bin/bash
# A12: TMPDIR on a noexec tmpfs (sudo mount) and on an exec-allowed dir; exact fspy-cli messages per mode
. "$(dirname "$0")/common.sh"; item a12
NX=/mnt/gatea-nx
sudo mkdir -p $NX && sudo mount -t tmpfs -o noexec,nosuid,size=64m,uid=$(id -u),gid=$(id -g),mode=0700 tmpfs $NX
findmnt -no TARGET,FSTYPE,OPTIONS $NX
cat > s.js <<'J'
const { execFileSync } = require("node:child_process");
console.log("node ok;", execFileSync("/bin/echo", ["child ok"]).toString().trim());
J
for td in $NX $W/tmp/a12; do
  echo "== TMPDIR=$td"
  for m in new3 new2 main; do
    for prog in "/bin/true" "$NODE $PWD/s.js"; do
      t0=$(date +%s.%N); out=$(TMPDIR=$td timeout -k 5 60 $B/fspy-cli-$m -o $PWD/$m.csv $prog 2>&1); rc=$?
      echo "$m $(basename ${prog%% *}): [cli rc=$rc] ($(echo "$(date +%s.%N) - $t0" | bc | cut -c1-5)s) csv-rows=$(wc -l < $m.csv 2>/dev/null || echo none)"
      echo "$out" | head -8 | sed 's/^/    | /'; rm -f $m.csv
    done
  done
  echo "  contents of $td: $(find $td -maxdepth 2 2>/dev/null | oneline 400)"
done
sudo umount $NX
