#!/bin/bash
# a4-jest-setup.sh DIR NEXT_VERSION PLUGIN_SPEC JEST_SPEC: Jest workerThreads + next/jest + SWC wasm plugin
set -e
. "$(dirname "$0")/common.sh"
D=$1; NV=$2; PS=$3; JS=$4
mkdir -p $D/pages; cd $D
if [ ! -d node_modules/next ]; then
  echo "{ \"name\": \"$(basename $D)\", \"private\": true }" > package.json
  npm install -q --no-audit --no-fund next@$NV react@19 react-dom@19 $PS $JS 2>&1 | tail -1
fi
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
cat > pages/index.js <<'J'
export default function Home() { return <p>hello</p>; }
J
echo "versions: next=$(node -p 'require("next/package.json").version') plugin=$(node -p 'require("@swc/plugin-remove-console/package.json").version') jest=$(node -p 'require("jest/package.json").version') swc-binary=$(ls node_modules/@next | grep swc | oneline)"
