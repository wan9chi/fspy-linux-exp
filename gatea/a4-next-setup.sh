#!/bin/bash
# Minimal Next 16 app with an SWC wasm plugin and a page that takes ~12 s of static generation
set -e
. "$(dirname "$0")/common.sh"
D=$W/a4/b6next; mkdir -p $D/pages; cd $D
cat > package.json <<'J'
{ "name": "b6next", "private": true, "scripts": { "build": "next build" } }
J
cat > next.config.mjs <<'J'
export default { experimental: { swcPlugins: [["@swc/plugin-remove-console", {}]] } };
J
cat > pages/index.js <<'J'
export default function Home() { console.log("removed by the plugin"); return <p>hello</p>; }
J
cat > pages/slow.js <<'J'
export default function Slow() { console.log("removed by the plugin"); return <p>slow</p>; }
export async function getStaticProps() { await new Promise((r) => setTimeout(r, 12000)); return { props: {} }; }
J
[ -d node_modules/next ] || npm install -q --no-audit --no-fund next@16.4.6 react@19 react-dom@19 @swc/plugin-remove-console 2>&1 | tail -2
echo "versions: next=$(node -p 'require("next/package.json").version') plugin=$(node -p 'require("@swc/plugin-remove-console/package.json").version') swc=$(ls node_modules/@next | grep swc | oneline)"
