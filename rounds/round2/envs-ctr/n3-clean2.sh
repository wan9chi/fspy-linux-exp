#!/bin/bash
# VM: free E3 NEW3 dir (container removed; keep out/) and E1 leftovers not needed by the rest of step 1.
cd ~/exp/r2/envs-ctr/n3 || exit 1
mkdir -p keep && mv e3/w/out keep/e3-out 2>/dev/null
rm -rf e3
rm -rf e1/w/a4 e1/w/step2 e1/w/gb
du -sh ~/exp/r2/envs-ctr; df -h ~ | tail -1
