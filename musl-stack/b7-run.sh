#!/bin/bash
# B7 ETXTBSY first-launch repro driver: fresh TMPDIR per iteration so the launcher is always materialized.
# usage: b7-run.sh BIN THREADS ITER BASEDIR
BIN=$1; T=$2; N=$3; base=$4/b7-$T-$$
mkdir -p $base; ok=0; etx=0; other=0
for i in $(seq 1 $N); do
  d=$base/$i; mkdir -p $d
  out=$(TMPDIR=$d timeout 30 $BIN spawn $T 2>&1 | tail -1)
  case "$out" in OK*) ok=$((ok+1));; *"os error 26"*|*ExecutableFileBusy*) etx=$((etx+1));; *) other=$((other+1)); echo "other: $out";; esac
  rm -rf $d
done
rmdir $base 2>/dev/null
echo "b7 bin=${BIN##*/} threads=$T iter=$N ok=$ok etxtbsy=$etx other=$other"
