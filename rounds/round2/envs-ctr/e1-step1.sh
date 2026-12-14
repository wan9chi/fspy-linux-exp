#!/bin/bash
# VM: start E1 step 1 container (detached)
set -e
W=~/exp/r2/envs-ctr
mkdir -p $W/e1/home $W/e1/logs/step1 $W/e1/tmp
if [ ! -d $W/e1/src-new2/crates ]; then
  mkdir -p $W/e1/src-new2 && tar -xf ~/exp/r2/src-tars/03fbfbff01b0466cd7bffbfae65dc12c4fc78e9a.tar -C $W/e1/src-new2
  find $W/e1/src-new2 -type f -exec touch {} +
fi
nerdctl run -d --name envs-ctr-e1s1 --cpus 2 --cpuset-cpus 4-7 --memory 5g --shm-size=256m \
  -v $W/e1/home:/root -v $W/e1/src-new2:/src -v $W/e1/logs/step1:/logs -v $W/e1/tmp:/work/tmp \
  -v $W/scripts:/scripts:ro \
  -v /etc/ssl/certs/ca-certificates.crt:/etc/ssl/certs/ca-certificates.crt:ro \
  -e NODE_EXTRA_CA_CERTS=/etc/ssl/certs/ca-certificates.crt \
  node:24-alpine sh /scripts/e1-step1-in.sh
