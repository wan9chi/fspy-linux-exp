#!/bin/bash
# VM: NEW3 VM work finished. Keep out/ dirs, delete the rest through a container (files are owned by container root).
cd ~/exp/r2/envs-ctr/n3 || exit 1
nerdctl rm -f n3-e1 > /dev/null 2>&1
mkdir -p keep; [ -d e1/w/out ] && nerdctl run --rm -v $PWD:/n node:24-alpine sh -c 'cp -r /n/e1/w/out /n/keep/e1-out'
nerdctl run --rm -v $PWD:/n node:24-alpine sh -c 'rm -rf /n/e1 /n/e3; chown -R 0:0 /n/keep'
du -sh ~/exp/r2/envs-ctr; df -h ~ | tail -1
