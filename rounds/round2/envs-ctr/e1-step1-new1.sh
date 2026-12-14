#!/bin/bash
set -e
W=~/exp/r2/envs-ctr
if [ ! -d $W/e1/src-new1/crates ]; then
  mkdir -p $W/e1/src-new1 && tar -xf ~/exp/r2/src-tars/e6699521c2086da746873920fa4ae76314a8cd18.tar -C $W/e1/src-new1
  find $W/e1/src-new1 -type f -exec touch {} +
fi
nerdctl rm envs-ctr-e1s1 >/dev/null 2>&1 || true
nerdctl run -d --name envs-ctr-e1s1n1 --cpus 2 --cpuset-cpus 4-7 --memory 5g --shm-size=256m \
  -v $W/e1/home:/root -v $W/e1/src-new2:/src -v $W/e1/src-new1:/src1 -v $W/e1/logs/step1:/logs -v $W/e1/tmp:/work/tmp \
  -v $W/scripts:/scripts:ro \
  -v /etc/ssl/certs/ca-certificates.crt:/etc/ssl/certs/ca-certificates.crt:ro \
  -e NODE_EXTRA_CA_CERTS=/etc/ssl/certs/ca-certificates.crt \
  node:24-alpine sh /scripts/e1-step1-new1-in.sh
