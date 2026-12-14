#!/bin/bash
# tallyo c2-check-types: peak maps per mode, 3 rounds. houston c3-build: root postcss.config.* probes per mode, 3 rounds.
T=$HOME/exp/triage/th; mkdir -p $T; export EXP_RESULTS=$T/results; cd ~/exp
python3 -I harness/lane.py prep alexgaudon__tallyo --lane t1 > $T/prep-tallyo.log 2>&1
python3 -I harness/lane.py prep theogmiguel__houston --lane t2 > $T/prep-houston.log 2>&1
for i in 1 2 3; do
  python3 -I harness/lane.py case alexgaudon__tallyo c2-check-types --lane t1 --cpus 6-7 --modes untracked,new1,main,new2 > /dev/null 2>&1
  echo "tallyo round $i peak maps: $(python3 -I -c "import json;r=json.load(open('$EXP_RESULTS/alexgaudon__tallyo/c2-check-types/runs.json'));print({m: r[m].get('peak_maps') for m in ('untracked','new1','main','new2') if m in r})")"
  python3 -I harness/lane.py case theogmiguel__houston c3-build --lane t2 --cpus 6-7 --modes new1,main,new2 > /dev/null 2>&1
  d=$EXP_RESULTS/theogmiguel__houston/c3-build
  for m in new1 main new2; do echo "houston round $i $m root postcss.config.*: $(zcat $d/$m.raw.gz | grep -oE 'work/theogmiguel__houston/postcss\.config\.[a-z]+"' | sed 's#.*/##; s#"##' | sort | tr '\n' ' ')"; done
done
echo DONE
