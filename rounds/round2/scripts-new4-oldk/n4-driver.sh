#!/bin/bash
# inside r2-rocky8 / r2-u2204: NEW4 old-kernel re-check (R8). Idempotent per step (markers in ~/r2/n4/done/).
# usage: n4-driver.sh rocky8|u2204     bin-n4 slots: new1 = NEW3, new2 = NEW4 (harness mapping)
E=$1; N=~/r2/n4; mkdir -p $N/logs $N/done $N/boehm
step() { local s=$1; shift
  [ -e $N/done/$s ] && { echo "skip $s"; return; }
  echo "== $s start $(date -u +%T)"; "$@"; local rc=$?
  echo "== $s rc=$rc end $(date -u +%T)"; touch $N/done/$s; }
src() { rm -rf ~/r2/src/new4; mkdir -p ~/r2/src/new4 && cd ~/r2/src/new4 && tar -xf $N/new4.tar && find . -type f -exec touch {} +; }
build() { bash ~/r2/build-cli.sh new4 > $N/logs/build.log 2>&1; tail -3 $N/logs/build.log
  mkdir -p ~/r2/bin-n4; ln -sf ~/r2/bin/fspy-cli-main ~/r2/bin-n4/fspy-cli-main; ln -sf ~/r2/bin/fspy-cli-new3 ~/r2/bin-n4/fspy-cli-new1; ln -sf ~/r2/bin/fspy-cli-new4 ~/r2/bin-n4/fspy-cli-new2
  sha256sum ~/r2/bin/fspy-cli-new4 ~/r2/bin/fspy-cli-new3 ~/r2/bin/fspy-cli-main | tee $N/bins.sha256; }
probes() { sed -e 's#bin-n3"#bin-n4"#; s#gateB-n3"#gateB-n4"#' $HOME/r2/n3/probes-env.sh > $N/probes-env.sh; chmod +x $N/probes-env.sh; grep -n "bin-n4\|gateB-n4\|n3/probes" $N/probes-env.sh
  $N/probes-env.sh --modes untracked,main,new1,new2 --out $N/gateB --cpus 0-3 --repeat-failing 3 \
    --only 'rust-overflow-*,go-preempt,esbuild-bundle,tsgo-typecheck,asan-*,altstack-*,fork500,vfork-sigaltstack,nested-autodisarm,boehm-gc-altstack,dotnet-hello,ident-*' > $N/logs/gateB.log 2>&1
  echo "probes rc=$?"; tail -3 $N/logs/gateB.log; }
blocksig() { ( . ~/r2/env.sh 24 >/dev/null 2>&1; export TMPDIR=$HOME/r2/tmp/gateB-n4b; mkdir -p $TMPDIR
  $HOME/r2/n3/gateb/run-probes.sh --bin-dir $HOME/r2/bin-n4 --work $TMPDIR/work --modes untracked,main,new1,new2 --out $N/gateB-blocksig --cpus 0-3 --only 'blocksig-*' ) > $N/logs/blocksig.log 2>&1; echo "blocksig rc=$?"; tail -4 $N/logs/blocksig.log; }
boehm() { B=$N/boehm; cd $B; S=$N/boehm-var.c
  gcc -O1 -g -o $B/orig ~/r2/n3/probes/src/c/boehm.c -lpthread -lgc && gcc -O1 -g -o $B/sp $S -lpthread -lgc &&
  gcc -O1 -g -DNOALT -DMAINRAISE -o $B/noalt $S -lpthread -lgc || { echo "gcc failed"; return 1; }
  for v in orig sp noalt; do for m in untracked main new3 new4; do
    f=$B/$v-$m.txt; : > $f; t0=$(date +%s)
    for i in $(seq ${NB:-100}); do
      if [ $m = untracked ]; then timeout 120 $B/$v > $B/o.txt 2>&1; rc=$?
      else timeout 120 ~/r2/bin/fspy-cli-$m -o /dev/null $B/$v > $B/o.txt 2>&1; rc=$?; fi
      echo "rc=$rc $(grep -o 'checksum=[0-9]*' $B/o.txt) $(grep -o 'signal: [0-9]* (SIG[A-Z]*)' $B/o.txt) $(grep -o 'exit status: [0-9]*' $B/o.txt) | $(grep -o 'hsp .*' $B/o.txt) | $(grep -o 'other_by_thread.*' $B/o.txt)" >> $f
    done
    out=$(cut -d'|' -f1 $f | sort | uniq -c | tr -s ' ' | tr '\n' ';')
    hsp=$(cut -d'|' -f2 $f | awk '{for(i=1;i<=NF;i++){split($i,a,"="); if(a[1]=="alt")A+=a[2]; if(a[1]=="stack")S+=a[2]; if(a[1]=="other")X+=a[2]}} END{printf "h_sp alt=%d stack=%d other=%d", A,S,X}')
    echo "B9SUM $E $v $m n=${NB:-100} $(( $(date +%s) - t0 ))s :$out $hsp" | tee -a $B/summary.txt
  done; done; }
step src src; step build build; step probes probes; step blocksig blocksig; step boehm boehm
echo "ALL-DONE $(date -u +%T)"
