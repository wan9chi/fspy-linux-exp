#!/bin/bash
# Runner side (GitHub-hosted ubuntu-24.04 / ubuntu-24.04-arm): one envs-ctr job.
# usage: job.sh e1-main|e3-main|e1-cases|e3-cases|e1-bs|e3-bs
# NEW4 phase: slot new2 = NEW4 (build under test), slot new1 = NEW3 (reference); step 1 runs at NEW4.
# Everything under test runs inside a stock Docker container with Docker's default seccomp profile (no --privileged,
# no --security-opt). /w is the job's work dir; results land in /w/out (uploaded by the workflow).
set -u
J=$1; R=$GITHUB_WORKSPACE; W=$HOME/w; mkdir -p $W/out $HOME/croot
NEW4=5a449ad8a2005510ae672eedb297c40a2f83d732 NEW3=fb9b87d83d2c9b07dfba21b544e47ce1a172a232 MAIN=1e28c75721325705e335429105bed172d667b0cb
S2=$NEW4 S1=$NEW3   # slot new2, slot new1
ARCH=$(uname -m); case $ARCH in aarch64) Q=vm.jsonl;; *) Q=x86.jsonl;; esac
cp -r $R/gateb $W/probes   # the suite writes nothing into its dir, but keep the checkout pristine
case $J in e1-*) IMG=node:24-alpine;; e3-*) IMG=node:24-bookworm;; esac
start() {  # name image
  docker run -d --name $1 --shm-size=256m ${ULIM:-} --tmpfs /noexec:rw,noexec,nosuid,nodev,size=64m \
    -v $W:/w -v $HOME/croot:/root -v $R/envs-ctr:/scripts:ro -v $W/probes:/probes -v $R/harness2:/h/harness:ro \
    $2 tail -f /dev/null > /dev/null
  docker exec $1 sh /scripts/setup-in.sh | tail -12
  [ -n "${ULIM:-}" ] && docker exec $1 mkdir -p /tmp/cores   # core_pattern dir, resolved in the container's mount ns
}
x() { docker exec "$@"; }
{ echo "job $J image $IMG"; docker image inspect --format '{{index .RepoDigests 0}}' $IMG 2>/dev/null || true
  docker version --format 'docker {{.Server.Version}}, containerd {{range .Server.Components}}{{.Name}}={{.Version}} {{end}}'
  docker info --format 'security: {{.SecurityOptions}} cgroup v{{.CgroupVersion}} kernel {{.KernelVersion}}'
  uname -a; nproc; free -g; df -h / ; } > $W/out/runner.txt 2>&1
