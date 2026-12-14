#!/bin/sh
# INSIDE node:24-alpine: how often does oxlint exec tsgolint with envp=NULL? 10 runs each: untracked, VM-built static NEW2, CI-config NEW2
apk add --no-cache strace >/dev/null 2>&1
d=/work/tmp/oxchk8; rm -rf $d; mkdir -p $d; cd $d
printf "\nimport type { Foo } from './types';\ndeclare const _foo: Foo;\n" > index.ts
export PATH=/src/packages/tools/node_modules/.bin:$PATH TMPDIR=/work/tmp
O=/src/packages/tools/node_modules/.bin/oxlint
for w in untracked /eb/fspy-cli-new2 /out/fspy-cli-new2-ctrdbg /eb/fspy-cli-new1; do
  nul=0; ok=0
  for i in 1 2 3 4 5 6 7 8 9 10; do
    if [ $w = untracked ]; then strace -f -qq -s 40 -e trace=execve -e signal=none -o /work/tmp/ox8.strace $O --type-aware >/dev/null 2>&1
    else strace -f -qq -s 40 -e trace=execve -e signal=none -o /work/tmp/ox8.strace $w -o /dev/null $O --type-aware >/dev/null 2>&1; fi
    if grep -q 'execve("[^"]*bin/tsgolint", \[.*\], NULL' /work/tmp/ox8.strace; then nul=$((nul+1)); else ok=$((ok+1)); fi
  done
  echo "$w: envp NULL $nul/10, populated $ok/10"
done
