#!/bin/bash
# INSIDE node:24-bookworm: build fspy-cli for new2/new1/main against bookworm's glibc 2.36.
# Mounts: /root = $W/e3/home, /b = $W/e3 (tars, src, out), /opt/rust = VM's nightly-2026-08-02 toolchain (ro)
set -u
L=/b/logs/build; mkdir -p $L
exec > $L/driver.log 2>&1
echo "start $(date -u +%FT%TZ)"
update-ca-certificates > /dev/null 2>&1; echo "update-ca rc=$?"
export PATH=/opt/rust/bin:$PATH CARGO_HOME=/root/.cargo TMPDIR=/b/tmp
mkdir -p $TMPDIR /b/bin
ldd --version | head -1; rustc -vV | head -3; cargo -V
for pair in new2:03fbfbff01b0466cd7bffbfae65dc12c4fc78e9a new1:e6699521c2086da746873920fa4ae76314a8cd18 main:1e28c75721325705e335429105bed172d667b0cb; do
  n=${pair%%:*}; sha=${pair#*:}
  [ -x /b/bin/fspy-cli-$n ] && { echo "have $n"; continue; }
  tar=/b/$sha.tar; [ -f $tar ] || tar=/srctars/$sha.tar
  S=/b/src-$n; rm -rf $S; mkdir -p $S; tar -xf $tar -C $S; find $S -type f -exec touch {} +
  cd $S
  CARGO_TARGET_DIR=/b/target-$n cargo build --release -p fspy --example cli -j 2 > $L/$n.log 2>&1; rc=$?
  echo "$n build rc=$rc $(date -u +%T)"
  if [ $rc = 0 ]; then
    cp /b/target-$n/release/examples/cli /b/bin/fspy-cli-$n
    echo "$n $sha bookworm-native $(sha256sum /b/bin/fspy-cli-$n | cut -c1-16)" >> /b/bin/BUILDS.txt
  fi
  rm -rf /b/target-$n $S
done
echo "end $(date -u +%FT%TZ)"; echo BUILD-DONE
