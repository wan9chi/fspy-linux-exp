#!/bin/bash
# next build untracked, under round 1's build and under #1106; print status and sigaltstack/thread-exit activity.
export PATH=$HOME/node-v24.21.0-linux-arm64/bin:$PATH TMPDIR=/var/tmp/x NEXT_TELEMETRY_DISABLED=1
cd /var/tmp/x/b6next
run() { rm -rf .next; local t0=$(date +%s.%N); "$@" > /var/tmp/x/b6next.log 2>&1; local rc=$?; printf "  rc=%s %.1fs | %s\n" $rc "$(echo "$(date +%s.%N) - $t0" | bc)" "$(grep -E "Compiled|Segmentation|signal|Error|error" /var/tmp/x/b6next.log | head -3 | tr '\n' ' ')"; }
echo "untracked:"; run node_modules/.bin/next build
echo "new1:"; run ~/exp/bin/fspy-cli-new -o /dev/null node_modules/.bin/next build
echo "1106:"; run ~/exp/bin/fspy-cli-13-virtual-altstack -o /dev/null node_modules/.bin/next build
echo "strace untracked (sigaltstack + exits):"
rm -rf .next; strace -f -qq -e trace=sigaltstack,munmap,exit -o /var/tmp/x/b6next.strace node_modules/.bin/next build >/dev/null 2>&1
grep -c "sigaltstack({ss_sp" /var/tmp/x/b6next.strace; grep -E "sigaltstack\(\{ss_sp=0x[0-9a-f]+, ss_flags=0, ss_size=262144" /var/tmp/x/b6next.strace | head -3; grep -E " exit\(" /var/tmp/x/b6next.strace | wc -l
