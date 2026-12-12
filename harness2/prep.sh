#!/bin/bash
# prep.sh LANE SLUG -- clone, install and discover one repo (kept in $EXP/lanes/LANE/work/SLUG)
H=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
EXP=${EXP:-$(dirname "$H")}
exec python3 -I "$H/lane.py" prep --lane "$1" "$2"
