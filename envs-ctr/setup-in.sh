#!/bin/sh
# INSIDE the container (as root): tools for builds, tests, step 2, probes and real cases.
# Alpine (E1): apk; BusyBox stays the provider of ps/pgrep/pidof/killall/sleep. Debian (E3): apt + official Node/Go/Bun.
set -u
T=/w/tools; mkdir -p $T /w/dl
A=$(uname -m)
if [ -f /etc/alpine-release ]; then
  apk add --no-cache bash curl git musl-dev gcc g++ make python3 py3-yaml strace go gdb gc-dev linux-headers unzip file > /w/setup-apk.log 2>&1; echo "apk rc=$?"
  N=$(node -p 'process.versions.node.split(".")[0]')
  ln -sfn /usr/local $T/node-v$N
  BUNZIP=bun-linux-x64-musl; [ $A = aarch64 ] && BUNZIP=bun-linux-aarch64-musl
  NODES=$N
else
  export DEBIAN_FRONTEND=noninteractive
  apt-get update -qq > /w/setup-apt.log 2>&1
  apt-get install -y -qq strace psmisc procps python3-yaml time gdb libgc-dev unzip file >> /w/setup-apt.log 2>&1; echo "apt rc=$?"
  NA=x64; GA=amd64; BUNZIP=bun-linux-x64; [ $A = aarch64 ] && { NA=arm64; GA=arm64; BUNZIP=bun-linux-aarch64; }
  # official Node tarballs (sha256 from the release's SHASUMS256.txt), one per major
  for m in 22 24; do
    d=/w/dl/node-$m; mkdir -p $d
    v=$(curl -fsSL https://nodejs.org/dist/index.json | python3 -I -c 'import json,sys; print(next(r["version"] for r in json.load(sys.stdin) if r["version"].startswith("v"+sys.argv[1]+".")))' $m)
    f=node-$v-linux-$NA.tar.xz
    curl -fsSL -o $d/$f https://nodejs.org/dist/$v/$f && curl -fsSL -o $d/SHASUMS256.txt https://nodejs.org/dist/$v/SHASUMS256.txt
    (cd $d && grep " $f\$" SHASUMS256.txt | sha256sum -c - >/dev/null) || { echo "node $m checksum FAILED"; exit 1; }
    mkdir -p $T/node-v$m && tar -C $T/node-v$m --strip-components 1 -xJf $d/$f
    echo "node v$m: $($T/node-v$m/bin/node -v)"
  done
  # Go: official tarball, sha256 from go.dev's JSON
  curl -fsSL 'https://go.dev/dl/?mode=json' -o /w/dl/go.json
  set -- $(python3 -I -c 'import json,sys; r=[f for f in json.load(open(sys.argv[1]))[0]["files"] if f["os"]=="linux" and f["arch"]==sys.argv[2] and f["kind"]=="archive"][0]; print(r["filename"], r["sha256"])' /w/dl/go.json $GA)
  curl -fsSL -o /w/dl/go.tgz https://go.dev/dl/$1 && echo "$2  /w/dl/go.tgz" | sha256sum -c - >/dev/null && tar -C $T -xzf /w/dl/go.tgz
  ln -sf $T/go/bin/go /usr/local/bin/go
  NODES="22 24"
fi
for m in $NODES; do
  mkdir -p $T/shims-v$m
  PATH=$T/node-v$m/bin:$PATH COREPACK_HOME=$T/corepack corepack enable --install-directory $T/shims-v$m pnpm yarn; echo "corepack v$m rc=$?"
done
if [ ! -x $T/bun/bin/bun ]; then
  mkdir -p $T/bun/bin /w/dl/bun && cd /w/dl/bun && curl -fsSL -o bun.zip https://github.com/oven-sh/bun/releases/latest/download/$BUNZIP.zip \
    && unzip -oq bun.zip && cp $BUNZIP/bun $T/bun/bin/bun && chmod +x $T/bun/bin/bun && ln -sf bun $T/bun/bin/bunx
fi
echo "bun $($T/bun/bin/bun --version)"; go version
cat /etc/os-release | grep PRETTY; node -v; (ldd --version 2>&1 || true) | head -2
grep -E 'Seccomp|NoNewPrivs|CapEff' /proc/self/status
echo SETUP-DONE
