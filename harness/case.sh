#!/bin/bash
# case.sh LANE CPUS SLUG CASE_ID [MODES]  -- run one case's modes (default untracked,new1,main,new2)
EXP=${EXP:-$HOME/exp}
exec python3 -I "$EXP/harness/lane.py" case --lane "$1" --cpus "$2" ${5:+--modes $5} "$3" "$4"
