#!/bin/bash
# Same Jest repro with Next 15.5.29 (Wasmer plugin runner) and plugin versions that might match its SWC.
export PATH=$HOME/node-v24.21.0-linux-arm64/bin:$PATH NODE_EXTRA_CA_CERTS=/etc/ssl/certs/ca-certificates.crt TMPDIR=/var/tmp/x
D=/var/tmp/x/b6jest15
rm -rf $D; mkdir -p $D/pages; cd $D
echo '{ "name": "b6jest15", "private": true }' > package.json
cp /var/tmp/x/b6jest/{next.config.mjs,jest.config.js,sum.test.js} .; cp /var/tmp/x/b6jest/pages/index.js pages/
npm install -q --no-audit --no-fund next@15.5.29 react@19 react-dom@19 jest@30.5.2 2>&1 | tail -1
for pv in 10.0.0 11.0.0 12.0.0 9.0.0; do
  npm install -q --no-audit --no-fund @swc/plugin-remove-console@$pv >/dev/null 2>&1 || { echo "$pv: install failed"; continue; }
  out=$(node_modules/.bin/jest --no-cache 2>&1)
  if echo "$out" | grep -q "Tests:.*passed"; then echo "$pv: untracked passes"; else echo "$pv: untracked fails: $(echo "$out" | grep -m1 -i -E "error|failed" | cut -c1-150)"; continue; fi
  for v in new 13-virtual-altstack; do echo "  $v: $(~/exp/bin/fspy-cli-$v -o /dev/null node_modules/.bin/jest --no-cache 2>&1 | grep -o 'status: .*')"; done
  break
done