docker pull -q $IMG > /dev/null && docker image inspect --format '{{index .RepoDigests 0}}' $IMG >> $W/out/runner.txt
cat $W/out/runner.txt
case $J in
  e1-main|e3-main)
    start ctr $IMG
    if [ $J = e1-main ]; then B="new2:$S2 new1:$S1"; M="untracked new1 new2"; MR="untracked:2 new1:2 new2:5"
    else B="new2:$S2 new1:$S1 main:$MAIN"; M="untracked main new1 new2"; MR="untracked:2 main:2 new1:2 new2:5"
      x ctr bash /scripts/chromium-in.sh; fi
    x -e BUILDS="$B" ctr bash /scripts/build-in.sh | tail -8
    cp $W/bin/BUILDS.txt $W/out/ || { echo "BUILD FAILED"; exit 1; }
    echo "::group::step 2"; x -e MODES="$M" -e B=/w/bin -e WK=/w/step2 -e SRC=/scripts/src ctr bash /scripts/step2.sh > $W/out/step2.log 2>&1; tail -3 $W/out/step2.log; echo "::endgroup::"
    echo "::group::A4"; x -e B=/w/bin -e D=/w/a4/jest16 -e MODES_RUNS="$MR" ctr bash /scripts/a4-jest.sh > $W/out/a4.log 2>&1; cat $W/out/a4.log | tail -12; echo "::endgroup::"
    echo "::group::probes"; x -e MODES="$(echo $M | tr ' ' ,)" -e B=/w/bin -e OUT=/w/out/probes -e WORKD=/w/gb -e EXTRA= ctr bash /scripts/probes-in.sh; echo "::endgroup::"
    echo "::group::step 1"; x -e SHA=$S2 -e CTRL_SHA=$([ $ARCH = aarch64 ] && echo $S1) ctr bash /scripts/step1-in.sh; echo "::endgroup::"
    ;;
  e1-cases|e3-cases|e1-bs|e3-bs|e1-bsc)
    # e1-bsc = e1-bs with core dumps kept (NEW4 boardsesh SIGSEGV triage): gdb summary of each core lands in out/cores
    [ $J = e1-bsc ] && { sudo sysctl -w kernel.core_pattern=/tmp/cores/core.%e.%p.%t; ULIM="--ulimit core=-1"; J=e1-bs; BSC=1; }
    start ctr $IMG
    case $J in e1-cases) P=plan-e1.json;; e3-cases) P=plan-e3-n3.json;; *) P=plan-bs.json;; esac
    if [ ${J%-*} = e1 ]; then B="new2:$S2 new1:$S1"; MODES=untracked,new1,new2; ST=Michael-Obele/svelte-motion,discordkit/discordkit,paperboytm/spool; [ $J = e1-bs ] && ST=
    else B="new2:$S2 new1:$S1 main:$MAIN"; MODES=untracked,main,new1,new2; ST=; [ $J = e3-cases ] && x ctr bash /scripts/chromium-in.sh; fi
    x -e BUILDS="$B" ctr bash /scripts/build-in.sh | tail -6
    cp $W/bin/BUILDS.txt $W/out/ || { echo "BUILD FAILED"; exit 1; }
    sudo rm -rf $W/target $W/src
    E=${J%-*}
    grep -q '"node": 24' $R/envs-ctr/$P && x -e ENVN=$E-$ARCH -e MODES=$MODES -e N=24 -e PLAN=/scripts/$P -e QUEUE=/h/harness/queues/$Q -e STRACE_REPOS=$ST ctr sh /scripts/cases-in.sh 2>&1 | tee $W/out/cases-n24.log | grep -E '^\{"repo"|^free|CASES-DONE|Traceback' | cut -c1-400
    grep -q '"node": 22' $R/envs-ctr/$P || N22=no
    if [ ${N22:-} = no ]; then :
    elif [ $E = e1 ]; then docker rm -f ctr > /dev/null; start ctr22 node:22-alpine; C=ctr22; else C=ctr; fi
    [ ${N22:-} = no ] || x -e ENVN=$E-$ARCH -e MODES=$MODES -e N=22 -e PLAN=/scripts/$P -e QUEUE=/h/harness/queues/$Q -e STRACE_REPOS=$ST $C sh /scripts/cases-in.sh 2>&1 | tee $W/out/cases-n22.log | grep -E '^\{"repo"|^free|CASES-DONE|Traceback' | cut -c1-400
    docker image inspect --format '{{index .RepoDigests 0}}' node:22-alpine >> $W/out/runner.txt 2>/dev/null
    [ -n "${BSC:-}" ] && x ${C:-ctr} sh -c 'mkdir -p /w/out/cores; apk add -q gdb file > /dev/null 2>&1; ls -la /tmp/cores > /w/out/cores/ls.txt 2>&1
      for c in /tmp/cores/core.*; do [ -f "$c" ] || continue; b=$(basename $c); file $c > /w/out/cores/$b.file.txt 2>&1
        exe=$(sed -n "s/.*execfn: .\([^,]*\).,.*/\1/p" /w/out/cores/$b.file.txt); [ -x "$exe" ] || exe=$(command -v node)
        gdb -batch -ex "info proc mappings" -ex "info threads" -ex "thread apply all bt 30" -ex "info registers" -ex "x/8i \$pc" -ex "info symbol \$pc" "$exe" "$c" > /w/out/cores/$b.gdb.txt 2>&1
        ls -la $c >> /w/out/cores/sizes.txt; rm -f $c; done'   # cores are GBs (next build): keep only the gdb summaries
    [ -n "${BSC:-}" ] && ls /tmp/cores 2>/dev/null | head
    ( cd $W/exp && tar -czf $W/out/exp-results.tgz --exclude='*.csv' cases.jsonl results logs )
    ;;
  e3-repro|e1-repro)
    sudo sysctl -w kernel.core_pattern=/tmp/cores/core.%e.%p.%t   # resolved in the crashing task's mount namespace
    start ctr $IMG
    B="new2:$S2 new1:$S1"; M="untracked new1 new2"; [ $J = e3-repro ] && { B="$B main:$MAIN"; M="untracked main new1 new2"; }
    x -e BUILDS="$B" ctr bash /scripts/build-in.sh | tail -6
    cp $W/bin/BUILDS.txt $W/out/ || { echo "BUILD FAILED"; exit 1; }
    x -e B=/w/bin -e MODES="$M" -e N=${REPRO_N:-300} -e P=${REPRO_P:-30} ctr bash /scripts/repro-in.sh
    ;;
esac
sudo chown -R "$(id -u)" $W/out 2>/dev/null
echo JOB-DONE
