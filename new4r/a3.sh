#!/bin/bash
# a3.sh MODES: boardsesh/boardsesh c1-typecheck through round 2's harness2 (lane.py prep + case), as gatea/harness-case.sh,
# with the NEW4 mapping: fspy-cli-new2 = NEW4, fspy-cli-new1 = NEW3, fspy-cli-main = main. Queue and env by arch.
# Env: GATEA_BIN (fspy-cli-new4/new3/main), REPO_ROOT, OUT.
set -u
SL=boardsesh__boardsesh; CASE=c1-typecheck; MODES=$1
export EXP=$HOME/exp
mkdir -p $EXP/bin $EXP/harness $EXP/logs $EXP/results "$OUT"
cp -r "$REPO_ROOT/harness2/." $EXP/harness/
cp "$GATEA_BIN/fspy-cli-new4" $EXP/bin/fspy-cli-new2
cp "$GATEA_BIN/fspy-cli-new3" $EXP/bin/fspy-cli-new1
cp "$GATEA_BIN/fspy-cli-main" $EXP/bin/fspy-cli-main
chmod +x $EXP/bin/fspy-cli-*
case "$(uname -m)" in x86_64) envn=x86;; *) envn=arm;; esac
SKIP_BUILD=1 SKIP_PW_DEPS=1 bash $EXP/harness/setup-machine.sh gha > "$OUT/setup.log" 2>&1; echo "setup rc=$?"; tail -5 "$OUT/setup.log"
grep -h '"repo": "boardsesh/boardsesh"' $EXP/harness/queues/$envn.jsonl | grep -v '"variant"' | head -1 > $EXP/queue.jsonl
cut -c1-200 $EXP/queue.jsonl
echo "{\"env\": \"$envn\", \"arch\": \"$(uname -m)\", \"lanes\": {}, \"min_free_gb\": 8, \"prune_below_gb\": 12}" > $EXP/machine.json
umask 022
mkdir -p /tmp/opencode && chmod 755 /tmp/opencode
echo "prep start $(date -u +%T)"
python3 -I $EXP/harness/lane.py --lane gA prep "$SL" > "$OUT/prep.log" 2>&1; echo "prep rc=$? $(date -u +%T)"
tail -5 "$OUT/prep.log" | cut -c1-300
echo "case start $(date -u +%T) load=$(cut -d' ' -f1-3 /proc/loadavg) mem=$(free -g | awk '/Mem/{print $7}')G avail"
python3 -I $EXP/harness/lane.py --lane gA --cpus 0-3 --modes "$MODES" case "$SL" "$CASE" > "$OUT/case.log" 2>&1
echo "case rc=$? $(date -u +%T)"
D=$EXP/results/$SL/$CASE
python3 -I "$REPO_ROOT/gatea/runs-summary.py" $D/runs.json $D
for f in $D/*.err; do echo "== $(basename $f): $(grep -acE 'Segmentation fault|SIGSEGV' $f) segv lines; $(grep -aE 'Collecting page data|Compiled|exit code|ELIFECYCLE' $f | tail -2 | tr '\n' ' ' | cut -c1-250)"; done
shopt -s nullglob
mkdir -p "$OUT/case"; cp $D/runs.json "$OUT/case/" 2>/dev/null; for f in $D/*.err $D/*.out; do tail -c 200000 "$f" > "$OUT/case/$(basename $f)"; done
cat /tmp/cores/meta.txt 2>/dev/null > "$OUT/core-meta.txt"
tail -30 "$OUT/case.log" | cut -c1-300
echo "CASE-DONE"
