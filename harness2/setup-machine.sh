#!/bin/bash
# setup-machine.sh ENV  -- set up an x86-64/aarch64 Ubuntu machine (Actions runner, codespace) for the round-2 sweep.
# Installs Node 20/22/24/26, Bun, corepack shims, PyYAML, Playwright system deps into $TOOLS, and
# (unless SKIP_BUILD=1) builds fspy-cli-{new2,new1,main} from voidzero-dev/vite-task into $EXP/bin.
# ONLY_BUILD=1 builds the binaries and skips the tools. NODE26_ONLY=1 installs only Node 26 (+ shims).
set -euo pipefail
ENVNAME=${1:-gha}
H=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
EXP=${EXP:-$(dirname "$H")}
TOOLS=${TOOLS:-$EXP/tools}
NEW2=03fbfbff01b0466cd7bffbfae65dc12c4fc78e9a
NEW1=e6699521c2086da746873920fa4ae76314a8cd18
MAIN=1e28c75721325705e335429105bed172d667b0cb
NODE26=v26.15.0
mkdir -p "$EXP"/{bin,results,logs,src} "$TOOLS"
case "$(uname -m)" in x86_64) NARCH=x64; BARCH=x64;; aarch64) NARCH=arm64; BARCH=aarch64;; esac

node_install() {  # node_install MAJOR VERSION
  local m=$1 v=$2
  if [ ! -x "$TOOLS/node-v$m/bin/node" ]; then
    local t; t=$(mktemp -d "$TOOLS/.node-dl.XXXXXX")
    curl -fsSL --retry 3 "https://nodejs.org/dist/$v/node-$v-linux-$NARCH.tar.xz" | tar -xJ -C "$t" --strip-components=1
    mv -T "$t" "$TOOLS/node-v$m"
  fi
  mkdir -p "$TOOLS/shims-v$m"
  # Node 25+ no longer ships corepack: its shims come from Node 24's corepack and run under node-v$m (first on PATH)
  local cp=$m; [ -x "$TOOLS/node-v$m/bin/corepack" ] || cp=24
  PATH="$TOOLS/node-v$cp/bin:$PATH" corepack enable --install-directory "$TOOLS/shims-v$m" pnpm yarn
}

if [ "${ONLY_BUILD:-0}" != 1 ]; then
  if [ "${NODE26_ONLY:-0}" != 1 ]; then
    for p in 20:v20.20.2 22:v22.24.0 24:v24.24.0; do node_install "${p%%:*}" "${p#*:}"; done
  fi
  node_install 26 $NODE26
fi
if [ "${ONLY_BUILD:-0}" != 1 ] && [ "${NODE26_ONLY:-0}" != 1 ]; then
  cd "$TOOLS"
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
    sudo env PATH="$TOOLS/node-v24/bin:$PATH" npm_config_cache=/tmp/npmc DEBIAN_FRONTEND=noninteractive \
      npx -y playwright@latest install-deps > "$EXP/logs/pw-deps.log" 2>&1 || echo "playwright install-deps failed (see logs/pw-deps.log)"
  fi
fi
if [ "${SKIP_BUILD:-0}" != 1 ]; then
  command -v rustup >/dev/null || { curl -fsSL https://sh.rustup.rs | sh -s -- -y --profile minimal --default-toolchain none; }
  export PATH="$HOME/.cargo/bin:$PATH"
  for pair in new2:$NEW2 new1:$NEW1 main:$MAIN; do
    n=${pair%%:*}; sha=${pair#*:}
    [ -x "$EXP/bin/fspy-cli-$n" ] && continue
    if [ ! -d "$EXP/src/$n/.git" ]; then
      git init -q "$EXP/src/$n"
      git -C "$EXP/src/$n" fetch -q --depth 1 https://github.com/voidzero-dev/vite-task.git "$sha"
      git -C "$EXP/src/$n" checkout -q FETCH_HEAD
    fi
    (
      cd "$EXP/src/$n"
      test "$(git rev-parse HEAD)" = "$sha"
      rustup show active-toolchain > /dev/null 2>&1 || rustup toolchain install   # reads rust-toolchain.toml
      rustup target add "$(uname -m)-unknown-linux-musl"
      CARGO_TARGET_DIR="$EXP/target-$n" cargo build --release -p fspy --example cli
    )
    cp "$EXP/target-$n/release/examples/cli" "$EXP/bin/fspy-cli-$n"
    echo "$n $sha $(uname -m) $(sha256sum "$EXP/bin/fspy-cli-$n" | cut -c1-16)" >> "$EXP/bin/BUILDS.txt"
  done
fi
echo "setup-machine done ($ENVNAME)"
