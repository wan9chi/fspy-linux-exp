# E4 — Ubuntu 22.04 on its GA 5.15 kernel (lima VM `r2-u2204`, aarch64)

Agent: envs-vm. Created 2026-12-12 ~16:46Z on the Mac (Apple M4 Pro), lima vz, 4 vCPU, 6 GiB RAM, 50 GiB disk,
**no host mounts** (`mounts: []`; `/Users` absent inside, checked). Access from the Mac:
`ssh -F ~/.lima/r2-u2204/ssh.config lima-r2-u2204` (helper: `round2/envs-vm/v u2204 '<cmd>'`).

## Image
- lima yaml: `round2/envs-vm/r2-u2204.yaml` (images entry copied from lima's `template:_images/ubuntu-22.04`)
- `https://cloud-images.ubuntu.com/releases/jammy/release-20261109/ubuntu-22.04-server-cloudimg-arm64.img`
  `sha256:e429865ad84a083a84fdbd51bf6fd6e4174bbb1610ba0d72ca01014c656d45bc` (`/etc/cloud/build.info`: serial 20261109)
- Kernel: the image boots the **GA 5.15** kernel (`linux-virtual` 5.15.0.203.175 → `linux-image-5.15.0-203-generic`
  5.15.0-203.213). No HWE kernel installed, nothing changed.

## Facts
```
$ uname -a
Linux lima-r2-u2204 5.15.0-203-generic #213-Ubuntu SMP Fri Oct 23 13:20:09 UTC 2026 aarch64 aarch64 aarch64 GNU/Linux

$ cat /etc/os-release
PRETTY_NAME="Ubuntu 22.04.5 LTS"
NAME="Ubuntu"
VERSION_ID="22.04"
VERSION="22.04.5 LTS (Jammy Jellyfish)"
VERSION_CODENAME=jammy
ID=ubuntu
ID_LIKE=debian
HOME_URL="https://www.ubuntu.com/"
SUPPORT_URL="https://help.ubuntu.com/"
BUG_REPORT_URL="https://bugs.launchpad.net/ubuntu/"
PRIVACY_POLICY_URL="https://www.ubuntu.com/legal/terms-and-policies/privacy-policy"
UBUNTU_CODENAME=jammy

$ ldd --version | head -1
ldd (Ubuntu GLIBC 2.35-0ubuntu3.15) 2.35

$ grep Seccomp /proc/self/status
Seccomp:	0
Seccomp_filters:	0

$ grep -E 'CONFIG_(CHECKPOINT_RESTORE|SECCOMP|SECCOMP_FILTER|SECURITY_LANDLOCK|USER_NS|ARM64_(4K|16K|64K)_PAGES)=' /boot/config-5.15.0-203-generic
CONFIG_USER_NS=y
CONFIG_CHECKPOINT_RESTORE=y
CONFIG_ARM64_4K_PAGES=y
# CONFIG_ARM64_16K_PAGES is not set
# CONFIG_ARM64_64K_PAGES is not set
CONFIG_SECCOMP=y
CONFIG_SECCOMP_FILTER=y
CONFIG_SECURITY_LANDLOCK=y

$ getconf PAGESIZE
4096

$ cat /sys/kernel/security/lsm
lockdown,capability,landlock,yama,apparmor

$ getenforce
$VM_HOME/r2/envinfo.sh: line 13: getenforce: command not found

$ sysctl (userns, ptrace)
user.max_user_namespaces = 23390
kernel.unprivileged_userns_clone = 1
kernel.apparmor_restrict_unprivileged_userns = sysctl: cannot stat /proc/sys/kernel/apparmor_restrict_unprivileged_userns: No such file or directory
kernel.yama.ptrace_scope = 1
kernel.unprivileged_bpf_disabled = 2
vm.mmap_min_addr = 32768

$ unshare -Ur true
ok

$ findmnt -no FSTYPE,OPTIONS /tmp; findmnt -no FSTYPE,OPTIONS /
(/tmp is on /)
ext4   rw,relatime,discard,errors=remount-ro

$ nproc; free -m | head -2
4
               total        used        free      shared  buff/cache   available
Mem:            5920         633         602           0        4685        5088

$ lscpu | grep -E 'Model name|Flags'
Flags:                                   fp asimd evtstrm aes pmull sha1 sha2 crc32 atomics fphp asimdhp cpuid asimdrdm jscvt fcma lrcpc dcpop sha3 asimddp sha512 asimdfhm dit uscat ilrcpc flagm sb paca pacg dcpodp sve2 flagm2 frint svei8mm svebf16 i8mm bf16 bti afp rpres
```

AppArmor's `apparmor_restrict_unprivileged_userns` sysctl doesn't exist on this kernel; unprivileged userns works.
CPU flags as the guest sees them (Apple M4 Pro under vz) include `sve2`.

## Syscall probe (`syscall-probe.c`, raw `syscall()` numbers)
```
openat2("/")                           ok (rc=3)
faccessat2("/", F_OK, 0)               ok (rc=0)
clone3(NULL, 0)                        error (errno 22 Invalid argument) (EINVAL = implemented)
clone3(fork-like)                      ok (rc=10550) (child exit 7)
statx("/")                             ok (rc=0)
pidfd_open(self)                       ok (rc=3)
close_range(1000000..1000010)          ok (rc=0)
prctl(PR_SET_MM, PR_SET_MM_MAP_SIZE)   ok (rc=0) (size 104; EINVAL = no CONFIG_CHECKPOINT_RESTORE)
prctl(PR_SET_MM_MAP, own values)       ok (rc=0)
prctl(PR_GET_SECCOMP)                  ok (rc=0)
seccomp(GET_ACTION_AVAIL, RET_TRAP)    ok (rc=0)
```
Nothing returns ENOSYS. `CONFIG_CHECKPOINT_RESTORE=y`: `PR_SET_MM_MAP_SIZE` = 104, and an unprivileged
`PR_SET_MM_MAP` with the process's own values succeeds. Reference on `rwo` (7.0.0-48-generic): identical, see
`rwo-probe.txt`.

## Installed (inside the VM)
- apt: build-essential (gcc 11.4.0), git 2.34.1, strace 5.16, python3 3.10.12, procps, psmisc, curl, xz-utils,
  pkg-config, libssl-dev; also qemu-utils, rpm2cpio, cpio (used to build E2's kernel, see E2-env.md).
- private TLS-interception CA in `/usr/local/share/ca-certificates/private-ca.crt` (+ `update-ca-certificates`).
- rustup 1.29.3, `nightly-2026-08-02` (rustc 1.99.0-nightly 73dc9167f 2026-08-01) with targets
  aarch64-unknown-linux-gnu, aarch64-unknown-linux-musl, aarch64-unknown-none-softfloat, x86_64-unknown-none.
- Node v22.24.0 and v24.24.0 (official linux-arm64 tarballs, SHASUMS256 checked) in `~/r2/tools/node-v{22,24}`;
  corepack pnpm 11.24.0.
- `source ~/r2/env.sh [22|24]` sets cargo, `TMPDIR=~/r2/tmp` (ext4), `NODE_EXTRA_CA_CERTS=/etc/ssl/certs/ca-certificates.crt`
  and PATH (Node + `~/r2/bin`).
- Sources (git archive): `~/r2/src/{new2,new1,main}`; target dirs `~/r2/target/<name>`; `~/r2/src/new2` has
  `pnpm install` + `vite-task-tools rebuild --pending` done (Playwright browsers in `~/.cache/ms-playwright`).

## fspy-cli builds (native, `cargo build --release -p fspy --example cli`)
| name | commit | path | sha256 |
|---|---|---|---|
| NEW2 | 03fbfbff01b0466cd7bffbfae65dc12c4fc78e9a | `~/r2/bin/fspy-cli-new2` | `df0528f2f97045ab26ff3721f6eb5e7d2d9dc240119bf89a45397b458c316ff9` |
| NEW1 | e6699521c2086da746873920fa4ae76314a8cd18 | `~/r2/bin/fspy-cli-new1` | `d0ef816a7eb380623dfc0207f9ac1f06963b4c3e74e86e3ed9033b470fdd0364` |
| main | 1e28c75721325705e335429105bed172d667b0cb | `~/r2/bin/fspy-cli-main` | `0b695f5383793367038ea99b37db35a1ee734513996555c4566e2009c24ee7b8` |

Each build took 15–25 s. Smoke: `fspy-cli-<m> -o /dev/null /bin/cat /etc/hostname` exits 0 in all three modes.
