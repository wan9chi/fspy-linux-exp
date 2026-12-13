#!/bin/bash
# Rust std's stack-overflow handler on a clamped alternate stack (gate4/altshim.c), untracked and under each fspy-cli.
# usage: rustalt.sh WORKDIR "MODE=BIN ..."   prints one line per (variant, size, mode) and a min line per (variant, mode)
set -u
W=$1; shift; MODES="$1"
here=$(cd "$(dirname "$0")" && pwd)
mkdir -p $W; export TMPDIR=$W/tmp; mkdir -p $TMPDIR
gcc -O2 -shared -fPIC -o $W/altshim.so $here/altshim.c -ldl
rustc -O -o $W/overflow $here/../gateb/src/rust/overflow.rs 2>/dev/null || rustc -O -o $W/overflow $here/../gateb/src/rust/overflow.rs
echo "rustc: $(rustc --version); AT_MINSIGSTKSZ: $(LD_SHOW_AUXV=1 /bin/true | grep MINSIGSTKSZ | awk '{print $2}')"
run() { # variant size mode -> ok|<status>
  local v=$1 n=$2 m=$3 bin=${4:-} out
  if [ $m = untracked ]; then out=$(ALTSHIM_SIZE=$n LD_PRELOAD=$W/altshim.so $W/overflow $v 2>&1; echo "status: rc=$?")
  else out=$(ALTSHIM_SIZE=$n LD_PRELOAD=$W/altshim.so $bin -o /dev/null $W/overflow $v 2>&1); fi
  local msg=no-msg; echo "$out" | grep -q "has overflowed its stack" && msg=msg
  local st=$(echo "$out" | grep -o 'status: .*' | tail -1)
  case "$st" in *"rc=134"*|*"signal: 6 "*) echo "$msg/ABRT";; *"rc=139"*|*"signal: 11 "*) echo "$msg/SEGV";; *) echo "$msg/$st";; esac
}
for v in main thread; do
  for mb in untracked $MODES; do
    m=${mb%%=*}; bin=${mb#*=}; [ $m = untracked ] && bin=
    line="[$v][$m]"
    for n in 0 16384 12288 10240 8192 7168 6144; do line="$line $n=$(run $v $n $m $bin)"; done
    echo "$line"
    lo=4096; hi=65536   # smallest size with msg/ABRT, 128-byte steps
    if [ "$(run $v $hi $m $bin)" != msg/ABRT ]; then echo "min [$v][$m] none<=65536"; continue; fi
    while [ $((hi - lo)) -gt 128 ]; do mid=$(( (lo + (hi - lo) / 2) / 128 * 128 )); [ $mid -le $lo ] && mid=$((lo + 128))
      if [ "$(run $v $mid $m $bin)" = msg/ABRT ]; then hi=$mid; else lo=$mid; fi; done
    echo "min [$v][$m] min_ok=$hi first_fail=$lo ($(run $v $lo $m $bin))"
  done
done
