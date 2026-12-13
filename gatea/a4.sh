#!/bin/bash
# A4: Jest repro with Next 16.4.6 and 15.5.29 (NEW3 x20 each) and next build + plugin + 12 s page (NEW3 x3).
# References: untracked x3, NEW2 x3, NEW1 x2 (trigger), main x1. JEST15=0 / NEXTBUILD=0 skip those parts; N3 = NEW3 runs.
G=$(cd "$(dirname "$0")" && pwd); . $G/common.sh; item a4
N3=${N3:-20}
bash $G/a4-jest-setup.sh $W/a4/b6jest 16.4.6 @swc/plugin-remove-console jest@30
[ "${JEST15:-1}" = 1 ] && bash $G/a4-jest-setup.sh $W/a4/b6jest15 15.5.29 @swc/plugin-remove-console@9.0.0 jest@30.5.2
for d in b6jest $( [ "${JEST15:-1}" = 1 ] && echo b6jest15 ); do
  bash $G/a4-jest-run.sh $W/a4/$d untracked 3
  bash $G/a4-jest-run.sh $W/a4/$d new1 ${N1:-2}
  bash $G/a4-jest-run.sh $W/a4/$d new2 3
  bash $G/a4-jest-run.sh $W/a4/$d new3 $N3
  [ -x $B/fspy-cli-main ] && bash $G/a4-jest-run.sh $W/a4/$d main 1
done
if [ "${NEXTBUILD:-1}" = 1 ]; then
  bash $G/a4-next-setup.sh
  bash $G/a4-next-run.sh untracked 1
  bash $G/a4-next-run.sh new1 1
  bash $G/a4-next-run.sh new2 1
  bash $G/a4-next-run.sh new3 3
fi
echo "A4-DONE $(date -u +%T)"
