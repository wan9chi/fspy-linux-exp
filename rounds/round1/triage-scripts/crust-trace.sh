#!/bin/bash
# crust c4 on the codespace: which syscall touches TMPDIR itself? untracked and under new, 2 rounds each
set -u
mkdir -p ~/exp/tools/strace-pkg && cd ~/exp/tools/strace-pkg
[ -x usr/bin/strace ] || { apt-get download strace > /dev/null 2>&1 && dpkg -x strace_*.deb . ; }
S=~/exp/tools/strace-pkg/usr/bin/strace; $S -V | head -1
T=~/exp/triage/crust; cd ~/exp
for i in 1 2; do for mode in untracked new; do
  o=$T/$mode$i.strace; rm -f $o $o.csv
  python3 -I ~/exp/cs-trace.py $S chenxin-yan__crust c4-build-task $o $mode
  echo "round $i $mode: syscalls on TMPDIR itself:"
  grep -E '"(/home/vscode/exp/tmp/t1|/tmp/exp-tmp/t1)/?"|<(/home/vscode/exp/tmp/t1|/tmp/exp-tmp/t1)>, "\."' $o | sed -E 's/^([0-9]+) /\1 /' | cut -c1-220 | head -8
  [ -f $o.csv ] && echo "  csv TMPDIR rows: $(grep -E '(exp/tmp|exp-tmp)/t1/?\.?"' $o.csv | sort -u | tr '\n' ' ')"
  gzip -f $o
done; done
echo DONE
