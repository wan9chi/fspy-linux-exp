#!/bin/bash
# clean-repo.sh SLUG -- delete every lane's working copy of a repo
H=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
EXP=${EXP:-$(dirname "$H")}
for d in "$EXP"/lanes/*/work/"$1"; do [ -d "$d" ] && rm -rf "$d" && echo "removed $d"; done
exit 0
