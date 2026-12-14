#!/bin/sh
# INSIDE node:24-alpine: how often does oxlint exec tsgolint with envp=NULL? 10 runs each: untracked, VM-built static NEW2, CI-config NEW2
apk add --no-cache strace >/dev/null 2>&1
d=/work/tmp/oxchk8; rm -rf $d; mkdir -p $d; cd $d
printf "\nimport type { Foo } from './types';\ndeclare const _foo: Foo;\n" > index.ts
export PATH=/src/packages/tools/node_modules/.bin:$PATH TMPDIR=/work/tmp
O=/src/packages/tools/node_modules/.bin/oxlint
for w in /out/fspy-cli-new2-ctrrel /out/fspy-cli-new2-ctrdbg; do
  nul=0; ok=0
  for i in 1 2 3 4 5 6 7 8 9 10; do
    if [ $w = untracked ]; then strace -f -qq -s 40 -e trace=execve -e signal=none -o /work/tmp/ox8.strace $O --type-aware >/dev/null 2>&1
    else strace -f -qq -s 40 -e trace=execve -e signal=none -o /work/tmp/ox8.strace $w -o /dev/null $O --type-aware >/dev/null 2>&1; fi
    if grep -q 'execve("[^"]*bin/tsgolint", \[.*\], NULL' /work/tmp/ox8.strace; then nul=$((nul+1)); else ok=$((ok+1)); fi
  done
  echo "$w: envp NULL $nul/10, populated $ok/10"
done
echo "--- syscalls of the posix_spawn child (ctrdbg vs ctrrel): counts by name"
for w in /out/fspy-cli-new2-ctrrel /out/fspy-cli-new2-ctrdbg; do
  strace -f -qq -s 40 -e signal=none -o /work/tmp/ox9.strace $w -o /dev/null $O --type-aware >/dev/null 2>&1
  c=$(grep -B1000 'execve("[^"]*bin/tsgolint"' /work/tmp/ox9.strace | grep 'CLONE_VFORK' | tail -1 | grep -o '= [0-9]*' | tr -dc 0-9)
  [ -z "$c" ] && c=$(grep 'execve("[^"]*bin/tsgolint"' /work/tmp/ox9.strace | head -1 | awk '{print $1}')
  echo "$w child=$c: $(awk -v p=$c '$1==p' /work/tmp/ox9.strace | grep -o '^[0-9]* *[a-z_0-9]*(' | awk '{print $2}' | sort | uniq -c | tr '\n' ' ')"
done
