#!/bin/bash
# INSIDE a container: A4 B6 with real tools: Jest workerThreads + next/jest + SWC wasm plugin (Next 16.4.6).
# env: B (bin dir), MODES_RUNS (e.g. "untracked:2 new1:2 new2:5"), D (project dir)
set -u
B=${B:-/eb}; D=${D:-/w/a4/jest16}; MODES_RUNS=${MODES_RUNS:-untracked:2 new1:2 new2:5}
export TMPDIR=/w/a4/tmp; mkdir -p $TMPDIR $D; cd $D
if [ ! -d node_modules/next ]; then
  echo '{ "name": "b6jest", "private": true }' > package.json
  npm install -q --no-audit --no-fund next@16.4.6 react@19 react-dom@19 @swc/plugin-remove-console@18.0.4 jest@30 2>&1 | tail -2
fi
mkdir -p pages; echo 'export default function Home() { return null; }' > pages/index.js
cat > next.config.mjs <<'J'
export default { experimental: { swcPlugins: [["@swc/plugin-remove-console", {}]] } };
J
cat > jest.config.js <<'J'
const nextJest = require("next/jest");
module.exports = nextJest({ dir: __dirname })({ workerThreads: true, workerIdleMemoryLimit: "1GB", cacheDirectory: "<rootDir>/.jest-cache" });
J
cat > sum.test.js <<'J'
test("adds", () => { console.log("removed by the plugin"); expect(1 + 2).toBe(3); });
J
echo "next $(node -p 'require("next/package.json").version'), swc pkgs: $(ls node_modules/@next | grep swc | tr '\n' ' ')"
for mr in $MODES_RUNS; do
  m=${mr%%:*}; n=${mr#*:}
  for i in $(seq 1 $n); do
    rm -rf .jest-cache
    if [ $m = untracked ]; then w=(); else w=($B/fspy-cli-$m -o /dev/null); fi
    timeout -k 5 300 "${w[@]}" $D/node_modules/.bin/jest > $TMPDIR/jest-$m-$i.log 2>&1; rc=$?
    echo "[jest16][$m][$i] rc=$rc | $(grep -E '^Tests:' $TMPDIR/jest-$m-$i.log | tr -s ' ') | $(grep -E 'status:|Segmentation|removed by' $TMPDIR/jest-$m-$i.log | head -2 | tr '\n' ' ')"
  done
done
echo A4-DONE
