#!/bin/sh
# INSIDE node:24-alpine: does oxlint --type-aware find tsgolint/node untracked? (oxlint_type_aware attribution)
apk add --no-cache strace >/dev/null 2>&1
d=/work/tmp/oxchk; rm -rf $d; mkdir -p $d; cd $d
printf "\nimport type { Foo } from './types';\ndeclare const _foo: Foo;\n" > index.ts
export PATH=/src/packages/tools/node_modules/.bin:$PATH
echo "PATH=$PATH"
echo "--- untracked"
oxlint --type-aware 2>&1 | tail -5
echo "--- untracked strace execve of tsgolint (env PATH shown)"
strace -f -qq -v -s 300 -e trace=execve -e signal=none oxlint --type-aware 2>&1 | grep -E 'tsgolint|node"' | grep -o 'execve("[^"]*"\|"PATH=[^"]*"' | head -12
echo "--- untracked: who reads types.ts"
strace -f -qq -e trace=%file -e signal=none oxlint --type-aware 2>&1 | grep -c types.ts
