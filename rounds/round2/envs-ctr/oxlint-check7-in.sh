#!/bin/sh
# INSIDE node:24-alpine: process syscalls around the tsgolint spawn, test binary vs fspy-cli (same build config)
apk add --no-cache strace >/dev/null 2>&1
T=/src/$(sed -n "s/.*Executable tests\/oxlint.rs (\(.*\))/\1/p" /logs/ox3-build.log)
cd /src/crates/fspy
CARGO_MANIFEST_DIR=/src/crates/fspy TMPDIR=/work/tmp RUST_TEST_THREADS=1 strace -f -qq -s 120 -e trace=execve,clone,clone3,vfork,fork,wait4,exit_group -e signal=none -o /work/tmp/ox7-test.strace $T oxlint_type_aware --ignored > /dev/null 2>&1
d=/work/tmp/oxchk7; rm -rf $d; mkdir -p $d; cd $d
printf "\nimport type { Foo } from './types';\ndeclare const _foo: Foo;\n" > index.ts
PATH=/src/packages/tools/node_modules/.bin:$PATH TMPDIR=/work/tmp strace -f -qq -s 120 -e trace=execve,clone,clone3,vfork,fork,wait4,exit_group -e signal=none -o /work/tmp/ox7-cli.strace /out/fspy-cli-new2-ctrdbg -o /dev/null /src/packages/tools/node_modules/.bin/oxlint --type-aware >/dev/null 2>&1
for f in test cli; do
  echo "=== $f: lines around the tsgolint exec"
  n=$(grep -n 'execve("[^"]*tsgolint' /work/tmp/ox7-$f.strace | head -1 | cut -d: -f1)
  sed -n "$((n-8)),$((n+1))p" /work/tmp/ox7-$f.strace | sed -E 's/\["[A-Z_]+=.*\]/[ENV...]/' | cut -c1-260
done
