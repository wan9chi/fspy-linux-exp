#!/bin/sh
# INSIDE node:24-alpine: oxlint --type-aware under fspy-cli (musl builds): env of the tsgolint exec chain
apk add --no-cache strace >/dev/null 2>&1
d=/work/tmp/oxchk; rm -rf $d; mkdir -p $d; cd $d
printf "\nimport type { Foo } from './types';\ndeclare const _foo: Foo;\n" > index.ts
export PATH=/src/packages/tools/node_modules/.bin:$PATH TMPDIR=/work/tmp
O=/src/packages/tools/node_modules/.bin/oxlint
for m in new1 new2; do
  echo "=== $m"
  /eb/fspy-cli-$m -o /work/tmp/ox-$m.csv $O --type-aware 2>&1 | tail -3
  echo "types.ts rows: $(grep -c types.ts /work/tmp/ox-$m.csv)"
  strace -f -qq -v -s 400 -e trace=execve,execveat -e signal=none -o /work/tmp/ox-$m.strace /eb/fspy-cli-$m -o /dev/null $O --type-aware >/dev/null 2>&1
  grep -n 'tsgolint' /work/tmp/ox-$m.strace | head -3 | cut -c1-600
  echo "-- execve lines total $(grep -c execve /work/tmp/ox-$m.strace); lines with PATH= : $(grep -c '"PATH=' /work/tmp/ox-$m.strace)"
  grep -v '"PATH=' /work/tmp/ox-$m.strace | grep execve | head -5 | cut -c1-500
done
