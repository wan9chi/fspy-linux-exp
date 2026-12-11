#!/bin/bash
# prep.sh LANE SLUG -- clone, install and discover one repo (kept in $EXP/lanes/LANE/work/SLUG)
EXP=${EXP:-$HOME/exp}
exec python3 -I "$EXP/harness/lane.py" prep --lane "$1" "$2"
