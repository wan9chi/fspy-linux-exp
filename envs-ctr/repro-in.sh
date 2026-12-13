#!/bin/bash
# INSIDE the container: repeat the two probes that failed once at NEW3 on x86 E3 (boehm-gc-altstack SEGV, sig-pipe-int
# missing out.txt). env: B (bin dir), MODES (space list), N (direct boehm runs per mode), P (probe-suite loops)
export PATH=/root/.cargo/bin:/w/tools/shims-v24:/w/tools/node-v24/bin:$PATH RUSTUP_TOOLCHAIN=$(cat $B/TOOLCHAIN)
O=/w/out/repro; mkdir -p $O /w/rp/tmp; export TMPDIR=/w/rp/tmp
ulimit -c unlimited; mkdir -p /tmp/cores /w/out/repro/cores   # host core_pattern = /tmp/cores/core.%e.%p.%t (job.sh)
gcc -O1 -g -o /w/rp/boehm /probes/src/c/boehm.c -lpthread -lgc || { echo "boehm build failed"; exit 1; }
for m in $MODES; do
  : > $O/boehm-$m.txt
  for i in $(seq $N); do
    if [ $m = untracked ]; then /w/rp/boehm > /w/rp/o.txt 2>&1; rc=$?
    else $B/fspy-cli-$m -o /dev/null /w/rp/boehm > /w/rp/o.txt 2>&1; rc=$?; fi
    echo "rc=$rc $(grep -o 'checksum=[0-9]*' /w/rp/o.txt; grep -o 'signal: [0-9]* (SIG[A-Z]*)' /w/rp/o.txt)" >> $O/boehm-$m.txt
  done
  for c in /tmp/cores/core.*; do [ -f "$c" ] || continue
    gdb -batch -ex "info proc mappings" -ex "thread apply all bt" -ex "info registers" -ex "x/8i \$pc" /w/rp/boehm "$c" > /w/out/repro/cores/$(basename $c)-$m.gdb.txt 2>&1
    gzip -c "$c" > /w/out/repro/cores/$(basename $c)-$m.gz; rm -f "$c"; done
  echo "boehm direct $m: $(sort $O/boehm-$m.txt | uniq -c | tr '\n' ';')" | tee -a $O/summary.txt
done
ms=$(echo $MODES | tr ' ' ,)
for j in $(seq $P); do
  /probes/run-probes.sh --bin-dir $B --modes $ms --out $O/p$j --work /w/rp/gb --only boehm-gc-altstack,sig-pipe-int --repeat-failing 0 > $O/p$j.log 2>&1
done
cat $O/p*/results.jsonl | python3 -I -c "
import json,sys,collections
c=collections.Counter()
for l in sys.stdin:
    d=json.loads(l)
    if d.get('type')=='run': c[(d['probe'],d['mode'],d['verdict'],d.get('note','')[:80])]+=1
for k,v in sorted(c.items()): print(v,*k)" | tee -a $O/summary.txt
echo REPRO-DONE
