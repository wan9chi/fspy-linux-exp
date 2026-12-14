// A program that installs its own SECCOMP_RET_TRAP filter and SIGSYS handler,
// the way Chromium/Firefox sandboxes do, then checks each path.
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <linux/audit.h>
#include <linux/filter.h>
#include <linux/seccomp.h>
#include <signal.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>
#include <sys/prctl.h>
#include <sys/syscall.h>
#include <ucontext.h>
#include <unistd.h>

#if defined(__aarch64__)
#define ARCH AUDIT_ARCH_AARCH64
#define SET_RET(uc, v) ((uc)->uc_mcontext.regs[0] = (v))
#elif defined(__x86_64__)
#define ARCH AUDIT_ARCH_X86_64
#define SET_RET(uc, v) ((uc)->uc_mcontext.gregs[REG_RAX] = (v))
#endif

static volatile int handled_nr = -1, handled_data = -1, kill_seen = 0;

static void on_sigsys(int sig, siginfo_t *si, void *ctx) {
  ucontext_t *uc = ctx;
  if (si->si_code != SYS_SECCOMP) { kill_seen = 1; return; }
  handled_nr = si->si_syscall;
  handled_data = si->si_errno;
  if (si->si_syscall == __NR_getppid) SET_RET(uc, 4242);      // emulate
  else if (si->si_syscall == __NR_openat) SET_RET(uc, -EACCES); // "broker" denies
}

int main(int argc, char **argv) {
  const char *mode = argc > 1 ? argv[1] : "all";
  struct sigaction sa = {0};
  sa.sa_sigaction = on_sigsys;
  sa.sa_flags = SA_SIGINFO | SA_NODEFER;
  sigaction(SIGSYS, &sa, NULL);

  if (!strcmp(mode, "kill") || !strcmp(mode, "all")) {
    kill(getpid(), SIGSYS);
    printf("kill(SIGSYS): handler %s\n", kill_seen ? "ran" : "DID NOT run");
  }
  struct sock_filter f[] = {
    BPF_STMT(BPF_LD | BPF_W | BPF_ABS, offsetof(struct seccomp_data, arch)),
    BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, ARCH, 1, 0),
    BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_ALLOW),
    BPF_STMT(BPF_LD | BPF_W | BPF_ABS, offsetof(struct seccomp_data, nr)),
    BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, __NR_getppid, 0, 1),
    BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_TRAP | 7),
    BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, __NR_openat, 0, 1),
    BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_TRAP | 9),
    BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_ALLOW),
  };
  struct sock_fprog prog = { sizeof f / sizeof f[0], f };
  if (prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0) || syscall(__NR_seccomp, SECCOMP_SET_MODE_FILTER, 0, &prog)) {
    perror("seccomp"); return 1;
  }
  if (!strcmp(mode, "getppid") || !strcmp(mode, "all")) {
    long r = syscall(__NR_getppid);
    printf("getppid trapped by own filter: ret=%ld handler_nr=%d data=%d\n", r, handled_nr, handled_data);
  }
  if (!strcmp(mode, "openat") || !strcmp(mode, "all")) {
    long r = syscall(__NR_openat, AT_FDCWD, "/etc/hostname", O_RDONLY);
    printf("openat trapped by own filter: ret=%ld handler_nr=%d data=%d\n", r, handled_nr, handled_data);
  }
  return 0;
}
