# E2 — Rocky Linux 8.10 (kernel 4.18, glibc 2.28), lima VM `r2-rocky8`, aarch64

Agent: envs-vm, 2026-12-12. lima vz on the Mac (Apple M4 Pro), 4 vCPU, 6 GiB RAM, 50 GiB disk, **no host mounts**
(`mounts: []`, `/Users` absent inside, checked). SELinux **Enforcing** (stock). Access from the Mac:
`ssh -F ~/.lima/r2-rocky8/ssh.config lima-r2-rocky8` (helper: `round2/envs-vm/v rocky8 '<cmd>'`).

## Read this first: the kernel is Rocky's 4.18 source rebuilt with 4 KiB pages
Rocky/RHEL 8's aarch64 kernel is built with `CONFIG_ARM64_64K_PAGES=y` (checked in
`kernel-core-4.18.0-553.197.1.el8_10.aarch64.rpm`); Apple Silicon has no 64 KiB granule, so the stock image cannot
boot under vz (tried: no output for 8 min, lima gave up; lima's own template warns "EL8-based distros are known not to
work on M1"; Red Hat Bugzilla 2001569: RHEL 8 keeps 64K pages for KABI). So E2 is:
- **Userspace:** the official image `https://dl.rockylinux.org/pub/rocky/8.10/images/aarch64/Rocky-8-GenericCloud-Base-8.10-20240528.0.aarch64.qcow2`
  (`sha256:946b5b9845aa5e3ed98f1bc6ee9873201712a2aef01b87731aed16857e0ca13f`, lima's `template:_images/rocky-8`
  entry), then `dnf update` (kernel excluded) → glibc 2.28-251.el8_10.55, systemd 239-82.el8_10.21.
- **Kernel:** `kernel-4.18.0-553.197.1.el8.r2_4k.aarch64`, built from the newest Rocky 8 SRPM
  `kernel-4.18.0-553.197.1.el8_10.src.rpm` (dl.rockylinux.org BaseOS source) with `rpmbuild --target aarch64 --with baseonly
  --define 'buildid .r2_4k'`; the only config change is `CONFIG_ARM64_4K_PAGES=y` (64K off), normalised with
  `make olddefconfig` (→ `CONFIG_ARM64_VA_BITS=48`, `CONFIG_PGTABLE_LEVELS=4`). Built in a chroot of the image itself
  (in r2-u2204, ~14 min). Scripts: `scripts/rk-1-prep.sh` … `rk-6b.sh`.
- **Boot:** lima vz direct kernel boot (uncompressed `Image` + the image's dracut initramfs, cmdline
  `root=UUID=7e5fd6ec-c88e-4d28-ba9a-0ed876f88d0c ro no_timer_check net.ifnames=0 console=hvc0`), because vz's EFI →
  Rocky 8 shim/GRUB printed nothing even with the 4K kernel, while the same disk boots through EFI/GRUB under qemu
  TCG. lima yaml: `scripts/r2-rocky8-direct.yaml`; artifacts on the Mac in `round2/envs-vm/images/`:
  `rocky8-r2_4k.qcow2` (sha256 `7b50b0ab886abdd6a10a14be736363d2978e8a704e0d54b93ef1315b9dfbf219`),
  `Image-4.18.0-553.197.1.el8.r2_4k` (`e68bca870741c3e9dd015ad714e146f447d1d71d47e184e951e3d4c37b9ee9e3`),
  `initramfs-4.18.0-553.197.1.el8.r2_4k.img` (`1e7cf72f3dfc7cf6e5325e81dc8a2d44635fec03aef85cffdcea689dc075f7fb`).
  The image is private (contains the private TLS-interception CA in the trust store): never upload it.
- `/etc/dnf/dnf.conf` has `exclude=kernel kernel-core kernel-modules kernel-modules-extra` so `dnf update` never
  installs a 64K kernel. The image was SELinux-relabelled (`setfiles`) after the chroot work.

**Genuine 64K kernel cross-check (E2-64K):** the unmodified image with its own `4.18.0-553.el8_10` 64K kernel boots
under qemu TCG inside r2-u2204 (`-cpu max`, `~/r2/tcg64k/boot.sh`, ssh `~/r2/tcg64k/ssh.sh` from r2-u2204). Too slow
for real cases, used for the smoke/B4/B6/test runs in `E2-step1-2.md`. Powered off at the end (it takes 2.5 GiB of r2-u2204's 6 GiB); restart with `setsid nohup ~/r2/tcg64k/boot.sh &` in r2-u2204, login after ~2 min. Test pack in the guest: `~/r2/tcgpack`, test tree at `$VM_HOME/r2`, Node 24 at `~/r2/node24`, strace installed.

## Facts (`scripts/envinfo.sh`)
```
$ uname -a
Linux lima-r2-rocky8 4.18.0-553.197.1.el8.r2_4k.aarch64 #1 SMP Sat Dec 12 17:11:00 UTC 2026 aarch64 aarch64 aarch64 GNU/Linux

$ cat /etc/os-release
NAME="Rocky Linux"
VERSION="8.10 (Green Obsidian)"
ID="rocky"
ID_LIKE="rhel centos fedora"
VERSION_ID="8.10"
PLATFORM_ID="platform:el8"
PRETTY_NAME="Rocky Linux 8.10 (Green Obsidian)"
ANSI_COLOR="0;32"
LOGO="fedora-logo-icon"
CPE_NAME="cpe:/o:rocky:rocky:8:GA"
HOME_URL="https://rockylinux.org/"
BUG_REPORT_URL="https://bugs.rockylinux.org/"
SUPPORT_END="2029-05-31"
ROCKY_SUPPORT_PRODUCT="Rocky-Linux-8"
ROCKY_SUPPORT_PRODUCT_VERSION="8.10"
REDHAT_SUPPORT_PRODUCT="Rocky Linux"
REDHAT_SUPPORT_PRODUCT_VERSION="8.10"

$ ldd --version | head -1
ldd (GNU libc) 2.28

$ grep Seccomp /proc/self/status
Seccomp:	0

$ grep -E 'CONFIG_(CHECKPOINT_RESTORE|SECCOMP|SECCOMP_FILTER|SECURITY_LANDLOCK|USER_NS|ARM64_(4K|16K|64K)_PAGES)=' /boot/config-4.18.0-553.197.1.el8.r2_4k.aarch64
CONFIG_USER_NS=y
CONFIG_CHECKPOINT_RESTORE=y
CONFIG_SECCOMP_FILTER=y
CONFIG_ARM64_4K_PAGES=y
# CONFIG_ARM64_16K_PAGES is not set
# CONFIG_ARM64_64K_PAGES is not set
CONFIG_SECCOMP=y

$ getconf PAGESIZE
4096

$ cat /sys/kernel/security/lsm
capability,yama,selinux,bpf

$ getenforce
Enforcing

$ sysctl (userns, ptrace)
user.max_user_namespaces = 23391
kernel.unprivileged_userns_clone = sysctl: cannot stat /proc/sys/kernel/unprivileged_userns_clone: No such file or directory
kernel.apparmor_restrict_unprivileged_userns = sysctl: cannot stat /proc/sys/kernel/apparmor_restrict_unprivileged_userns: No such file or directory
kernel.yama.ptrace_scope = 0
kernel.unprivileged_bpf_disabled = 1
vm.mmap_min_addr = 4096

$ unshare -Ur true
ok

$ findmnt -no FSTYPE,OPTIONS /tmp; findmnt -no FSTYPE,OPTIONS /
(/tmp is on /)
xfs    rw,relatime,seclabel,attr2,inode64,logbufs=8,logbsize=32k,noquota

$ nproc; free -m | head -2
4
              total        used        free      shared  buff/cache   available
Mem:           5908         468         864          16        4575        5232

$ lscpu | grep -E 'Model name|Flags'
Flags:               fp asimd evtstrm aes pmull sha1 sha2 crc32 atomics fphp asimdhp cpuid asimdrdm jscvt fcma lrcpc dcpop sha3 asimddp sha512 asimdfhm dit uscat ilrcpc flagm sb dcpodp sve2 flagm2 frint svei8mm svebf16 i8mm bf16
```

Landlock: not built (`CONFIG_SECURITY_LANDLOCK` absent, LSMs `capability,yama,selinux,bpf`;
`landlock_create_ruleset` → ENOSYS). `kernel.yama.ptrace_scope = 0`. No userns restriction sysctls; `unshare -Ur` works.

## Syscall probe (`syscall-probe.c`)
```
openat2("/")                           ok (rc=3)
faccessat2("/", F_OK, 0)               ok (rc=0)
clone3(NULL, 0)                        ENOSYS (errno 38 Function not implemented)
statx("/")                             ok (rc=0)
pidfd_open(self)                       ENOSYS (errno 38 Function not implemented)
close_range(1000000..1000010)          ok (rc=0)
prctl(PR_SET_MM, PR_SET_MM_MAP_SIZE)   ok (rc=0) (size 104; EINVAL = no CONFIG_CHECKPOINT_RESTORE)
prctl(PR_SET_MM_MAP, own values)       ok (rc=0)
prctl(PR_GET_SECCOMP)                  ok (rc=0)
seccomp(GET_ACTION_AVAIL, RET_TRAP)    ok (rc=0)
```
**RHEL backports:** openat2, faccessat2, close_range and statx are implemented on this 4.18; **clone3 and pidfd_open
return ENOSYS.** The genuine 64K `4.18.0-553.el8_10` (2024 GA kernel, under TCG) gives the identical table
(`E2-64k-probe.txt`). So on E2 fspy's openat2/faccessat2 ENOSYS
fallbacks are *not* exercised; its clone3 path is (clone3 → ENOSYS, glibc 2.28 doesn't use clone3 anyway).
`CONFIG_CHECKPOINT_RESTORE=y`: `PR_SET_MM_MAP_SIZE` = 104; unprivileged `PR_SET_MM_MAP` with own values succeeds.

## Installed (inside the VM)
- dnf: gcc/gcc-c++ 8.5.0, make, git 2.43.7, strace 5.18, python3 3.6.8 + python3-pyyaml, procps-ng, psmisc, time,
  util-linux, tar, xz, which, unzip, glibc-static (powertools), libstdc++-static; Chromium runtime libs (nss, atk,
  gtk3, mesa-libgbm, alsa-lib, libXScrnSaver, …); the kernel build deps from the chroot (rpm-build, *-devel).
- private TLS-interception CA in `/etc/pki/ca-trust/source/anchors/private-ca.pem` (+ `update-ca-trust`).
- rustup, `nightly-2026-08-02` with aarch64-unknown-linux-gnu/-musl, aarch64-unknown-none-softfloat, x86_64-unknown-none.
- Node v22.24.0, v24.24.0 (official tarballs, SHASUMS checked) — **both run on glibc 2.28**; harness2's
  setup-machine also installed v20.20.2 and v26.15.0 (both run), Bun 1.4.5 (runs), corepack shims, in `~/r2/tools`.
  corepack pnpm 11.24.0.
- `source ~/r2/env.sh [22|24]`: cargo, `TMPDIR=~/r2/tmp` (xfs), `NODE_EXTRA_CA_CERTS=/etc/pki/tls/certs/ca-bundle.crt`, PATH.
- Sources `~/r2/src/{new2,new1,main}` (git archive), targets `~/r2/target/<name>`; `~/r2/src/new2` has pnpm install
  + `vite-task-tools rebuild --pending`. harness2 at `~/r2/harness2` (EXP=~/r2), `~/r2/bin/BUILDS.txt`.
- Playwright: Chromium 1243 (full and headless shell) runs (`--dump-dom` ok); **Firefox 1543 does not**
  (`libxul.so` needs `GLIBCXX_3.4.26` and `NSS_3.126`, newer than EL8's) → browser cases needing Firefox are ENV_FAIL here.

## fspy-cli builds (native on glibc 2.28)
| name | commit | path | sha256 |
|---|---|---|---|
| NEW2 | 03fbfbff01b0466cd7bffbfae65dc12c4fc78e9a | `~/r2/bin/fspy-cli-new2` | `8802478958085276ebcc8878a0397e46e42f1564314975bbd892b6ac8c37b57c` |
| NEW1 | e6699521c2086da746873920fa4ae76314a8cd18 | `~/r2/bin/fspy-cli-new1` | `53bc6027dce6df7d339225841f26c982d5e4ec2d87b3f1c4049229e762450658` |
| main | 1e28c75721325705e335429105bed172d667b0cb | `~/r2/bin/fspy-cli-main` | `0589f7e0fe96c602c894fd67e2bce10fd4fef62a5676d7a9ffe8adfdaceec466` |

15–30 s each. Smoke (`fspy-cli-<m> -o /dev/null /bin/cat /etc/hostname`) exits 0 in all three modes.
