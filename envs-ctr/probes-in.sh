#!/bin/bash
# INSIDE the container: Gate B probe suite (§4.1 §4.2 §4.4 §4.6). env: MODES (comma list), B, OUT, WORKD, EXTRA.
export PATH=/root/.cargo/bin:/w/tools/shims-v24:/w/tools/node-v24/bin:/w/tools/bun/bin:$PATH
export COREPACK_HOME=/w/tools/corepack COREPACK_ENABLE_DOWNLOAD_PROMPT=0 RUSTUP_TOOLCHAIN=$(cat $B/TOOLCHAIN)
export GATEB_NOEXEC_DIR=/noexec GATEB_BUN=$(command -v bun)
c=$(ls -d /w/tools/ms-playwright/chromium-*/chrome-linux*/chrome 2>/dev/null | head -1); [ -n "$c" ] && export GATEB_CHROMIUM=$c
export TMPDIR=$WORKD/tmp; mkdir -p $TMPDIR
echo "start $(date -u +%FT%TZ) modes=$MODES"
/probes/run-probes.sh --bin-dir $B --modes $MODES --out $OUT --work $WORKD --repeat-failing 3 $EXTRA > $OUT.driver.log 2>&1
echo "run-probes rc=$? $(date -u +%FT%TZ)"
python3 -I /probes/tools/summarize.py $OUT/results.jsonl $MODES 30 > $OUT/summary-table.md 2>&1
awk -F' \\| ' '/^\| [a-z]/{print $1" => "$NF}' $OUT/summary-table.md | grep -v "PASS |$" | grep -v "=> NEW2 result"
echo PROBES-DONE
