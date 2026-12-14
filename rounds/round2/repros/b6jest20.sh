#!/bin/bash
# Run the Jest repro 20 times under round 1's build and under #1106.
export PATH=$HOME/node-v24.21.0-linux-arm64/bin:$PATH TMPDIR=/var/tmp/x
cd /var/tmp/x/b6jest
for v in new 13-virtual-altstack; do
  crash=0; ok=0
  for i in $(seq 20); do
    rm -rf .jest-cache
    s=$(~/exp/bin/fspy-cli-$v -o /dev/null node_modules/.bin/jest 2>&1 | grep -o "status: .*")
    case "$s" in *"exit status: 0"*) ok=$((ok+1));; *SIGSEGV*) crash=$((crash+1));; *) echo "  other: $s";; esac
  done
  echo "$v: ok=$ok sigsegv=$crash"
done
