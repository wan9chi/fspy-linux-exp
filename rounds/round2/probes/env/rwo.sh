#!/bin/sh
# Environment for the aarch64 lima VM `rwo` (round 2). usage: env/rwo.sh [run-probes.sh args...]
# Defaults: bin dir ~/exp/r2/bin, work + TMPDIR under ~/exp/r2/tmp/gateB, CPUs 4-7.
export PATH="$HOME/exp/tools/node-v24/bin:$HOME/exp/tools/go/bin:$HOME/exp/tools/bun/bin:$HOME/exp/tools/shims-v24:$HOME/.cargo/bin:$PATH"
[ -d "$HOME/exp/tools/node-v24/bin" ] || export PATH="$HOME/node-v24.21.0-linux-arm64/bin:$PATH"
export NODE_EXTRA_CA_CERTS=/etc/ssl/certs/ca-certificates.crt
export COREPACK_HOME="$HOME/exp/tools/corepack" COREPACK_ENABLE_DOWNLOAD_PROMPT=0
# a private copy: ~/exp/tools/ms-playwright is shared and Playwright installs prune it
export GATEB_CHROMIUM="${GATEB_CHROMIUM:-$(ls -d $HOME/exp/r2/tmp/gateB/browsers/chromium-*/chrome-linux*/chrome 2>/dev/null | head -1)}"
[ -x "$HOME/edge-research/selfexe/dl/dotnet/dotnet" ] && export GATEB_DOTNET="${GATEB_DOTNET:-$HOME/edge-research/selfexe/dl/dotnet/dotnet}"
export TMPDIR="$HOME/exp/r2/tmp/gateB"
mkdir -p "$TMPDIR"
exec "$(dirname "$0")/../run-probes.sh" --bin-dir "$HOME/exp/r2/bin" --work "$TMPDIR/work" --cpus 4-7 "$@"
