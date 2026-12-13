#!/bin/bash
# NEW4 re-check (R1 quick Gate A re-checks on x86-64, R3 Gate B §4.1) on a GitHub-hosted runner.
# env: PARTS (any of: gateb smallalt boehm rt gatea), ONLY (gateb probe list), BUILDS ("name:sha ..."), N9 (Boehm runs
# per mode), RT_N. Slots for the gateb harness: new1 = NEW3, new2 = NEW4.
set -u
R=$GITHUB_WORKSPACE; O=$HOME/out/gate4-$(uname -m); mkdir -p $O
BIN=$HOME/fspy-bin; SLOT=$HOME/slot; mkdir -p $SLOT
bash $R/gateb/build-fspy.sh $BIN $BUILDS > $O/build.log 2>&1 || { echo BUILD FAILED; tail -30 $O/build.log; exit 1; }
chmod +x $BIN/fspy-cli-*
ln -sf $BIN/fspy-cli-new3 $SLOT/fspy-cli-new1; ln -sf $BIN/fspy-cli-new4 $SLOT/fspy-cli-new2; ln -sf $BIN/fspy-cli-main $SLOT/fspy-cli-main
cp $BIN/BUILDS-all.txt $SLOT/BUILDS-all.txt; sha256sum $BIN/fspy-cli-* | tee $O/sha256.txt
{ uname -a; lscpu | grep -E 'Model name|^CPU\(s\)'; LD_SHOW_AUXV=1 /bin/true | grep MINSIGSTKSZ; ldd --version | head -1; } > $O/machine.txt 2>&1
cat $O/machine.txt
has() { case " $PARTS " in *" $1 "*) return 0;; esac; return 1; }
if has smallalt; then
  mkdir -p $O/smallalt; export TMPDIR=$HOME/sa-tmp; mkdir -p $TMPDIR
  gcc -O1 -pthread -o $HOME/smallalt $R/gate4/smallalt.c
  for i in 1 2; do for m in untracked new4 new3 main; do
    if [ $m = untracked ]; then $HOME/smallalt > $O/smallalt/$m-$i.txt 2>&1
    else $BIN/fspy-cli-$m -o $TMPDIR/sa.csv $HOME/smallalt > $O/smallalt/$m-$i.txt 2>&1; fi
  done; done
  grep -H '^min' $O/smallalt/*-1.txt
  unset TMPDIR
fi
if has boehm; then
  sudo sysctl -w kernel.core_pattern=/tmp/cores/core.%e.%p.%t
  W=$HOME/w9; mkdir -p $W/bin; cp $BIN/fspy-cli-new3 $BIN/fspy-cli-new4 $BIN/BUILDS-all.txt $W/bin/
  n=${N9:-300}
  PLAN="orig:untracked:$n orig:new4:$n orig:new3:$n sp:untracked:$n sp:new4:$n sp:new3:$n noalt:untracked:$n noalt:new4:$n noalt:new3:$n noaltq:untracked:100 noaltq:new4:100"
  W=$W R=$R BUILDS="$BUILDS" PLAN="$PLAN" KEEP=2 bash $R/b9/run.sh > $O/b9.log 2>&1
  cp -r $W/out $O/b9; grep B9SUM $O/b9.log
fi
if has rt; then
  W=$HOME/wrt; mkdir -p $W/bin; cp $BIN/fspy-cli-new3 $BIN/fspy-cli-new4 $BIN/BUILDS-all.txt $W/bin/
  W=$W R=$R BUILDS="$BUILDS" RT_MODES="untracked new4 new3" RT_N=${RT_N:-100} bash $R/b9/rt.sh > $O/rt.log 2>&1
  cp -r $W/out $O/rt; grep B10RT $O/rt.log
fi
if has gatea; then
  G=$HOME/ga; cp -r $R/gatea $G
  sed -i 's/for m in new3 new2 main; do/for m in new4 new3 main; do/' $G/a8.sh $G/a11.sh $G/a12.sh
  export GATEA_BIN=$BIN GATEA_WORK=$HOME/gA REPO_ROOT=$R MODES="new4 new3 main"
  mkdir -p $O/gatea
  for s in a8 a11 a12; do bash $G/$s.sh > $O/gatea/$s.txt 2>&1; done
  bash $G/a9-setup.sh > $O/gatea/a9-setup.txt 2>&1
  bash $G/a9.sh > $O/gatea/a9.txt 2>&1
  unset MODES
  for f in $O/gatea/*.txt; do echo "== $f"; tail -n 30 "$f" | cut -c1-250; done
fi
if has b6chk; then
  # altstack-churn / altstack-race64 as in gateb, and variants where every thread disables its stack before unmapping
  # it (no Wasmtime-style "unmapped while registered" thread): separates the B6 pattern from the rest of the probe.
  K=$HOME/b6chk; mkdir -p $K $O/b6chk; S=$R/gateb/src/c; export TMPDIR=$K/tmp; mkdir -p $TMPDIR
  sed 's/if (i & 1) { stack_t d/if (1) { stack_t d/' $S/altstack-churn.c > $K/churn-alldisable.c
  sed 's/if (last && (id % 4 == 0)) {/if (0) {/' $S/altstack-race.c > $K/race-alldisable.c
  for p in altstack-churn altstack-race; do gcc -O2 -pthread -I$S -o $K/$p $S/$p.c; done
  for p in churn-alldisable race-alldisable; do gcc -O2 -pthread -I$S -o $K/$p $K/$p.c; done
  for p in altstack-churn churn-alldisable altstack-race race-alldisable; do for i in 1 2 3; do for m in untracked new4 new3; do
    if [ $m = untracked ]; then o=$($K/$p 2>&1; echo "rc=$?"); else o=$($BIN/fspy-cli-$m -o /dev/null $K/$p 2>&1); fi
    echo "[$p][$m][$i] $(echo "$o" | tr '\n' ' ' | cut -c1-240)" | tee -a $O/b6chk/b6chk.txt
  done; done; done
  unset TMPDIR
  bash $R/gate4/rustalt.sh $HOME/rustalt "new4=$BIN/fspy-cli-new4 new3=$BIN/fspy-cli-new3 main=$BIN/fspy-cli-main" > $O/b6chk/rustalt.txt 2>&1
  cat $O/b6chk/rustalt.txt
fi
if has gateb; then
  export GATEB_BIN=$SLOT GATEB_WORK=$HOME/gb GATEB_OUT=$O/gateb MODES=untracked,main,new1,new2 ONLY="$ONLY" PERPR=none
  bash $R/gateb/ci-gha.sh > $O/gateb.log 2>&1
  tail -5 $O/gateb.log; cat $O/gateb/main/summary-table.md 2>/dev/null | head -80
fi
echo JOB-DONE
