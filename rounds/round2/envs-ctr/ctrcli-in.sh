#!/bin/sh
# INSIDE node:24-alpine: build fspy-cli at NEW2 with CI's musl RUSTFLAGS (-crt-static, dynamic musl, as shipped in vp),
# debug (like the tests) and release, then check whether a tracked node child sees its environment.
apk add --no-cache bash curl git musl-dev gcc g++ python3 strace file > /dev/null 2>&1
export PATH=/root/.cargo/bin:$PATH RUSTFLAGS="-D warnings -C target-feature=-crt-static" CARGO_TARGET_DIR=/src/target TMPDIR=/work/tmp
cd /src
cargo build -p fspy --example cli -j 2 > /logs/ctrcli-build.log 2>&1; echo "debug build rc=$?"
cargo build --release -p fspy --example cli -j 2 >> /logs/ctrcli-build.log 2>&1; echo "release build rc=$?"
mkdir -p /out; cp target/debug/examples/cli /out/fspy-cli-new2-ctrdbg; cp target/release/examples/cli /out/fspy-cli-new2-ctrrel
file /out/* /eb/fspy-cli-new2 | sed 's/BuildID[^,]*,//'
cd /work/tmp
for c in /eb/fspy-cli-new2 /out/fspy-cli-new2-ctrrel /out/fspy-cli-new2-ctrdbg; do
  echo "=== $c"
  echo "  node execFileSync(env) lines: $($c -o /dev/null $(command -v node) -e 'process.stdout.write(require("child_process").execFileSync("env"))' 2>/dev/null | grep -c =)"
  echo "  node process.env keys: $($c -o /dev/null $(command -v node) -e 'console.log(Object.keys(process.env).length)' 2>/dev/null)"
  echo "  sh -> env lines: $($c -o /dev/null /bin/sh -c env 2>/dev/null | grep -c =)"
done
echo "untracked: node execFileSync(env) lines: $(node -e 'process.stdout.write(require("child_process").execFileSync("env"))' | grep -c =)"
echo CTRCLI-DONE
