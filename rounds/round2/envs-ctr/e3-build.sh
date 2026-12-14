#!/bin/bash
set -e
W=~/exp/r2/envs-ctr
mkdir -p $W/e3/home $W/e3/logs
nerdctl run -d --name envs-ctr-e3build --cpus 2 --cpuset-cpus 4-7 --memory 4g \
  -v $W/e3/home:/root -v $W/e3:/b -v ~/exp/r2/src-tars:/srctars:ro \
  -v $HOME/.rustup/toolchains/nightly-2026-08-02-aarch64-unknown-linux-gnu:/opt/rust:ro \
  -v $W/scripts:/scripts:ro \
  -v /usr/local/share/ca-certificates:/usr/local/share/ca-certificates:ro \
  node:24-bookworm bash /scripts/e3-build-in.sh
