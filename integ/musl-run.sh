#!/bin/sh
# Runs inside a node:24-alpine container. Scripts mounted at /integ (read-only), results at /out.
# Expects a noexec tmpfs at /tmp/nx (docker/nerdctl --tmpfs /tmp/nx:noexec).
# usage: musl-run.sh NAME CHECK...
set -eu
name=$1; shift
apk add --no-cache bash coreutils gcc musl-dev linux-headers util-linux > /dev/null
npm install -g pnpm@12 > /dev/null 2>&1 || npm install -g pnpm > /dev/null
PREV=${PREV:-0.0.0-commit.30d9196d72264e125a9e0c0f9ae45c9e80fc9f09}; BRIDGE=${BRIDGE:-https://registry-bridge.viteplus.dev}
MAINVP=${MAINVP:-1.10.0}
I=/work; mkdir -p "$I" "/out/$name"
{ sh /integ/install.sh "$I/vp-new2" "$PREV" "$BRIDGE"; sh /integ/install.sh "$I/vp-main" "$MAINVP"; } > "/out/$name/install.log" 2>&1 \
  || { tail -30 "/out/$name/install.log"; exit 1; }
export VPN=$I/vp-new2/node_modules/.bin/vp VPM=$I/vp-main/node_modules/.bin/vp W=$I/w T=$I/tmp OUT=/out/$name NX=/tmp/nx
{ uname -a; cat /etc/alpine-release; ldd --version 2>&1 | head -1; node --version; pnpm --version; "$VPN" --version | head -1; "$VPM" --version | head -1
  ls "$I/vp-new2/node_modules/.pnpm" | grep vite-plus-linux; grep -E '^(Seccomp|NoNewPrivs)' /proc/self/status; awk '$2=="/tmp/nx"' /proc/mounts; } > "$OUT/env.txt" 2>&1
cat "$OUT/env.txt"
bash /integ/checks.sh "$@"
