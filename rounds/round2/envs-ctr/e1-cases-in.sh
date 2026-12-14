#!/bin/sh
# INSIDE the E1 container: prepare EXP and run the real cases for this container's Node major.
N=$(node -p 'process.versions.node.split(".")[0]')
export EXP=${EXP:-/w/exp} HOME=/root
mkdir -p $EXP/bin
cp /eb/fspy-cli-new1 /eb/fspy-cli-new2 /eb/BUILDS.txt $EXP/bin/
# TOOLS: node-v$N/bin exposes only node/npm/npx/corepack (like the official tarball; the image's yarn 1.x stays off PATH order)
T=/w/tools; rm -rf $T/node-v$N; mkdir -p $T/node-v$N/bin
for b in node npm npx corepack; do ln -sf /usr/local/bin/$b $T/node-v$N/bin/$b; done
mkdir -p $T/shims-v$N; COREPACK_HOME=$T/corepack corepack enable --install-directory $T/shims-v$N pnpm yarn
echo '{"env": "e1-alpine-n'$N'", "arch": "aarch64", "extra_ca": "/etc/ssl/certs/ca-certificates.crt", "tools": "/w/tools", "min_free_gb": 8, "prune_below_gb": 9}' > $EXP/machine.json
STRACE_REPOS=${STRACE_REPOS:-} python3 -I /scripts/cases.py ${PLAN:-/scripts/cases-plan.json} /h/harness/queues/vm.jsonl --modes untracked,new1,new2 --node $N ${ONLY:+--only $ONLY} --lane c$N
