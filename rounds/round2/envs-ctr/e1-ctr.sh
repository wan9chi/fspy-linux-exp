#!/bin/bash
# VM: start the long-lived E1 container (node:${NODE_MAJOR:-24}-alpine) for steps 2-4; then run e1-setup-in.sh inside.
set -e
W=~/exp/r2/envs-ctr; N=${NODE_MAJOR:-24}; NAME=envs-ctr-e1-n$N
mkdir -p $W/e1/w $W/probes
[ -f $W/probes/run-probes.sh ] || cp -a ~/exp/r2/probes/. $W/probes/
nerdctl run -d --name $NAME --cpus 2 --cpuset-cpus 4-7 --memory ${MEM:-5g} --shm-size=256m \
  --tmpfs /noexec:rw,noexec,nosuid,nodev,size=64m \
  -v $W/e1/home:/root -v $W/e1/w:/w -v $W/e1/bin:/eb:ro -v $W/scripts:/scripts:ro -v $W/probes:/probes \
  -v $HOME/exp/r2/harness:/h/harness:ro \
  -v /etc/ssl/certs/ca-certificates.crt:/etc/ssl/certs/ca-certificates.crt:ro \
  -e NODE_EXTRA_CA_CERTS=/etc/ssl/certs/ca-certificates.crt \
  node:$N-alpine tail -f /dev/null
nerdctl exec $NAME sh /scripts/e1-setup-in.sh
