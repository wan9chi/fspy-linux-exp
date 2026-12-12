#!/bin/sh
# Tiny repo with one cached task: `node build.mjs` reads src/input.txt and writes dist/out.txt.
# usage: mkrepo.sh DIR [COMMAND]   (COMMAND replaces the build task's command)
set -eu
dir=$1; cmd=${2:-node build.mjs}
mkdir -p "$dir/src"; cd "$dir"
printf '{"name":"tiny","private":true,"version":"0.0.0","type":"module"}\n' > package.json
printf 'packages:\n  - "."\n' > pnpm-workspace.yaml
cat > vite.config.ts <<EOT
export default {
  run: {
    cache: true,
    tasks: {
      build: { command: $(node -e 'process.stdout.write(JSON.stringify(process.argv[1]))' "$cmd") },
    },
  },
};
EOT
cat > build.mjs <<'EOT'
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
const src = readFileSync('src/input.txt', 'utf8');
mkdirSync('dist', { recursive: true });
writeFileSync('dist/out.txt', src.toUpperCase());
console.log('built', src.length, 'bytes');
EOT
echo 'hello from the tiny repo' > src/input.txt
