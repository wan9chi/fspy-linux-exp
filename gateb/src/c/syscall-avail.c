/* Which of openat2, faccessat2, clone3, statx return ENOSYS on this kernel (E2/E4 record). */
#include "common.h"
#include <sys/syscall.h>
#ifndef SYS_openat2
#define SYS_openat2 437
#endif
#ifndef SYS_faccessat2
#define SYS_faccessat2 439
#endif
#ifndef SYS_clone3
#define SYS_clone3 435
#endif
#ifndef SYS_statx
#define SYS_statx 291
#endif
int main(void) {
  struct { unsigned long long f, m, r; } h = {O_RDONLY, 0, 0};
  long r; errno = 0;
  r = syscall(SYS_openat2, AT_FDCWD, "/", &h, sizeof h); printf("openat2 %s\n", r >= 0 ? "OK" : errname(errno));
  r = syscall(SYS_faccessat2, AT_FDCWD, "/", R_OK, 0); printf("faccessat2 %s\n", r >= 0 ? "OK" : errname(errno));
  r = syscall(SYS_clone3, NULL, 0); printf("clone3 %s\n", errno == ENOSYS ? "ENOSYS" : "present");
  char sx[256]; r = syscall(SYS_statx, AT_FDCWD, "/", 0, 0x7ff, sx); printf("statx %s\n", r >= 0 ? "OK" : errname(errno));
  return 0;
}
