#!/bin/bash
# guest.sh STAGE  -- runs inside the KVM guest (stock Rocky 8 or Ubuntu 22.04 cloud image) as the cloud-init user.
# Stages: setup, build, probe, tests, step2, gateb. Output goes to ~/out (fetched by kvm-run.sh).
# Builds: NEW2/NEW1/main fspy-cli from voidzero-dev/vite-task, natively on the guest's glibc.
set -u
NEW2=03fbfbff01b0466cd7bffbfae65dc12c4fc78e9a
NEW1=e6699521c2086da746873920fa4ae76314a8cd18
MAIN=1e28c75721325705e335429105bed172d667b0cb
# NEW3 re-check: envs/buildset.env (written by the workflow) can repoint the slots, e.g. new2 = NEW3, new1 = NEW2
[ -f $HOME/envs/buildset.env ] && . $HOME/envs/buildset.env
E=$HOME/envs; O=$HOME/out; T=$HOME/r2; mkdir -p $O $T/tools $T/bin $T/tmp $T/src
export TMPDIR=$T/tmp
. /etc/os-release
if [ "$ID" = rocky ]; then PY=python3.11; else PY=python3; fi
envsh() {
  [ -f ~/.cargo/env ] && . ~/.cargo/env
  export PATH=$T/tools/node-v${1:-24}/bin:$T/tools/go/bin:$T/bin:$PATH TMPDIR=$T/tmp COREPACK_ENABLE_DOWNLOAD_PROMPT=0
}
stage=$1; exec > >(tee -a $O/$stage.log) 2>&1
echo "== stage $stage start $(date -u +%FT%TZ) on $(uname -srm) ($PRETTY_NAME)"
case $stage in
setup)
  if [ "$ID" = rocky ]; then
    echo "exclude=kernel kernel-core kernel-modules kernel-modules-extra" | sudo tee -a /etc/dnf/dnf.conf >/dev/null   # keep the image's own kernel (kernel-headers stay installable)
    sudo dnf -y -q --enablerepo=powertools install gcc gcc-c++ make git strace python3.11 glibc-static libstdc++-static \
      gdb gc-devel libasan tar xz procps-ng psmisc time util-linux which unzip findutils diffutils \
      nss atk at-spi2-atk cups-libs libdrm libxkbcommon libXcomposite libXdamage libXrandr mesa-libgbm pango alsa-lib gtk3 >/dev/null
    rc=$?; echo "dnf rc=$rc"; [ $rc = 0 ] || exit 1
  else
    sudo DEBIAN_FRONTEND=noninteractive apt-get update -q >/dev/null
    sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -q build-essential git strace gdb libgc-dev musl-tools python3 \
      procps psmisc curl xz-utils time >/dev/null
    rc=$?; echo "apt rc=$rc"; [ $rc = 0 ] || exit 1
  fi
  curl -sSf https://sh.rustup.rs | sh -s -- -y -q --default-toolchain none --profile minimal >/dev/null 2>&1
  . ~/.cargo/env
  rustup toolchain install nightly-2026-08-02 --profile default -t x86_64-unknown-linux-musl -t x86_64-unknown-none \
    -t aarch64-unknown-none-softfloat >/dev/null 2>&1; echo "rustup rc=$?"
  rustup default nightly-2026-08-02 >/dev/null 2>&1
  cd $T/tools
  for v in 22.24.0 24.24.0; do m=${v%%.*}
    curl -sSfLO https://nodejs.org/dist/v$v/node-v$v-linux-x64.tar.xz
    curl -sSfL https://nodejs.org/dist/v$v/SHASUMS256.txt | grep " node-v$v-linux-x64.tar.xz\$" | sha256sum -c -
    mkdir -p node-v$m && tar -xJf node-v$v-linux-x64.tar.xz -C node-v$m --strip-components=1 && rm node-v$v-linux-x64.tar.xz
    PATH=$T/tools/node-v$m/bin:$PATH corepack enable
  done
  curl -sSfL https://go.dev/dl/go1.27.5.linux-amd64.tar.gz | tar -xz -C $T/tools
  envsh 24; corepack prepare pnpm@11.24.0 --activate >/dev/null 2>&1
  echo "node22 $($T/tools/node-v22/bin/node -v) node24 $(node -v) pnpm $(pnpm -v) go $(go version) $(rustc -V)"
  ;;
