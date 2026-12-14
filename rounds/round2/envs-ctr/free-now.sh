#!/bin/bash
# VM: supervisor's disk request (19:5xZ): drop caches and leftovers of finished E1/E3 work; results stay.
S=$HOME/exp/r2/envs-ctr/scripts
$S/clean.sh e1/home/.rustup e1/home/.cargo e1/home/.local/share/pnpm e1/w/tools/ms-playwright e1/w/tools/bun-cache \
  e1/w/tools/pnpm-store e1/w/tools/npm-cache e1/w/dl e3/w/npmc e3/w/tools/pnpm-store e3/w/tools/npm-cache e3/w/tools/bun-cache
du -sh $HOME/exp/r2/envs-ctr
