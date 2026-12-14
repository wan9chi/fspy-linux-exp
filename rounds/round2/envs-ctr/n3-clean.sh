#!/bin/bash
# VM: free NEW3 build leftovers (fspy-cli builds are done and copied to /w/bin).
cd ~/exp/r2/envs-ctr/n3 || exit 1
rm -rf e1/w/target e3/w/target e1/w/dl e3/w/dl
touch e3/w/SKIP_STEP1
df -h ~ | tail -1
