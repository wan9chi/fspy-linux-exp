#!/bin/sh
# INSIDE node:24-alpine on a GitHub runner. Scripts at /ms and /integ (read-only), results at /out.
# Installs the preview vite-plus (vite-task NEW2) and runs a cached `oxlint --type-aware` task with `vp run`,
# plus the spawnstk repro as `vp run` tasks (shipped fspy launcher).
# usage: vp-in.sh NAME [N]
set -u
name=$1; N=${2:-20}
O=/out/$name; mkdir -p "$O" /work/tmp; export TMPDIR=/work/tmp
apk add --no-cache bash gcc musl-dev strace file > "$O/apk.log" 2>&1
npm install -g pnpm@12 > /dev/null 2>&1 || npm install -g pnpm > /dev/null 2>&1
PREV=${PREV:-0.0.0-commit.30d9196d72264e125a9e0c0f9ae45c9e80fc9f09}; BRIDGE=${BRIDGE:-https://registry-bridge.viteplus.dev}
sh /integ/install.sh /work/vp "$PREV" "$BRIDGE" > "$O/install.log" 2>&1 || { echo INSTALL-FAILED; tail -30 "$O/install.log"; exit 1; }
VP=/work/vp/node_modules/.bin/vp
{ uname -a; "$VP" --version | head -3; ls /work/vp/node_modules/.pnpm | grep vite-plus-linux; } | tee "$O/env.txt"
gcc -O2 -o /work/spawnstk /ms/spawnstk.c -lpthread || exit 1

R=/work/proj; mkdir -p $R/src; cd $R
printf '{"name":"proj","private":true,"version":"0.0.0","type":"module"}\n' > package.json
printf 'packages:\n  - "."\n' > pnpm-workspace.yaml
printf "import type { Foo } from './types';\ndeclare const _foo: Foo;\n_foo;\n" > src/index.ts
printf "export type Foo = Promise<number>;\n" > src/types.ts
printf '{"rules":{"typescript/no-floating-promises":"warn"}}\n' > .oxlintrc.json
printf '{"compilerOptions":{"strict":true,"module":"esnext","moduleResolution":"bundler","target":"es2022"},"include":["src"]}\n' > tsconfig.json
cat > vite.config.ts <<'EOT'
export default {
  run: {
    cache: true,
    tasks: {
      lint: { command: 'oxlint --type-aware src' },
      copy: { command: '/work/spawnstk copy thread 16384' },
      real: { command: '/work/spawnstk real thread 20' },
      realfa: { command: '/work/spawnstk realfa thread 20' },
      popen: { command: '/work/spawnstk popen thread 20' },
    },
  },
};
EOT
pnpm add -D oxlint@1.97.0 oxlint-tsgolint@7.0.2009 > "$O/ox-install.log" 2>&1 || { echo OX-INSTALL-FAILED; tail -20 "$O/ox-install.log"; exit 1; }
ls -la node_modules/.bin/ | grep -E 'oxlint|tsgolint' > "$O/bin-layout.txt"

echo "== vp run lint, cache cleared each time (N=$N)"
nul=0; wrong=0; i=0
while [ $i -lt $N ]; do i=$((i+1))
  rm -rf node_modules/.vite
  strace -f -qq -s 40 -e trace=execve -e signal=none -o /work/tmp/vp.strace "$VP" run lint > /work/tmp/vp.out 2>&1
  grep -q 'execve("[^"]*tsgolint[^"]*", \[.*\], NULL' /work/tmp/vp.strace && nul=$((nul+1))
  grep -q 'no-floating-promises' /work/tmp/vp.out || { wrong=$((wrong+1)); cp /work/tmp/vp.out "$O/lint-wrong-last.txt"; }
done
echo "vp-lint: tsgolint_envp_NULL=$nul/$N wrong_result=$wrong/$N" | tee "$O/vp-lint.txt"
rm -rf node_modules/.vite
"$VP" run lint > "$O/lint-miss.txt" 2>&1; echo "miss rc=$?"
"$VP" run -vv lint > "$O/lint-hit.txt" 2>&1; echo "hit rc=$?"
node /integ/util.mjs inputs "$O/lint-hit.txt" > "$O/lint.inputs"
echo "vp-lint-cache: miss_has_diagnostic=$(grep -c no-floating-promises "$O/lint-miss.txt") hit_status=$(node /integ/util.mjs status .) inputs_has_types_ts=$(grep -c 'src/types.ts' "$O/lint.inputs") inputs=$(tr '\n' ',' < "$O/lint.inputs")" | tee -a "$O/vp-lint.txt"

echo "== spawnstk as vp tasks"
for t in copy real realfa popen; do
  rm -rf node_modules/.vite
  "$VP" run $t > "$O/task-$t.txt" 2>&1
  echo "vp-task $t: $(grep -E '^(copy|real|realfa|popen) ' "$O/task-$t.txt" | head -1)"
done | tee "$O/vp-tasks.txt"
echo "DONE $name"
