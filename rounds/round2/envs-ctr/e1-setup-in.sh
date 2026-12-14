#!/bin/sh
# INSIDE the E1 container: tools for steps 2-4 (BusyBox stays the provider of ps/pgrep/pidof/killall/sleep).
set -u
N=$(node -p 'process.versions.node.split(".")[0]')
apk add --no-cache bash curl git musl-dev gcc g++ make python3 py3-yaml strace go gdb gc-dev linux-headers unzip > /w/apk-n$N.log 2>&1; echo "apk rc=$?"
T=/w/tools; mkdir -p $T
# harness TOOLS layout: node-v<major>/bin -> the image's node; corepack shims; bun (musl build)
for m in 20 22 24 26; do rm -f $T/node-v$m; done
ln -sfn /usr/local $T/node-v$N
mkdir -p $T/shims-v$N
COREPACK_HOME=/w/tools/corepack corepack enable --install-directory $T/shims-v$N pnpm yarn; echo "corepack rc=$?"
if [ ! -x $T/bun/bin/bun ]; then
  mkdir -p $T/bun/bin /w/dl/bun && cd /w/dl/bun && curl -fsSL -o bun.zip https://github.com/oven-sh/bun/releases/latest/download/bun-linux-aarch64-musl.zip && unzip -oq bun.zip && cp bun-linux-aarch64-musl/bun $T/bun/bin/bun && chmod +x $T/bun/bin/bun && ln -sf bun $T/bun/bin/bunx
fi
$T/bun/bin/bun --version
cat /etc/alpine-release; node -v; ls -la /usr/bin/time /usr/bin/timeout /usr/bin/taskset 2>&1 | sed 's/^/  /'
/usr/bin/time -o /tmp/t -f "%e %M" true && cat /tmp/t
grep Seccomp /proc/self/status
echo SETUP-DONE