build)
  envsh 24
  for p in new2:$NEW2 new1:$NEW1 main:$MAIN; do n=${p%%:*}; s=${p#*:}
    git init -q $T/src/$n; git -C $T/src/$n fetch -q --depth 1 https://github.com/voidzero-dev/vite-task.git $s
    git -C $T/src/$n checkout -q FETCH_HEAD; test "$(git -C $T/src/$n rev-parse HEAD)" = $s || exit 1
    t0=$(date +%s)
    (cd $T/src/$n && CARGO_TARGET_DIR=$T/target/$n cargo build --release -p fspy --example cli > $O/build-$n.log 2>&1)
    echo "build $n rc=$? $(( $(date +%s) - t0 ))s"
    cp $T/target/$n/release/examples/cli $T/bin/fspy-cli-$n && sha256sum $T/bin/fspy-cli-$n | tee -a $O/bins.sha256
    $T/bin/fspy-cli-$n -o /dev/null /bin/cat /etc/hostname
  done
  ;;
probe)
  envsh 24
  cd $T/tmp && gcc -O2 -Wall -o syscall-probe $E/step2/syscall-probe.c && ./syscall-probe | tee $O/syscall-probe.txt
  {
    echo "uname: $(uname -a)"; echo "os: $PRETTY_NAME"; echo "glibc: $(ldd --version | head -1)"
    grep Seccomp /proc/self/status
    grep -E 'CONFIG_(CHECKPOINT_RESTORE|SECCOMP_FILTER|SECURITY_LANDLOCK)[= ]' /boot/config-$(uname -r)
    echo "lsm: $(sudo cat /sys/kernel/security/lsm)"; echo "selinux: $(getenforce 2>/dev/null || echo n/a)"
    for s in user.max_user_namespaces kernel.unprivileged_userns_clone kernel.apparmor_restrict_unprivileged_userns kernel.yama.ptrace_scope; do
      echo "$s = $(sysctl -n $s 2>&1)"; done
    echo "pagesize: $(getconf PAGESIZE)"; echo "cpu: $(grep -m1 'model name' /proc/cpuinfo)"; nproc; free -m | head -2
  } | tee $O/envinfo.txt
  ;;
tests)
  envsh 22
  cd $T/src/new2; export CARGO_TARGET_DIR=$T/target/new2
  pk=""; for c in crates/fspy*; do c=${c#crates/}
    case $c in fspy_benchmark*|fspy_detours_sys|fspy_preload_windows|fspy_preload_macos) continue;; esac
    [ "$ID" = rocky ] && [ $c = fspy_elf_loader_tests ] && continue   # needs -static-pie: EL8 glibc has no rcrt1.o
    pk="$pk -p $c"; done
  echo "packages:$pk"
  cargo test $pk --no-fail-fast > $O/tests-default.log 2>&1; echo "default rc=$?"
  if [ "$ID" != rocky ]; then cargo test --release -p fspy_elf_loader_tests --no-fail-fast > $O/tests-release-elf.log 2>&1; echo "release-elf rc=$?"; fi
  pnpm install --frozen-lockfile > $O/pnpm-install.log 2>&1; echo "pnpm install rc=$?"
  pnpm --filter vite-task-tools rebuild --pending >> $O/pnpm-install.log 2>&1; echo "rebuild rc=$?"
  cargo test $pk --no-fail-fast -- --ignored > $O/tests-ignored.log 2>&1; echo "ignored rc=$?"
  cargo test -p vt_materialized_artifact --no-fail-fast > $O/tests-vma.log 2>&1; echo "vt_materialized_artifact rc=$?"
  for f in $O/tests-*.log; do echo "## $f"; grep -E '^test result:|Running ' $f | awk '/Running/{r=$2} /^test result/{print r": "$0}' | grep -v ' 0 passed; 0 failed; [0-9]* ignored'; grep -E '^test .* FAILED$' $f; done
  ;;
