#!/bin/sh
# #! target for the identity probes. usage: gscript.sh READY RELEASE
printf '%s\n%s\n%s\n' $$ "$(cat /proc/$$/comm)" "n/a" > "$1.tmp"; mv "$1.tmp" "$1"
i=0; while [ ! -e "$2" ]; do i=$((i+1)); [ $i -gt 6000 ] && exit 3; sleep 0.01; done
