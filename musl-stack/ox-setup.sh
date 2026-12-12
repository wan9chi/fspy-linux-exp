#!/bin/sh
# Scratch oxlint project: index.ts imports a type from ./types.ts; a type-aware rule fires only if tsgolint runs.
# usage: ox-setup.sh DIR
set -eu
d=$1; mkdir -p "$d"; cd "$d"
printf '{"name":"ox","private":true,"version":"0.0.0"}\n' > package.json
npm install --no-audit --no-fund --loglevel=error oxlint@1.97.0 oxlint-tsgolint@7.0.2009 >/dev/null
mkdir -p src
printf "import type { Foo } from './types';\ndeclare const _foo: Foo;\n_foo;\n" > src/index.ts
printf "export type Foo = Promise<number>;\n" > src/types.ts
printf '{"rules":{"typescript/no-floating-promises":"warn"}}\n' > .oxlintrc.json
printf '{"compilerOptions":{"strict":true,"module":"esnext","moduleResolution":"bundler","target":"es2022"},"include":["src"]}\n' > tsconfig.json
./node_modules/.bin/oxlint --version
