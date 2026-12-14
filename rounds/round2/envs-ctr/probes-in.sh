#!/bin/bash
# INSIDE a container: Gate B probe suite (§4.1 §4.2 §4.4 §4.6). env: MODES (comma list), B (bin dir), OUT, WORKD, EXTRA (args)
export PATH=/root/.cargo/bin:/w/tools/shims-v24:/w/tools/bun/bin:$PATH
export COREPACK_HOME=/w/tools/corepack COREPACK_ENABLE_DOWNLOAD_PROMPT=0 NODE_EXTRA_CA_CERTS=/etc/ssl/certs/ca-certificates.crt
export GATEB_NOEXEC_DIR=/noexec GATEB_BUN=$(command -v bun)
[ -n "${GATEB_CHROMIUM_X:-}" ] && export GATEB_CHROMIUM=$GATEB_CHROMIUM_X
export TMPDIR=$WORKD/tmp; mkdir -p $TMPDIR
echo "start $(date -u +%FT%TZ) modes=$MODES"
/probes/run-probes.sh --bin-dir $B --modes $MODES --out $OUT --work $WORKD --repeat-failing 3 $EXTRA > $OUT.driver.log 2>&1
echo "run-probes rc=$? $(date -u +%FT%TZ)"
echo PROBES-DONE
