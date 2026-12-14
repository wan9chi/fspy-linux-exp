#!/bin/bash
# VM: after the E1/E3 case runs: drop global yarn/pnpm caches, browsers and corepack downloads (boardsesh, the only case left, needs none).
S=$HOME/exp/r2/envs-ctr/scripts
$S/clean.sh e1/home/.yarn e1/home/.local e3/home/.yarn e3/home/.local e1/w/tools/ms-playwright e3/w/tools/ms-playwright \
  e1/w/tools/corepack e3/w/tools/corepack e1/home/.vite-plus e3/home/.vite-plus
du -sh $HOME/exp/r2/envs-ctr
