#!/bin/sh
# INSIDE an E1 container: recompute xcheck.json for a finished case from its kept strace log. usage: xcheck-redo.sh SLUG CASE LANE
R=/w/exp/results/$1/$2; W=/w/exp/lanes/$3/work/$1
gunzip -k -f $R/strace.txt.gz
python3 -I /scripts/xcheck.py $R/strace.txt $W $R $W /w/exp/tmp/$3 > $R/xcheck2.json
rm -f $R/strace.txt
