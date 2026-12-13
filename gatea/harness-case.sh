#!/bin/bash
# harness-case.sh SLUG CASE MODES : round 2's harness2 (lane.py prep + case) for one corpus case (A3 boardsesh, A7 palot).
# Binaries per the NEW3 re-check mapping: fspy-cli-new1 = NEW2, fspy-cli-new2 = NEW3, fspy-cli-main = main.
# Options go before the subcommand: Python 3.12 argparse leaves `rest` empty when they sit between `cmd` and the positionals.
# Env: GATEA_BIN (holds fspy-cli-new3/new2/main), REPO_ROOT (checkout of this repo), OUT.
set -u
SL=$1; CASE=$2; MODES=$3
export EXP=$HOME/exp
mkdir -p $EXP/bin $EXP/harness $EXP/logs $EXP/results "$OUT"
cp -r "$REPO_ROOT/harness2/." $EXP/harness/
cp "$GATEA_BIN/fspy-cli-new3" $EXP/bin/fspy-cli-new2
cp "$GATEA_BIN/fspy-cli-new2" $EXP/bin/fspy-cli-new1
cp "$GATEA_BIN/fspy-cli-main" $EXP/bin/fspy-cli-main
chmod +x $EXP/bin/fspy-cli-*
SKIP_BUILD=1 SKIP_PW_DEPS=1 bash $EXP/harness/setup-machine.sh gha > "$OUT/setup.log" 2>&1; echo "setup rc=$?"; tail -5 "$OUT/setup.log"
repo=$(echo "$SL" | sed 's/__/\//')
grep -h "\"repo\": \"$repo\"" $EXP/harness/queues/x86.jsonl | grep -v '"variant"' | head -1 > $EXP/queue.jsonl
cat $EXP/queue.jsonl | cut -c1-200
echo '{"env": "x86", "arch": "x86_64", "lanes": {}, "min_free_gb": 8, "prune_below_gb": 12}' > $EXP/machine.json
umask 022
mkdir -p /tmp/opencode && chmod 755 /tmp/opencode
echo "prep start $(date -u +%T)"
python3 -I $EXP/harness/lane.py --lane gA prep "$SL" > "$OUT/prep.log" 2>&1; echo "prep rc=$? $(date -u +%T)"
tail -5 "$OUT/prep.log" | cut -c1-300
echo "case start $(date -u +%T) load=$(cut -d' ' -f1-3 /proc/loadavg) mem=$(free -g | awk '/Mem/{print $7}')G avail"
python3 -I $EXP/harness/lane.py --lane gA --cpus 0-3 --modes "$MODES" case "$SL" "$CASE" > "$OUT/case.log" 2>&1
echo "case rc=$? $(date -u +%T)"
D=$EXP/results/$SL/$CASE
python3 -I "$(dirname "$0")/runs-summary.py" $D/runs.json $D
for f in $D/*.out; do echo "== $(basename $f): $(grep -aE '^ *(Tests|Test Files|[0-9]+ (pass|fail))' $f | tr -s ' ' | tr '\n' ' ' | cut -c1-300)"; grep -a -E 'linux-install-lifecycle|✗|\(fail\)' $f | head -5; done
grep -l "Segmentation fault" $D/*.err 2>/dev/null
grep -h "Killed" $D/*.err 2>/dev/null | head
shopt -s nullglob
mkdir -p "$OUT/case"; cp $D/runs.json "$OUT/case/" 2>/dev/null; for f in $D/*.err $D/*.out; do tail -c 200000 "$f" > "$OUT/case/$(basename $f)"; done
tail -30 "$OUT/case.log" | cut -c1-300
echo "CASE-DONE"
