#!/bin/sh
N=$1; D=$2
echo $$ > "$D/ready.$N.tmp"; mv "$D/ready.$N.tmp" "$D/ready.$N"
case $N in
1) while [ ! -e "$D/go" ]; do sleep 0.05; done
   i=0; while [ $i -lt 200 ]; do echo "line $i"; i=$((i+1)); done ;;
2) while read -r l; do echo "s2 $l"; done ;;
3) while read -r l; do echo "$l"; done > "$D/out.txt"; echo done > "$D/stage3.done" ;;
esac
