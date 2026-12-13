#!/bin/bash
# rep.sh SLUG CASE REPS MODES [EARLIER]  -- round-2 sweep triage: prepare SLUG in lane t1 with the harness2 lane.py,
# run every case listed before CASE once untracked (they may produce CASE's inputs; EARLIER=none skips that), then
# run CASE REPS times with MODES (comma list, e.g. pre,untracked,new2,new1). Each repetition's runs.json and the
# .out/.err of every mode are kept in $EXP/triage/<slug>/<case>/rep-<i>/; access CSVs are dropped except rep 1's (KEEP_RAW=1 keeps every rep's).
set -u
SL=$1; C=$2; N=$3; MODES=$4; EARLIER=${5:-auto}
H=$EXP/harness
O=$EXP/triage/$SL/$C
mkdir -p "$O"
python3 -I "$H/lane.py" prep "$SL" --lane t1 > "$O/prep.json" 2>&1 || true
R=$EXP/results/$SL
[ -f "$R/repo.json" ] || { echo "prep failed"; tail -20 "$O/prep.json"; exit 1; }
if [ "$EARLIER" != none ]; then
  for c in $(python3 -I -c 'import json,sys
cs=[c["id"] for c in json.load(open(sys.argv[1]))["cases"]]
print(" ".join(cs[:cs.index(sys.argv[2])]))' "$R/repo.json" "$C"); do
    echo "earlier $c"; python3 -I "$H/lane.py" case "$SL" "$c" --lane t1 --cpus 0-1 --modes pre,untracked > "$O/earlier-$c.json" 2>&1 || true
  done
fi
for i in $(seq 1 "$N"); do
  python3 -I "$H/lane.py" case "$SL" "$C" --lane t1 --cpus 0-1 --modes "$MODES" > "$O/case-$i.json" 2>&1 || true
  mkdir -p "$O/rep-$i"
  cp "$R/$C"/runs.json "$O/rep-$i/" 2>/dev/null
  for m in ${MODES//,/ }; do cp "$R/$C/$m".out "$R/$C/$m".err "$O/rep-$i/" 2>/dev/null; { [ "$i" = 1 ] || [ -n "${KEEP_RAW:-}" ]; } && cp "$R/$C/$m".raw.gz "$O/rep-$i/" 2>/dev/null; done
  python3 -I "$(dirname "$0")/summ.py" "$O/rep-$i/runs.json" "rep-$i" | tee -a "$O/summary.txt"
done
