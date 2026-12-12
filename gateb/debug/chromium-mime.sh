#!/bin/bash
# Debug for m-chromium-sandbox on x86-64: strace sees stat() of mime.cache files that fspy's CSV lacks.
# (1) strace -f untracked: which process makes the call and what it returns; (2) strace -f around fspy-cli-new2:
# does the call happen under fspy, is it trapped (SIGSYS), and is it in the CSV. Needs the suite's deps
# (run after ci-gha.sh with ONLY containing m-chromium-sandbox). Env: GATEB_BIN, GATEB_WORK, GATEB_OUT, GATEB_CHROMIUM.
set -u
D=$GATEB_WORK/work/deps/playwright
O=$GATEB_OUT/chromium-mime
mkdir -p "$O"
node=$(command -v node)
export TMPDIR=$GATEB_WORK/tmpdir
run() {  # run LABEL CMD...
  local d=$O/$1; shift
  mkdir -p "$d"
  ( cd "$d" && strace -f -qq -tt -y -s 4096 -o "$d/strace.log" "$@" > "$d/stdout.txt" 2> "$d/stderr.txt" )
  echo "$(basename "$d"): rc=$? strace_mime=$(grep -c 'mime/mime.cache' "$d/strace.log") csv_mime=$(grep -c 'mime/mime.cache' "$d/new2.csv" 2>/dev/null) content=$(grep -c CONTENT "$d/stdout.txt")" | tee -a "$O/summary.txt"
}
for i in 1 2 3 4; do
  run untracked-$i "$node" "$D/chromium-sbx.mjs" "$GATEB_CHROMIUM" "file://$D/page.html"
  run new2-$i "$GATEB_BIN/fspy-cli-new2" -o "$O/new2-$i/new2.csv" "$node" "$D/chromium-sbx.mjs" "$GATEB_CHROMIUM" "file://$D/page.html"
done
for d in "$O"/*/; do
  echo "== $d"
  grep -n 'mime/mime.cache' "$d/strace.log" | head -12
done | tee "$O/mime-lines.txt" | cut -c1-400
