#!/bin/bash
# Round 2 Gate A A1 (B6 C repro) and A4 (Jest + next/jest + SWC wasm plugin, Next 16.4.6) on the runner itself (E5).
# Env: F (dir with fspy-cli-new2, fspy-cli-new1), OUT, W (work dir), N2RUNS (NEW2 runs for A4, default 10).
set -u
: "${F:?}" "${OUT:?}" "${W:?}"
N2RUNS=${N2RUNS:-10}
mkdir -p "$OUT" "$W/tmp"
export TMPDIR=$W/tmp
here=$(cd "$(dirname "$0")" && pwd)
status() { sed -n 's/^.*fspy: [0-9]* accesses\. status: //p' "$1" | tail -1; }

echo "== A1 B6 C repro" | tee "$OUT/a1.txt"
gcc -O2 -pthread -o "$W/b6" "$here/b6-freed-altstack.c"
for m in untracked new1 new2; do
  for i in 1 2 3; do
    log=$OUT/a1-$m-$i.log
    if [ $m = untracked ]; then "$W/b6" > "$log" 2>&1; echo "rc=$?" >> "$log"
    else "$F/fspy-cli-$m" -o "$W/a1.csv" "$W/b6" > "$log" 2>&1; fi
    echo "A1 $m $i: out=$(grep -c '^ok$' "$log") $( [ $m = untracked ] && tail -1 "$log" || status "$log")" | tee -a "$OUT/a1.txt"
  done
done

echo "== A4 Jest, Next 16.4.6, @swc/plugin-remove-console 18.0.4, workerThreads" | tee "$OUT/a4.txt"
D=$W/b6jest
mkdir -p "$D/pages" && cd "$D"
echo '{ "name": "b6jest", "private": true }' > package.json
npm install -q --no-audit --no-fund next@16.4.6 react@19 react-dom@19 @swc/plugin-remove-console@18.0.4 jest@30 > "$OUT/a4-install.log" 2>&1 \
  || { echo "npm install failed"; tail -20 "$OUT/a4-install.log"; exit 0; }
cat > next.config.mjs <<'J'
export default { experimental: { swcPlugins: [["@swc/plugin-remove-console", {}]] } };
J
cat > jest.config.js <<'J'
const nextJest = require("next/jest");
module.exports = nextJest({ dir: __dirname })({ workerThreads: true, workerIdleMemoryLimit: "1GB", cacheDirectory: "<rootDir>/.jest-cache" });
J
echo 'export default function Home() { return null; }' > pages/index.js
cat > sum.test.js <<'J'
test("adds", () => { console.log("removed by the plugin"); expect(1 + 2).toBe(3); });
J
npm ls next jest @swc/plugin-remove-console 2>/dev/null | tee -a "$OUT/a4.txt"
for m in untracked new1 new2; do
  n=3; [ $m = new2 ] && n=$N2RUNS
  for i in $(seq 1 $n); do
    log=$OUT/a4-$m-$i.log
    rm -rf .jest-cache
    if [ $m = untracked ]; then node_modules/.bin/jest > "$log" 2>&1; echo "rc=$?" >> "$log"; st=$(tail -1 "$log")
    else "$F/fspy-cli-$m" -o "$W/a4.csv" "$PWD/node_modules/.bin/jest" > "$log" 2>&1; st=$(status "$log"); fi
    echo "A4 $m $i: $(grep -E '^Tests:' "$log" | tr -s ' ') | $st | segv=$(grep -c -i 'segmentation\|SIGSEGV' "$log") plugin_removed_log=$((1 - $(grep -c 'removed by the plugin' "$log")))" | tee -a "$OUT/a4.txt"
  done
done
exit 0
