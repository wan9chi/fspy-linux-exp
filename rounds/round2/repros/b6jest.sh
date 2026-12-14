#!/bin/bash
# Jest worker threads running next/jest's SWC transform with a wasm plugin; run untracked, under round 1's build and #1106.
set -e
export PATH=$HOME/node-v24.21.0-linux-arm64/bin:$PATH NODE_EXTRA_CA_CERTS=/etc/ssl/certs/ca-certificates.crt TMPDIR=/var/tmp/x
D=/var/tmp/x/b6jest
if [ ! -d $D/node_modules ]; then
  rm -rf $D; mkdir -p $D; cd $D
  echo '{ "name": "b6jest", "private": true }' > package.json
  npm install -q --no-audit --no-fund next@16.4.6 react@19 react-dom@19 @swc/plugin-remove-console jest@30 2>&1 | tail -1
fi
cd $D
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
set +e
run() { rm -rf .jest-cache; "$@" > /var/tmp/x/b6jest.log 2>&1; printf "  %s | %s\n" "$(grep -E "^Tests:" /var/tmp/x/b6jest.log | tr -s ' ')" "$(grep -E "status:|Segmentation|removed by" /var/tmp/x/b6jest.log | head -2 | tr '\n' ' ')"; }
for v in untracked new 13-virtual-altstack; do
  echo "$v:"
  for i in 1 2 3; do
    if [ $v = untracked ]; then run node_modules/.bin/jest; else run ~/exp/bin/fspy-cli-$v -o /dev/null node_modules/.bin/jest; fi
  done
done
