#!/bin/bash
# Minimal Next 16 app with an SWC wasm plugin, in a fresh dir on the VM.
set -e
export PATH=$HOME/node-v24.21.0-linux-arm64/bin:$PATH NODE_EXTRA_CA_CERTS=/etc/ssl/certs/ca-certificates.crt
D=/var/tmp/x/b6next; rm -rf $D; mkdir -p $D/pages; cd $D
cat > package.json <<'J'
{ "name": "b6next", "private": true, "scripts": { "build": "next build" } }
J
cat > next.config.mjs <<'J'
export default { experimental: { swcPlugins: [["@swc/plugin-remove-console", {}]] } };
J
cat > pages/index.js <<'J'
export default function Home() { console.log("removed by the plugin"); return <p>hello</p>; }
J
npm install -q --no-audit --no-fund next@16.4.6 react@19 react-dom@19 @swc/plugin-remove-console 2>&1 | tail -2
ls node_modules/@next/
