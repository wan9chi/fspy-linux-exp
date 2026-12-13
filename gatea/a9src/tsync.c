// A program installing its own seccomp filter: with SECCOMP_FILTER_FLAG_TSYNC, then per thread.
#include <errno.h>
#include <linux/filter.h>
#include <linux/seccomp.h>
#include <stdio.h>
#include <string.h>
#include <sys/prctl.h>
#include <sys/syscall.h>
#include <unistd.h>
int main(void) {
  prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0);
  struct sock_filter f[] = {BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_ALLOW)};
  struct sock_fprog prog = {1, f};
  long r = syscall(SYS_seccomp, SECCOMP_SET_MODE_FILTER, SECCOMP_FILTER_FLAG_TSYNC, &prog);
  printf("TSYNC filter: %ld %s\n", r, r ? strerror(errno) : "ok");
  r = syscall(SYS_seccomp, SECCOMP_SET_MODE_FILTER, 0, &prog);
  printf("per-thread filter: %ld %s\n", r, r ? strerror(errno) : "ok");
  printf("after: pid %s\n", getpid() > 0 ? "ok" : "bad");
  return 0;
}
