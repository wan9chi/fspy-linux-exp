#!/bin/bash
# Wait for the `node .../next build` process (after its last exec), attach lldb as root (ptrace_scope=1), let SIGSYS
# and other benign signals pass, and on the first stop dump registers, the faulting code and the memory map.
# usage: cs-lldb.sh OUTPREFIX
OUT=$1
PID=
for i in $(seq 1 1200); do
  for p in $(pgrep -u vscode node; pgrep -u vscode fspy_preload); do
    c=$(tr '\0' ' ' < /proc/$p/cmdline 2>/dev/null)
    case "$c" in "node "*"next/dist/bin/next build"*) PID=$p; break 2;; esac
  done
  sleep 0.2
done
[ -z "$PID" ] && { echo "no next build process"; exit 1; }
echo "attach $PID $(date -u +%T)" > $OUT.lldb
cp /proc/$PID/maps $OUT.maps0 2>/dev/null
sudo lldb -p $PID --batch \
  -o "process handle SIGSYS -s false -n false -p true" \
  -o "process handle SIGCHLD -s false -n false -p true" \
  -o "process handle SIGPIPE -s false -n false -p true" \
  -o "process handle SIGUSR1 -s false -n false -p true" \
  -o "process handle SIGUSR2 -s false -n false -p true" \
  -o "process handle SIGPROF -s false -n false -p true" \
  -o "process handle SIGWINCH -s false -n false -p true" \
  -o "process handle SIGURG -s false -n false -p true" \
  -o continue \
  -k "thread list" \
  -k "register read --all" \
  -k "disassemble -s \$pc-48 -c 24" \
  -k "memory read -fx -s8 -c64 \$sp" \
  -k "memory read --force -fx -s8 -c512 \$sp-4096" \
  -k "thread backtrace all -c 12" \
  -k "platform shell cp /proc/$PID/maps $OUT.maps1" \
  -k "platform shell cat /proc/$PID/status > $OUT.status1" \
  -k "process kill" \
  >> $OUT.lldb 2>&1
echo "lldb exit $? $(date -u +%T)" >> $OUT.lldb
