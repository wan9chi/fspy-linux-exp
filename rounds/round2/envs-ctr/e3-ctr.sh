#!/bin/bash
# VM: start the long-lived E3 container (node:24-bookworm, stock default seccomp, not privileged), then set it up.
set -e
W=~/exp/r2/envs-ctr; NAME=envs-ctr-e3
mkdir -p $W/e3/w $W/e3/home
nerdctl run -d --name $NAME --cpus 2 --cpuset-cpus 4-7 --memory ${MEM:-5g} --shm-size=256m \
  --tmpfs /noexec:rw,noexec,nosuid,nodev,size=64m \
  -v $W/e3/home:/root -v $W/e3/w:/w -v $W/e3/bin:/eb:ro -v $W/scripts:/scripts:ro -v $W/probes:/probes \
  -v $HOME/exp/r2/harness:/h/harness:ro \
  -v $HOME/exp/tools/node-v22:/opt/node-v22:ro -v $HOME/exp/tools/node-v24:/opt/node-v24:ro \
  -v $HOME/exp/tools/bun:/opt/bun:ro -v $HOME/exp/tools/go:/opt/go:ro \
  -v $HOME/.rustup/toolchains/nightly-2026-08-02-aarch64-unknown-linux-gnu:/opt/rust:ro \
  -v /usr/local/share/ca-certificates:/usr/local/share/ca-certificates:ro \
  -e NODE_EXTRA_CA_CERTS=/etc/ssl/certs/ca-certificates.crt \
  node:24-bookworm tail -f /dev/null
nerdctl exec $NAME bash /scripts/e3-setup-in.sh
