#!/bin/sh
# INSIDE node:24-alpine: oxlint --type-aware untracked with exactly the test's environment (from ox3.strace line 25, FSPY* dropped)
apk add --no-cache strace >/dev/null 2>&1
d=/work/tmp/oxchk4; rm -rf $d; mkdir -p $d; cd $d
printf "\nimport type { Foo } from './types';\ndeclare const _foo: Foo;\n" > index.ts
E="CARGO_TARGET_DIR=/src/target NODE_VERSION=24.24.0 HOSTNAME=x YARN_VERSION=1.22.22 SHLVL=3 HOME=/root OLDPWD=/src TMPDIR=/work/tmp PATH=/src/packages/tools/node_modules/.bin:/root/.cargo/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin RUST_TEST_THREADS=1 CARGO_MANIFEST_DIR=/src/crates/fspy PWD=$d"
for extra in "" "FSPY=1" "TERM=xterm" ; do
  echo "=== untracked, test env + [$extra]"
  env -i $E $extra strace -f -qq -v -s 300 -e trace=execve -e signal=none -o /work/tmp/ox4.strace /bin/sh /src/packages/tools/node_modules/.bin/oxlint --type-aware 2>&1 | tail -2
  grep 'tsgolint", \["' /work/tmp/ox4.strace | head -1 | sed -E 's/"PATH=[^"]*"/"PATH=..."/' | cut -c1-300
  echo "types.ts reads: $(env -i $E $extra strace -f -qq -e trace=%file -e signal=none /bin/sh /src/packages/tools/node_modules/.bin/oxlint --type-aware 2>&1 | grep -c types.ts)"
done
