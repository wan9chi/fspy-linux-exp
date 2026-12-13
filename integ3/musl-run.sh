#!/bin/sh
# Runs inside a node:24-alpine container. Repo mounted at /repo (read-only), results at /out.
# Expects a noexec tmpfs at /tmp/nx. usage: musl-run.sh NAME "CHECKS" "EXTRA"
# env: PREV (preview under test, slot new2), PREVREF (reference preview, slot main), BRIDGE, RACEN, B7N
set -eu
name=$1; checks=$2; extra=$3
apk add --no-cache bash coreutils gcc musl-dev linux-headers util-linux > /dev/null
npm install -g pnpm@12 > /dev/null 2>&1 || npm install -g pnpm > /dev/null
I=/work; mkdir -p "$I" "/out/$name"
{ sh /repo/integ/install.sh "$I/vp-new2" "$PREV" "$BRIDGE"; sh /repo/integ/install.sh "$I/vp-main" "$PREVREF" "$BRIDGE"; } > "/out/$name/install.log" 2>&1 \
  || { tail -30 "/out/$name/install.log"; exit 1; }
export VPN=$I/vp-new2/node_modules/.bin/vp VPM=$I/vp-main/node_modules/.bin/vp W=$I/w T=$I/tmp OUT=/out/$name NX=/tmp/nx
{ uname -a; cat /etc/alpine-release; ldd --version 2>&1 | head -1; node --version; pnpm --version; "$VPN" --version | head -1; "$VPM" --version | head -1
  ls "$I/vp-new2/node_modules/.pnpm" | grep vite-plus-linux; ls "$I/vp-main/node_modules/.pnpm" | grep vite-plus-linux
  grep -E '^(Seccomp|NoNewPrivs)' /proc/self/status; awk '$2=="/tmp/nx"' /proc/mounts; } > "$OUT/env.txt" 2>&1
cat "$OUT/env.txt"
[ -z "$checks" ] || bash /repo/integ/checks.sh $checks
[ -z "$extra" ] || bash /repo/integ3/extra.sh $extra
