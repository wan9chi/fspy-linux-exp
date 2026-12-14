#!/bin/bash
# After the lldb rounds: boardsesh c1-typecheck under new, strace recording sigaltstack/exit calls and
# SIGSYS/SIGSEGV deliveries, so the crashing tokio thread's last traps and alternate-stack state show.
while ! grep -q '^LLDB-DONE' ~/exp/triage/cs-bs-lldb2.txt 2>/dev/null; do sleep 15; done
R=~/exp/triage/boardsesh/runs
STRACE_FILTER='["-e", "trace=sigaltstack,exit", "-e", "signal=SIGSEGV,SIGSYS,SIGBUS"]' \
  python3 -I ~/exp/triage/cs-signals.py boardsesh__boardsesh c1-typecheck new $R/sig.1 strace
T=$(grep -m1 "SIGSEGV {" $R/sig.1.strace | cut -d' ' -f1)
echo "crash tid: $T"
[ -n "$T" ] && grep "^$T " $R/sig.1.strace | tail -12 | cut -c1-260
echo STRACE-DONE
