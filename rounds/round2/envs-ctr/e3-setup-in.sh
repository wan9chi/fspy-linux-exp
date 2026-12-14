#!/bin/bash
# INSIDE the E3 container: CA, tools for steps 2-4.
update-ca-certificates >/dev/null 2>&1; echo "update-ca rc=$?"
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq > /w/apt.log 2>&1; echo "apt update rc=$?"
apt-get install -y -qq strace psmisc procps python3-yaml time gdb libgc-dev > /w/apt-install.log 2>&1; echo "apt install rc=$?"
T=/w/tools; mkdir -p $T
for m in 22 24; do ln -sfn /opt/node-v$m $T/node-v$m; mkdir -p $T/shims-v$m
  PATH=/opt/node-v24/bin:$PATH COREPACK_HOME=$T/corepack corepack enable --install-directory $T/shims-v$m pnpm yarn; done
ln -sfn /opt/bun $T/bun
cat /etc/debian_version; ldd --version | head -1; node -v; /opt/node-v22/bin/node -v; /opt/node-v24/bin/node -v; /opt/bun/bin/bun --version; /opt/go/bin/go version
grep -E 'Seccomp|NoNewPrivs' /proc/self/status
echo SETUP-DONE
