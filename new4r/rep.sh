#!/bin/bash
# rep.sh LABEL MODE N DIR -- PROGRAM ARGS...: run PROGRAM (absolute path) N times in DIR, untracked or under
# $B/fspy-cli-MODE. Env: PRE (shell run before each run), OKGREP (log must match), BADGREP (log must not match),
# TO (timeout s, default 300), OUTD (where per-run logs and the tally go).
# Crashes: the core_pattern pipe (corelog.sh) logs the crashing thread's comm/pid/tid; the first cores are analysed
# with gdb (si_signo, si_code, si_addr, crashing thread backtrace) and deleted.
set -u
L=$1; M=$2; N=$3; D=$4; shift 5
B=${GATEA_BIN:?}; TO=${TO:-300}; OUTD=${OUTD:?}; mkdir -p "$OUTD/$L"
f=$OUTD/$L/$M.txt; : > $f
cd "$D"
ok=0; seg=0; other=0; ulimit -c unlimited
for i in $(seq $N); do
  [ -n "${PRE:-}" ] && eval "$PRE"
  sudo sh -c ': > /tmp/cores/meta.txt; rm -f /tmp/cores/core.*' 2>/dev/null
  t0=$(date +%s.%N)
  if [ $M = untracked ]; then timeout -k 5 $TO "$@" > run.log 2>&1; rc=$?
    if [ $rc -gt 128 ] && [ $rc -lt 160 ]; then s="signal: $((rc-128))"; [ $((rc-128)) = 11 ] && s="signal: 11 (SIGSEGV)"; else s="exit status: $rc"; fi
  else timeout -k 5 $TO $B/fspy-cli-$M -o /dev/null "$@" > run.log 2>&1; rc=$?; s=$(grep -ao 'status: .*' run.log | tail -1 | sed 's/^status: //'); [ -z "$s" ] && s="cli rc=$rc"; fi
  [ $rc = 124 ] && s="timeout"
  w=$(echo "$(date +%s.%N) - $t0" | bc)
  meta=$(cut -d' ' -f2- /tmp/cores/meta.txt 2>/dev/null | tr '\n' ';')
  cls=other
  case "$s" in
    "exit status: 0"*) cls=ok
      [ -n "${OKGREP:-}" ] && ! grep -aqE "$OKGREP" run.log && cls=other
      [ -n "${BADGREP:-}" ] && grep -aqE "$BADGREP" run.log && cls=other ;;
    *SIGSEGV*|"signal: 11"*) cls=sigsegv ;;
  esac
  case $cls in ok) ok=$((ok+1));; sigsegv) seg=$((seg+1));; *) other=$((other+1));; esac
  printf "run %d %s %.1fs | %s | cores: %s\n" $i $cls $w "$s" "$meta" >> $f
  if [ $cls != ok ]; then tail -c 300000 run.log > "$OUTD/$L/$M-run$i.log"; fi
  # gdb on the first kept core of the first 2 crashing runs per mode
  if [ $cls = sigsegv ] && [ $seg -le 2 ]; then
    for c in /tmp/cores/core.*; do [ -f "$c" ] || continue
      exe=$(sudo file "$c" | grep -o "execfn: '[^']*'" | cut -d"'" -f2)
      [ -n "$exe" ] && [ ! -x "$exe" ] && exe=$(command -v "$exe")
      sudo timeout 120 gdb -batch -ex 'set pagination off' -ex 'p $_siginfo.si_signo' -ex 'p $_siginfo.si_code' \
        -ex 'p $_siginfo._sifields._sigfault.si_addr' -ex 'info threads' -ex 'bt 25' -ex 'info sharedlibrary' \
        ${exe:-} "$c" > "$OUTD/$L/$M-run$i-$(basename $c).gdb.txt" 2>&1
      break
    done
  fi
done
sudo sh -c 'rm -f /tmp/cores/core.*' 2>/dev/null
echo "REP $L $M: ok=$ok sigsegv=$seg other=$other (of $N)" | tee -a "$OUTD/summary.txt"
