#!/bin/sh
# musl-run.sh UID -- ARGS...  Runs inside node:24-alpine as root (docker run from the host runner, default seccomp
# profile). Installs the build tools with apk, sets up $EXP/tools (Node 24 from the image, corepack shims, Bun musl),
# then runs `p4.py run ARGS...` as an unprivileged user with the host runner's uid. $EXP is the mounted work dir.
set -eu
HUID=$1; shift; [ "$1" = "--" ] && shift
EXP=${EXP:-/exp}
TOOLS=$EXP/tools
apk add --no-cache bash git python3 py3-yaml curl build-base linux-headers util-linux procps coreutils findutils \
  tar xz unzip >/dev/null
adduser -D -u "$HUID" -h /home/p4 -s /bin/bash p4 2>/dev/null || true
mkdir -p "$TOOLS/node-v24/bin" "$TOOLS/shims-v24" "$TOOLS/bun/bin" "$TOOLS/npm-cache" "$TOOLS/corepack" "$TOOLS/bun-cache"
# only node/npm/npx/corepack: the image's global yarn 1 must not shadow the corepack shims
for b in node npm npx corepack; do ln -sf "/usr/local/bin/$b" "$TOOLS/node-v24/bin/$b"; done
for m in 20 22 26; do ln -sfn node-v24 "$TOOLS/node-v$m"; ln -sfn shims-v24 "$TOOLS/shims-v$m"; done
COREPACK_HOME=$TOOLS/corepack corepack enable --install-directory "$TOOLS/shims-v24" pnpm yarn
case "$(uname -m)" in x86_64) BA=x64;; aarch64) BA=aarch64;; esac
if [ ! -x "$TOOLS/bun/bin/bun" ]; then
  curl -fsSL --retry 3 "https://github.com/oven-sh/bun/releases/latest/download/bun-linux-$BA-musl.zip" -o /tmp/bun.zip
  python3 -I -c "import zipfile,sys; zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])" /tmp/bun.zip /tmp/bunx
  cp /tmp/bunx/bun-linux-$BA-musl/bun "$TOOLS/bun/bin/bun"; chmod +x "$TOOLS/bun/bin/bun"; ln -sf bun "$TOOLS/bun/bin/bunx"
fi
{ cat /etc/alpine-release; uname -a; ldd --version 2>&1 | head -1; node --version; "$TOOLS/bun/bin/bun" --version
  grep -E '^(Seccomp|NoNewPrivs|CapEff)' /proc/self/status; } > "$EXP/logs/musl-env.txt" 2>&1 || true
echo '{"env": "gha-musl", "arch": "'"$(uname -m)"'"}' > "$EXP/machine.json"
chown -R "$HUID" "$EXP"
# P4_SHARDS="i,j" N: one lane per listed shard, run concurrently (lane m<i>, out $EXP/p4out/<target>-<i>).
# Lane names differ from the host's gnu lanes (p<i>): the host sees the container's processes under the same uid, and
# a lane reaps leftovers by its run tag after every vp run.
cat > /tmp/p4-run.sh <<EOS
cd "$EXP"
export EXP="$EXP" P4_FORCE_NODE=24 P4_PRUNE=1
if [ -n "${P4_SHARDS:-}" ]; then
  for s in \$(echo "${P4_SHARDS}" | tr , ' '); do
    python3 -I "$EXP/p4/p4.py" run --lane m\$s --shard \$s/${P4_NSHARDS} --out "$EXP/p4out/${P4_TARGET}-\$s" $* > "$EXP/logs/p4-m\$s.log" 2>&1 &
  done
  wait
else
  exec python3 -I "$EXP/p4/p4.py" run $*
fi
EOS
chmod 755 /tmp/p4-run.sh
exec su p4 -s /bin/bash -c /tmp/p4-run.sh
