#!/bin/bash
# crust c4-build-task on the codespace: does main or new record the TMPDIR itself (Read/ReadWrite)? 2 rounds of new1,main,new2
T=~/exp/triage/crust; mkdir -p $T; export EXP_RESULTS=$T/results; cd ~/exp
python3 -I harness/lane.py prep chenxin-yan__crust --lane t1 > $T/prep.log 2>&1
for i in 1 2; do
  python3 -I harness/lane.py case chenxin-yan__crust c4-build-task --lane t1 --cpus 0-3 --modes new1,main,new2 > /dev/null 2>&1
  d=$EXP_RESULTS/chenxin-yan__crust/c4-build-task
  for m in new1 main new2; do
    echo "round $i $m rc=$(python3 -I -c "import json;print(json.load(open('$d/runs.json'))['$m'].get('rc'))") TMPDIR rows: $(zcat $d/$m.raw.gz | grep -E '(exp/tmp|exp-tmp)/t1/?\.?"' | sort -u | tr '\n' ' ') miniflare rows: $(zcat $d/$m.raw.gz | grep -c 'tmp/t1/miniflare-')"
  done
done
echo DONE
