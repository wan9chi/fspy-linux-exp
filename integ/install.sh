#!/bin/sh
# Install a vite-plus build into its own fresh pnpm project.
# usage: install.sh DIR VERSION [REGISTRY]
set -eu
dir=$1; ver=$2; reg=${3:-}
mkdir -p "$dir"; cd "$dir"
printf '{"name":"vp-tool","private":true,"version":"0.0.0"}\n' > package.json
printf 'packages:\n  - "."\n' > pnpm-workspace.yaml
if [ -n "$reg" ]; then
  export npm_config_registry="$reg" pnpm_config_registry="$reg"
  printf 'trustPolicyExclude:\n  - vite-plus\n  - "@voidzero-dev/*"\n' >> pnpm-workspace.yaml
fi
pnpm add "vite-plus@$ver"
ls node_modules/@voidzero-dev/ || true
./node_modules/.bin/vp --version
