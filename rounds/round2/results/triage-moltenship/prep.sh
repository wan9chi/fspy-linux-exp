#!/bin/bash
set -u
T=$HOME/exp/r2/triage/moltenship
mkdir -p $T/lane $T/results $HOME/exp/r2/tmp/moltenship
[ -e $HOME/exp/r2/lanes/molten ] || ln -s $T/lane $HOME/exp/r2/lanes/molten
cd $HOME/exp/r2/harness
EXP_RESULTS=$T/results taskset -c 4-5 python3 -I lane.py prep --lane molten Moltenship__time > $T/prep.json 2>&1
echo "prep rc=$?" >> $T/prep.json
