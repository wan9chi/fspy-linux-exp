#!/bin/bash
# setup-machine.sh ENV  -- set up an x86-64/aarch64 Ubuntu machine (codespace or Actions runner)
# Installs Node 20/22/24, Bun, corepack shims, PyYAML, Playwright system deps into $EXP/tools,
# and (unless SKIP_BUILD=1) builds fspy-cli-{new,main} from voidzero-dev/vite-task.
set -euo pipefail
ENVNAME=${1:-cs}
EXP=${EXP:-$HOME/exp}
NEW=e6699521c2086da746873920fa4ae76314a8cd18
MAIN=1e28c75721325705e335429105bed172d667b0cb
mkdir -p "$EXP"/{tools,bin,results,logs,src,overrides}
cd "$EXP/tools"
case "$(uname -m)" in x86_64) NARCH=x64; BARCH=x64;; aarch64) NARCH=arm64; BARCH=aarch64;; esac
for p in 20:v20.20.2 22:v22.24.0 24:v24.24.0; do
  m=${p%%:*}; v=${p#*:}
  if [ ! -x node-v$m/bin/node ]; then
    mkdir -p node-v$m
    curl -fsSL https://nodejs.org/dist/$v/node-$v-linux-$NARCH.tar.xz | tar -xJ -C node-v$m --strip-components=1
  fi
  mkdir -p shims-v$m
  PATH=$PWD/node-v$m/bin:$PATH corepack enable --install-directory "$PWD/shims-v$m" pnpm yarn
done
if [ ! -x bun/bin/bun ]; then
  mkdir -p bun/bin /tmp/bunx
  curl -fsSL https://github.com/oven-sh/bun/releases/latest/download/bun-linux-$BARCH.zip -o /tmp/bun.zip
  python3 -c "import zipfile; zipfile.ZipFile('/tmp/bun.zip').extractall('/tmp/bunx')"
  cp /tmp/bunx/bun-linux-$BARCH/bun bun/bin/bun && chmod +x bun/bin/bun && ln -sf bun bun/bin/bunx
fi
mkdir -p npm-cache corepack bun-cache
sudo DEBIAN_FRONTEND=noninteractive apt-get update -qq >/dev/null || true
python3 -c "import yaml" 2>/dev/null || sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq python3-yaml >/dev/null
command -v taskset >/dev/null || sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq util-linux >/dev/null
[ -x /usr/bin/time ] || sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq time >/dev/null
command -v strace >/dev/null || sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq strace >/dev/null || true
if [ "${SKIP_PW_DEPS:-0}" != 1 ]; then
  sudo env PATH="$PWD/node-v24/bin:$PATH" npm_config_cache=/tmp/npmc DEBIAN_FRONTEND=noninteractive \
    npx -y playwright@latest install-deps > "$EXP/logs/pw-deps.log" 2>&1 || echo "playwright install-deps failed (see logs/pw-deps.log)"
fi
if [ "${SKIP_BUILD:-0}" != 1 ]; then
  rustup toolchain install nightly-2026-08-02 --profile minimal >/dev/null 2>&1 || true
  rustup target add --toolchain nightly-2026-08-02 "$(uname -m)-unknown-linux-musl" "$(uname -m)-unknown-none" >/dev/null 2>&1 || \
    rustup target add --toolchain nightly-2026-08-02 "$(uname -m)-unknown-linux-musl"
  for pair in new:$NEW main:$MAIN; do
    n=${pair%%:*}; sha=${pair#*:}
    if [ ! -x "$EXP/bin/fspy-cli-$n" ]; then
      if [ ! -d "$EXP/src/$n/.git" ]; then
        git init -q "$EXP/src/$n"
        git -C "$EXP/src/$n" fetch -q --depth 1 https://github.com/voidzero-dev/vite-task.git $sha
        git -C "$EXP/src/$n" checkout -q FETCH_HEAD
      fi
      (cd "$EXP/src/$n" && CARGO_TARGET_DIR="$EXP/target-$n" cargo build --release -p fspy --example cli)
      cp "$EXP/target-$n/release/examples/cli" "$EXP/bin/fspy-cli-$n"
    fi
  done
fi
echo "setup-machine done"
