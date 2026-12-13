#!/bin/bash
# B9 runner (inside the bookworm container, or on the bare runner). env:
#   W      work dir (results in $W/out)
#   R      repo checkout (read-only use)
#   BUILDS "name:sha ..." fspy-cli builds (gateb/build-fspy.sh)
#   PLAN   "variant:mode:N ..." variant in orig sp noreg noalt plain; mode untracked or a build name
#   KEEP   gzipped cores kept per plan item (default 4)
set -u
export TMPDIR=$W/rp/tmp; mkdir -p $W/out/cores $W/rp/tmp /tmp/cores
O=$W/out
{ uname -a; ldd --version 2>&1 | head -1; dpkg -s libgc1 2>/dev/null | grep -E '^Version'; grep -E 'Seccomp|NoNewPrivs' /proc/self/status
  cat /proc/sys/kernel/core_pattern; nproc; } > $O/env.txt 2>&1
cat $O/env.txt
bash $R/gateb/build-fspy.sh $W/bin $BUILDS > $O/build.log 2>&1 || { echo BUILD FAILED; tail -30 $O/build.log; exit 1; }
cp $W/bin/BUILDS-all.txt $O/BUILDS.txt; cat $O/BUILDS.txt
S=$R/b9/src/boehm-var.c
gcc -O1 -g -o $W/rp/orig $R/gateb/src/c/boehm.c -lpthread -lgc &&
gcc -O1 -g -o $W/rp/sp $S -lpthread -lgc &&
gcc -O1 -g -DNOREG -o $W/rp/noreg $S -lpthread -lgc &&
gcc -O1 -g -DNOALT -DMAINRAISE -o $W/rp/noalt $S -lpthread -lgc &&
gcc -O1 -g -DNOALT -DMAINRAISE -DQUERY -o $W/rp/noaltq $S -lpthread -lgc &&
gcc -O1 -g -DNOALT -DNOSIG -DMAINRAISE -o $W/rp/plain $S -lpthread -lgc || { echo "gcc failed"; exit 1; }
ulimit -c unlimited
for item in $PLAN; do
  v=${item%%:*}; rest=${item#*:}; m=${rest%%:*}; n=${rest#*:}
  f=$O/$v-$m.txt; : > $f; rm -f /tmp/cores/core.* 2>/dev/null
  t0=$(date +%s)
  for i in $(seq $n); do
    if [ $m = untracked ]; then $W/rp/$v > $W/rp/o.txt 2>&1; rc=$?
    else $W/bin/fspy-cli-$m -o /dev/null $W/rp/$v > $W/rp/o.txt 2>&1; rc=$?; fi
    echo "rc=$rc $(grep -o 'checksum=[0-9]*' $W/rp/o.txt) $(grep -o 'signal: [0-9]* (SIG[A-Z]*)' $W/rp/o.txt) | $(grep -o 'hsp .*' $W/rp/o.txt) | $(grep -o 'other_by_thread.*' $W/rp/o.txt) | $(grep -o 'other_by_raise.*' $W/rp/o.txt) | $(grep -o 'query .*' $W/rp/o.txt)" >> $f
  done
  k=0
  for c in /tmp/cores/core.*; do [ -f "$c" ] || continue
    b=$(basename $c)-$v-$m
    CORE=$c gdb -batch -ex 'set pagination off' -x $R/b9/gdb_sp.py -ex 'thread apply all bt 12' $W/rp/$v "$c" > $O/cores/$b.gdb.txt 2>&1
    k=$((k+1)); [ $k -le ${KEEP:-4} ] && gzip -c "$c" > $O/cores/$b.gz; rm -f "$c"
  done
  out=$(cut -d'|' -f1 $f | sort | uniq -c | tr -s ' ' | tr '\n' ';')
  hsp=$(cut -d'|' -f2 $f | awk '{for(i=1;i<=NF;i++){split($i,a,"="); if(a[1]=="alt")A+=a[2]; if(a[1]=="stack")S+=a[2]; if(a[1]=="other")X+=a[2]}} END{printf "h_sp_totals alt=%d stack=%d other=%d", A,S,X}')
  byt=$(cut -d'|' -f3 $f | awk '{for(i=2;i<=NF;i++)T[i-2]+=$i} END{printf "other_by_thread"; for(i=0;i<10;i++) printf " %d", T[i]}')
  byr=$(cut -d'|' -f4 $f | awk '{for(i=2;i<=NF;i++){split($i,a,"/"); O[i-2]+=a[1]; N[i-2]+=a[2]}} END{printf "other_by_raise"; for(i=0;i<4;i++) printf " %d/%d", O[i], N[i]}')
  qs=$(cut -d'|' -f5 $f | awk '{for(i=2;i<=NF;i++){split($i,a,"="); Q[a[1]]+=a[2]}} END{if(Q["n"]) printf "query n=%d pre_enabled=%d h_enabled=%d h_onstack=%d", Q["n"], Q["pre_enabled"], Q["h_enabled"], Q["h_onstack"]}')
  echo "B9SUM $v $m n=$n cores=$k $(( $(date +%s) - t0 ))s :$out $hsp | $byt | $byr | $qs" | tee -a $O/summary.txt
done
grep -h '^B9 thread.*handler_chain=.*>h>' $O/cores/*.gdb.txt 2>/dev/null | head -5
echo RUN-DONE
