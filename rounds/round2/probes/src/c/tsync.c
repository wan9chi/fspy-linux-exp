/* Install an allow-all filter with and without SECCOMP_FILTER_FLAG_TSYNC; also the NULL-filter TSYNC probe.
 * (From Gate A A9's tsync.c, with a portable errno name.) */
#include "common.h"
#include <linux/filter.h>
#include <linux/seccomp.h>
#include <sys/prctl.h>
#include <sys/syscall.h>
static long sc(unsigned flags, void *prog) { return syscall(SYS_seccomp, SECCOMP_SET_MODE_FILTER, flags, prog); }
static void show(const char *what, long r) { printf("%s = %ld %s\n", what, r, r < 0 ? errname(errno) : ""); }
int main(void) {
  struct sock_filter f[] = {BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_ALLOW)};
  struct sock_fprog prog = {1, f};
  prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0);
  show("probe TSYNC, NULL filter", sc(SECCOMP_FILTER_FLAG_TSYNC, NULL));
  show("install TSYNC", sc(SECCOMP_FILTER_FLAG_TSYNC, &prog));
  show("install no flags", sc(0, &prog));
  int fd = open("/etc/hostname", O_RDONLY); printf("open after filters: %s\n", fd >= 0 ? "ok" : errname(errno));
  return 0;
}
