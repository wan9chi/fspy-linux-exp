#!/bin/bash
# R2 small B6 items on one runner: A1 (C repro) and A4 (Jest + next/jest + SWC wasm plugin with Next 16.4.6 and
# 15.5.29; next build + plugin + 12 s page). Modes MODES (default "untracked main new3 new4"); counts N1 (A1, 10),
# NJ (Jest, 20), NB (next build, 3). SMOKE=1: A1 only, 2 runs.
# Env: GATEA_BIN, GATEA_WORK, OUTD. Reuses gatea/ setup scripts read-only.
set -u
H=$(cd "$(dirname "$0")" && pwd); GA=$H/../gatea
export W=$GATEA_WORK; . $GA/common.sh
MODES=${MODES:-untracked main new3 new4}
N1=${N1:-10}; NJ=${NJ:-20}; NB=${NB:-3}; [ -n "${SMOKE:-}" ] && N1=2
item a1; gcc -O2 -pthread -o $W/a1/b6 $F/B6-freed-altstack.c
for m in $MODES; do TO=60 OKGREP='ok' bash $H/rep.sh a1 $m $N1 $W/a1 -- $W/a1/b6; done
[ -n "${SMOKE:-}" ] && exit 0
item a4; export TMPDIR=$W/tmp/a4 NEXT_TELEMETRY_DISABLED=1
bash $GA/a4-jest-setup.sh $W/a4/b6jest 16.4.6 @swc/plugin-remove-console jest@30 2>&1 | tail -2
bash $GA/a4-jest-setup.sh $W/a4/b6jest15 15.5.29 @swc/plugin-remove-console@9.0.0 jest@30.5.2 2>&1 | tail -2
for d in b6jest b6jest15; do for m in $MODES; do
  PRE='rm -rf .jest-cache' OKGREP='^Tests:.*passed' BADGREP='removed by the plugin' TO=300 \
    bash $H/rep.sh a4-$d $m $NJ $W/a4/$d -- $W/a4/$d/node_modules/.bin/jest
done; done
bash $GA/a4-next-setup.sh 2>&1 | tail -2
for m in $MODES; do PRE='rm -rf .next' TO=600 bash $H/rep.sh a4-b6next $m $NB $W/a4/b6next -- $W/a4/b6next/node_modules/.bin/next build; done
echo B6-DONE
