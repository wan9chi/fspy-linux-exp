#!/bin/bash
# B10 impact on real runtimes (bare runner): Go (pure and cgo) and HotSpot under untracked and each build.
# env: W, R, BUILDS, RT_MODES ("untracked new2 ..."), RT_N (passed through job.sh)
set -u
O=$W/out; mkdir -p $O $W/rt $W/rp/tmp; export TMPDIR=$W/rp/tmp
bash $R/gateb/build-fspy.sh $W/bin $BUILDS > $O/build.log 2>&1 || { echo BUILD FAILED; tail -30 $O/build.log; exit 1; }
cp $W/bin/BUILDS-all.txt $O/BUILDS.txt
cp $R/b9/rt/*.go $R/b9/rt/*.java $W/rt/
( cd $W/rt && go mod init b9rt > /dev/null 2>&1; mkdir -p g c && cp gostress.go g/ && cp cgostress.go c/
  go build -o gostress ./g && CGO_ENABLED=1 go build -o cgostress ./c && javac -d . JStress.java ) || { echo "rt build failed"; exit 1; }
JAVA=$(readlink -f "$(command -v java)")
{ go version; "$JAVA" -version 2>&1 | head -2; } | tee $O/rt-versions.txt
ulimit -c 0
for prog in gostress cgostress java; do
  for m in $RT_MODES; do
    f=$O/rt-$prog-$m.txt; : > $f
    case $prog in java) cmd="$JAVA -cp $W/rt JStress";; *) cmd=$W/rt/$prog;; esac
    for i in $(seq $RT_N); do
      if [ $m = untracked ]; then $cmd > $W/rp/o.txt 2>&1; rc=$?
      else $W/bin/fspy-cli-$m -o /dev/null $cmd > $W/rp/o.txt 2>&1; rc=$?; fi
      echo "rc=$rc $(grep -o 'checksum=[0-9]*' $W/rp/o.txt | head -1) $(grep -o 'status: .*' $W/rp/o.txt | head -1) $(grep -m1 -o 'fatal error.*\|SIGSEGV.*\|panic.*\|# A fatal error.*' $W/rp/o.txt | cut -c1-80)" >> $f
      [ $rc != 0 ] || grep -q 'exit status: 0' $W/rp/o.txt || [ $m = untracked ] || cp $W/rp/o.txt $O/rt-$prog-$m-fail-$i.txt
    done
    echo "B10RT $prog $m n=$RT_N : $(sort $f | uniq -c | tr -s ' ' | tr '\n' ';')" | tee -a $O/summary.txt
  done
done
echo RT-DONE
