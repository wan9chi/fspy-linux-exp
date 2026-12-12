/* usage: seccomp-wrap deny-mm PROG [ARGS...]
 * Sets NO_NEW_PRIVS, installs a filter that fails prctl(PR_SET_MM, ...) with EPERM (as a sandbox or a kernel
 * without CONFIG_CHECKPOINT_RESTORE would), then execs PROG. */
#include "common.h"
#include <linux/audit.h>
#include <linux/filter.h>
#include <linux/seccomp.h>
#include <stddef.h>
#include <sys/prctl.h>
#include <sys/syscall.h>
#ifndef PR_SET_MM
#define PR_SET_MM 35
#endif
int main(int argc, char **argv) {
  if (argc < 3 || strcmp(argv[1], "deny-mm")) { fprintf(stderr, "usage\n"); return 2; }
  struct sock_filter f[] = {
    BPF_STMT(BPF_LD | BPF_W | BPF_ABS, offsetof(struct seccomp_data, nr)),
    BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, __NR_prctl, 0, 3),
    BPF_STMT(BPF_LD | BPF_W | BPF_ABS, offsetof(struct seccomp_data, args[0])),
    BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, PR_SET_MM, 0, 1),
    BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_ERRNO | (EPERM & SECCOMP_RET_DATA)),
    BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_ALLOW),
  };
  struct sock_fprog prog = {sizeof f / sizeof f[0], f};
  if (prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0)) { perror("no_new_privs"); return 3; }
  if (syscall(SYS_seccomp, SECCOMP_SET_MODE_FILTER, 0, &prog)) { perror("seccomp"); return 3; }
  /* confirm the filter answers */
  long r = prctl(PR_SET_MM, 99, 0, 0, 0);
  fprintf(stderr, "seccomp-wrap: PR_SET_MM probe -> %ld %s\n", r, r < 0 ? errname(errno) : "");
  execv(argv[2], &argv[2]);
  perror("execv");
  return 4;
}
