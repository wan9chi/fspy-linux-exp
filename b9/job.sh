#!/bin/bash
# Runner side. usage: job.sh ctr|ctr-unconfined|bare   (env BUILDS, PLAN, KEEP)
# ctr: stock node:24-bookworm container with Docker's default seccomp (as envs-ctr e3-repro); ctr-unconfined: same with
# --security-opt seccomp=unconfined; bare: directly on the runner (Ubuntu 24.04, its libgc).
set -u
E=$1; R=$GITHUB_WORKSPACE; W=$HOME/w; mkdir -p $W/out
sudo sysctl -w kernel.core_pattern=/tmp/cores/core.%e.%p.%t
case $E in
  ctr|ctr-unconfined)
    SO=; [ $E = ctr-unconfined ] && SO="--security-opt seccomp=unconfined"
    docker run -d --name ctr $SO -v $W:/w -v $R:/r:ro node:24-bookworm tail -f /dev/null > /dev/null
    docker exec ctr bash -c 'export DEBIAN_FRONTEND=noninteractive; apt-get update -qq >/dev/null 2>&1; apt-get install -y -qq gdb libgc-dev binutils >/dev/null 2>&1; echo apt rc=$?'
    docker image inspect --format '{{index .RepoDigests 0}}' node:24-bookworm > $W/out/image.txt
    docker exec -e W=/w -e R=/r -e BUILDS="$BUILDS" -e PLAN="$PLAN" -e KEEP="${KEEP:-4}" ctr bash /r/b9/run.sh
    docker exec ctr chown -R "$(id -u)" /w/out ;;
  bare)
    sudo DEBIAN_FRONTEND=noninteractive apt-get update -qq > /dev/null 2>&1
    sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq gdb libgc-dev binutils gcc > /dev/null 2>&1; echo "apt rc=$?"
    W=$W R=$R bash $R/b9/run.sh ;;
  bare-rt)
    W=$W R=$R bash $R/b9/rt.sh ;;
esac
