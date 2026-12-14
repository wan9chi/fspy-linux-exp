#!/bin/sh
# INSIDE node:24-alpine: oxlint --type-aware under fspy-cli-new2 (musl) with the test's env vs the container env
apk add --no-cache strace >/dev/null 2>&1
d=/work/tmp/oxchk5; rm -rf $d; mkdir -p $d; cd $d
printf "\nimport type { Foo } from './types';\ndeclare const _foo: Foo;\n" > index.ts
E="CARGO_TARGET_DIR=/src/target NODE_VERSION=24.24.0 HOSTNAME=x YARN_VERSION=1.22.22 SHLVL=3 HOME=/root OLDPWD=/src TMPDIR=/work/tmp PATH=/src/packages/tools/node_modules/.bin:/root/.cargo/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin RUST_TEST_THREADS=1 CARGO_MANIFEST_DIR=/src/crates/fspy PWD=$d"
O=/src/packages/tools/node_modules/.bin/oxlint
for m in new2-ctrdbg new2-ctrrel; do
for args in "--type-aware" "X--type-aware"; do
  a=${args#X}
  if [ "$args" = "X--type-aware" ]; then
    # like the test: first a run with "" then --type-aware (separate processes)
    env -i $E /out/fspy-cli-$m -o /work/tmp/ox5a.csv $O "" >/dev/null 2>&1
  fi
  env -i $E /out/fspy-cli-$m -o /work/tmp/ox5.csv $O $a 2>&1 | tail -1
  echo "[$m $args] types.ts rows: $(grep -c types.ts /work/tmp/ox5.csv)"
done
echo "[$m] strace of tsgolint exec envp:"
env -i $E strace -f -qq -v -s 100 -e trace=execve -e signal=none -o /work/tmp/ox5.strace /out/fspy-cli-$m -o /dev/null $O --type-aware >/dev/null 2>&1
grep 'execve(".*tsgolint", \[' /work/tmp/ox5.strace | head -1 | cut -c1-200
done
echo "--- container env, ctrdbg"
/out/fspy-cli-new2-ctrdbg -o /work/tmp/ox5.csv $O --type-aware 2>&1 | tail -1; echo "types.ts rows: $(grep -c types.ts /work/tmp/ox5.csv)"
env | sort | cut -c1-80
