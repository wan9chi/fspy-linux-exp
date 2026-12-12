#!/bin/bash
# kvm-run.sh GUEST STAGES...  -- (Actions ubuntu-24.04 runner) boot a stock cloud image under qemu-kvm with cloud-init,
# copy envs/ in, run guest.sh for each stage, copy ~/out back to ./out-GUEST. GUEST: rocky8 | u2204.
set -u
G=$1; shift
H=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
case $G in
  rocky8) URL=https://dl.rockylinux.org/pub/rocky/8.10/images/x86_64/Rocky-8-GenericCloud-Base-8.10-20240528.0.x86_64.qcow2
          SHA=e56066c58606191e96184de9a9183a3af33c59bcbd8740d8b10ca054a7a89c14;;
  u2204)  URL=https://cloud-images.ubuntu.com/releases/jammy/release-20261109/ubuntu-22.04-server-cloudimg-amd64.img
          SHA=77d19e53656f87c95f1f6c6be59c789083b3f77fa08f9d88011ee04085c61f87;;
  *) echo "unknown guest $G"; exit 2;;
esac
OUT=$PWD/out-$G; mkdir -p $OUT
# work dir on the larger disk
W=/mnt/kvm; sudo mkdir -p $W 2>/dev/null && sudo chown "$(id -u)" $W || W=$HOME/kvm
[ "$(df --output=avail -B1G $W | tail -1)" -lt 40 ] && W=$HOME/kvm
mkdir -p $W; cd $W; df -h $W | tee $OUT/host-disk.txt
ls -l /dev/kvm | tee $OUT/host-kvm.txt || { echo "NO /dev/kvm" | tee -a $OUT/host-kvm.txt; exit 3; }
echo 'KERNEL=="kvm", GROUP="kvm", MODE="0666", OPTIONS+="static_node=kvm"' | sudo tee /etc/udev/rules.d/99-kvm4all.rules >/dev/null
sudo udevadm control --reload-rules && sudo udevadm trigger --name-match=kvm
sudo DEBIAN_FRONTEND=noninteractive apt-get update -qq >/dev/null; sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq qemu-system-x86 qemu-utils cloud-image-utils >/dev/null
qemu-system-x86_64 --version | head -1 | tee $OUT/host-qemu.txt; uname -a >> $OUT/host-qemu.txt; grep -m1 'model name' /proc/cpuinfo >> $OUT/host-qemu.txt
curl -sSfL -o base.img "$URL"; echo "$SHA  base.img" | sha256sum -c - | tee $OUT/image-sha256.txt || exit 4
echo "$URL sha256:$SHA" >> $OUT/image-sha256.txt
qemu-img create -q -f qcow2 -F qcow2 -b base.img disk.qcow2 60G
ssh-keygen -q -t ed25519 -N '' -f key
cat > user-data <<UD
#cloud-config
users:
  - name: r2
    sudo: ALL=(ALL) NOPASSWD:ALL
    shell: /bin/bash
    ssh_authorized_keys:
      - $(cat key.pub)
UD
printf 'instance-id: r2-%s\nlocal-hostname: r2-%s\n' $G $G > meta-data
cloud-localds seed.img user-data meta-data
MEM=$(( $(awk '/MemTotal/{print $2}' /proc/meminfo) / 1024 - 3072 ))
qemu-system-x86_64 -enable-kvm -cpu host -smp "$(nproc)" -m $MEM -machine q35 \
  -drive if=virtio,format=qcow2,file=disk.qcow2 -drive if=virtio,format=raw,file=seed.img \
  -netdev user,id=n0,hostfwd=tcp:127.0.0.1:2222-:22 -device virtio-net-pci,netdev=n0 \
  -display none -serial file:$OUT/serial.log -daemonize -pidfile qemu.pid
S="ssh -q -i $W/key -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o ConnectTimeout=10 -o ServerAliveInterval=30 -p 2222 r2@127.0.0.1"
for i in $(seq 120); do $S true 2>/dev/null && break; sleep 5; done
$S 'uname -a; cat /etc/os-release | head -2' | tee $OUT/guest-boot.txt || { echo "guest did not come up"; tail -50 $OUT/serial.log; exit 5; }
tar -C "$H/.." -cf - envs | $S 'tar -xf - -C ~'
rc_all=0
for st in "$@"; do
  name=${st%%:*}; to=${st#*:}; [ "$to" = "$st" ] && to=60
  echo "::group::$G $name (timeout ${to} min)"
  timeout $((to * 60)) $S "bash ~/envs/guest.sh $name"; rc=$?
  echo "::endgroup::"; echo "$G stage $name rc=$rc" | tee -a $OUT/stages.txt
  [ $rc = 0 ] || rc_all=$rc
  $S 'tar -C ~ -czf - out' | tar -xzf - -C $OUT --strip-components=1 2>/dev/null
  case $name in setup|build) [ $rc = 0 ] || { echo "$G: $name failed; skipping the remaining stages"; break; };; esac
done
exit 0
