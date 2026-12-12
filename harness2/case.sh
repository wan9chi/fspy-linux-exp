#!/bin/bash
# case.sh LANE CPUS SLUG CASE_ID [MODES]  -- run one case's modes (default untracked,main,new1,new2)
H=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
EXP=${EXP:-$(dirname "$H")}
exec python3 -I "$H/lane.py" case --lane "$1" --cpus "$2" ${5:+--modes $5} "$3" "$4"