step2)
  envsh 24
  W=$T/tmp/step2; mkdir -p $W; cd $W
  gcc -O2 -pthread -o b6 $E/step2/B6-freed-altstack.c; gcc -O2 -pthread -o b6b $E/step2/B6b-freed-altstack-trap.c
  gcc -O2 -o landlock-abi $E/step2/landlock-abi.c; gcc -O2 -o landlock-exec $E/step2/B5-landlock-exec.c 2>/dev/null || echo "(no linux/landlock.h)"
  for b in b6 b6b; do echo "### $b"; echo "untracked: $(./$b 2>&1 | tr '\n' ' ')"
    for m in main new1 new2; do for i in 1 2 3; do echo "$m run $i: $(fspy-cli-$m -o /dev/null $W/$b 2>&1 | tr '\n' ' ')"; done; done; done
  echo "### B4 traced observer"; echo "-- untracked"; /bin/sh $E/step2/observe.sh
  for m in main new1 new2; do echo "-- $m"; fspy-cli-$m -o /dev/null /bin/sh $E/step2/observe.sh 2>&1 | grep -v '^fspy: '; done
  echo "### B4 untracked observer"
  for m in main new1 new2; do $T/bin/fspy-cli-$m -o /dev/null /usr/bin/sleep 3 >/dev/null 2>&1 & c=$!; sleep 0.7; t=$(pgrep -P $c | head -1)
    echo "$m: exe=$(readlink /proc/$t/exe) comm=$(cat /proc/$t/comm) cmdline=$(tr '\0' ' ' < /proc/$t/cmdline)"; wait $c; done
  echo "### process.title -> cmdline (PR_SET_MM_MAP evidence)"; echo "untracked: $(node $E/step2/title.mjs 2>&1)"
  for m in main new1 new2; do echo "$m: $(fspy-cli-$m -o /dev/null $(command -v node) $E/step2/title.mjs 2>&1 | grep -v '^fspy: ' | tr '\n' ' ')"; done
  echo "### ps-list 9"; D=$T/tmp/pslist; mkdir -p $D; cd $D; echo '{"name":"p","private":true,"type":"module"}' > package.json
  npm install -q --no-audit --no-fund ps-list@9 >/dev/null 2>&1; cp $E/step2/find.mjs .
  echo "untracked: $(node find.mjs 2>&1)"; for m in main new1 new2; do echo "$m: $(fspy-cli-$m -o /dev/null $(command -v node) $D/find.mjs 2>&1 | grep -v '^fspy: ' | tr '\n' ' ')"; done
  cd $W; echo "### strace prctl (NEW2)"
  strace -f -qq -e trace=prctl -e signal=none $T/bin/fspy-cli-new2 -o /dev/null /usr/bin/true 2>&1 | grep -E 'PR_SET_MM|PR_SET_NAME, "true"'
  echo "### D6 noexec TMPDIR"; sudo mkdir -p /mnt/r2noexec; sudo mount -t tmpfs -o noexec,nosuid,nodev,size=64m,mode=1777 tmpfs /mnt/r2noexec
  for m in main new1 new2; do out=$(TMPDIR=/mnt/r2noexec timeout 60 $T/bin/fspy-cli-$m -o $W/d6-$m.csv /bin/echo hello 2>&1); echo "$m: rc=$? $(echo "$out" | tr '\n' ' ' | cut -c1-300)"; done
  echo "### K1 Landlock"; ./landlock-abi
  if [ -x ./landlock-exec ]; then D=/usr:/lib:/etc; [ -e /lib64 ] && D=$D:/lib64
    echo "untracked: $(./landlock-exec $D -- /usr/bin/echo hello 2>&1 | tr '\n' ' ')"
    for m in main new1 new2; do echo "$m: $(timeout 60 $T/bin/fspy-cli-$m -o /dev/null $W/landlock-exec $D -- /usr/bin/echo hello 2>&1 | tr '\n' ' ' | cut -c1-300)"; done; fi
  ;;
gateb)
  envsh 24
  export PATH=$T/tools/shims-v24:$PATH GATEB_CHROMIUM=$(ls -d $HOME/.cache/ms-playwright/chromium-*/chrome-linux*/chrome 2>/dev/null | head -1)
  mkdir -p $T/tmp/gateB
  PYBIN=$PY TMPDIR=$T/tmp/gateB $PY -I $E/probes/lib/driver.py --bin-dir $T/bin --work $T/tmp/gateB/work --modes untracked,main,new1,new2 \
    --out $O/gateB --repeat-failing 3 > $O/gateb-driver.log 2>&1; echo "gateb rc=$?"
  tail -40 $O/gateB/summary-table.md 2>/dev/null | head -5
  ;;
esac
echo "== stage $stage end $(date -u +%FT%TZ)"
