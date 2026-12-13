#!/bin/sh
# core_pattern pipe handler (runs as root): |corelog.sh %e %P %I %s
# Logs comm (the crashing thread's name), pid, tid, signal. Keeps the first 3 cores per process run dir for gdb.
d=/tmp/cores; mkdir -p $d; chmod 1777 $d
echo "$(date -u +%T) comm=$1 pid=$2 tid=$3 sig=$4 main_thread=$([ "$2" = "$3" ] && echo yes || echo no)" >> $d/meta.txt
n=$(ls $d | grep -c '^core\.' )
if [ "$n" -lt 3 ]; then cat > $d/core.$1.$2.$3; chmod 644 $d/core.$1.$2.$3; else cat > /dev/null; fi
