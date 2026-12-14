#!/bin/sh
# INSIDE node:24-alpine: rerun the two NEW2 failures at NEW1 (e6699521) for attribution.
set -u
L=/logs; exec > $L/new1-driver.log 2>&1
echo "start $(date -u +%FT%TZ)"
apk add --no-cache bash curl git musl-dev gcc g++ python3 > /dev/null 2>&1; echo "apk rc=$?"
export PATH=/root/.cargo/bin:$PATH RUSTFLAGS="-D warnings -C target-feature=-crt-static" RUST_TEST_THREADS=1
export CARGO_TARGET_DIR=/src1/target TMPDIR=/work/tmp COREPACK_ENABLE_DOWNLOAD_PROMPT=0 COREPACK_HOME=/root/corepack
cd /src1
cargo test -p fspy_elf_loader_tests --test exec_elf -j 2 > $L/new1-elf.log 2>&1; echo "new1 exec_elf rc=$?"
corepack enable pnpm >/dev/null 2>&1
pnpm install --frozen-lockfile --ignore-scripts > $L/new1-pnpm.log 2>&1; echo "pnpm rc=$?"
cargo test -p fspy --test oxlint -j 2 -- --ignored > $L/new1-oxlint.log 2>&1; echo "new1 oxlint rc=$?"
# untracked reference: oxlint --type-aware on a fixture like the test's, without fspy
cd /src/packages/tools
d=$(mktemp -d); printf 'export type T = { a: number };\n' > $d/types.ts; printf 'import type { T } from "./types";\nconst x: T = { a: 1 };\nvoid x;\nPromise.resolve(1);\n' > $d/index.ts
echo '{"compilerOptions":{"strict":true}}' > $d/tsconfig.json
echo "--- untracked oxlint --type-aware (PATH=$PATH)"
( cd $d && /src/packages/tools/node_modules/.bin/oxlint --type-aware 2>&1 | tail -15 ); echo "rc=$?"
ls -la /src/packages/tools/node_modules/.bin/tsgolint; head -20 /src/packages/tools/node_modules/.bin/tsgolint
echo "end $(date -u +%FT%TZ)"; echo NEW1-DONE
