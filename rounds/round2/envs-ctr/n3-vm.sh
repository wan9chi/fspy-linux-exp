#!/bin/bash
# VM: NEW3 re-check steps 1-2 on aarch64 for E1 (node:24-alpine) and E3 (node:24-bookworm), in parallel containers.
# Slots: new1 = NEW2 (03fbfbff), new2 = NEW3 (fb9b87d8), main = 1e28c757 (E3). Builds made in each container.
W=~/exp/r2/envs-ctr/n3; S=$W/scripts
NEW3=fb9b87d83d2c9b07dfba21b544e47ce1a172a232 NEW2=03fbfbff01b0466cd7bffbfae65dc12c4fc78e9a MAIN=1e28c75721325705e335429105bed172d667b0cb
run_env() {  # e image cpuset
  e=$1; img=$2; cs=$3; mkdir -p $W/$e/w/out $W/$e/root; L=$W/$e/w/out/driver.log
  ca="-v /etc/ssl/certs/ca-certificates.crt:/etc/ssl/certs/ca-certificates.crt:ro"
  [ $e = e3 ] && ca="-v /usr/local/share/ca-certificates:/usr/local/share/ca-certificates:ro"
  nerdctl run -d --name n3-$e --cpuset-cpus $cs --memory 5g --shm-size=256m --tmpfs /noexec:rw,noexec,nosuid,nodev,size=64m \
    -v $W/$e/w:/w -v $W/$e/root:/root -v $S:/scripts:ro -v $W/probes:/probes $ca \
    -e NODE_EXTRA_CA_CERTS=/etc/ssl/certs/ca-certificates.crt $img tail -f /dev/null > /dev/null
  x() { nerdctl exec "$@"; }
  { echo "start $(date -u +%FT%TZ) $e $img"; nerdctl image inspect --format '{{index .RepoDigests 0}}' $img
    [ $e = e3 ] && x n3-$e update-ca-certificates > /dev/null 2>&1
    x n3-$e sh /scripts/setup-in.sh | tail -8
    if [ $e = e1 ]; then B="new2:$NEW3 new1:$NEW2"; M="untracked new1 new2"; MR="untracked:2 new1:2 new2:5"
    else B="new2:$NEW3 new1:$NEW2 main:$MAIN"; M="untracked main new1 new2"; MR="untracked:2 main:2 new1:2 new2:5"; fi
    x -e BUILDS="$B" n3-$e bash /scripts/build-in.sh | tail -6
    x -e MODES="$M" -e B=/w/bin -e WK=/w/step2 -e SRC=/scripts/src n3-$e bash /scripts/step2.sh > $W/$e/w/out/step2.log 2>&1; echo "step2 done $(date -u +%T)"
    x -e B=/w/bin -e D=/w/a4/jest16 -e MODES_RUNS="$MR" n3-$e bash /scripts/a4-jest.sh > $W/$e/w/out/a4.log 2>&1; tail -9 $W/$e/w/out/a4.log
    x -e MODES="$(echo $M | tr ' ' ,)" -e B=/w/bin -e OUT=/w/out/probes -e WORKD=/w/gb -e EXTRA= n3-$e bash /scripts/probes-in.sh
    x -e SHA=$NEW3 n3-$e bash /scripts/step1-in.sh
    echo "end $(date -u +%FT%TZ)"; echo N3-DONE; } > $L 2>&1
}
run_env e1 node:24-alpine 0-3 &
run_env e3 node:24-bookworm 4-7 &
wait
