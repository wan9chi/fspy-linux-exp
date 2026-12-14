#ifndef _GNU_SOURCE
#define _GNU_SOURCE
#endif
/* strerrorname_np for libcs without it (musl): the names the repros print. Force-included with -include. */
#include <errno.h>
#include <string.h>
static inline const char *gateb_errname(int e) {
  switch (e) { case 0: return "0"; case EPERM: return "EPERM"; case ENOENT: return "ENOENT"; case EINTR: return "EINTR";
  case EACCES: return "EACCES"; case EFAULT: return "EFAULT"; case EINVAL: return "EINVAL"; case ENOSYS: return "ENOSYS";
  case ELOOP: return "ELOOP"; case ENOEXEC: return "ENOEXEC"; case EBADF: return "EBADF"; case ENOTDIR: return "ENOTDIR";
  case E2BIG: return "E2BIG"; case ESRCH: return "ESRCH"; case EBUSY: return "EBUSY"; case ENOMEM: return "ENOMEM";
  default: return strerror(e); }
}
#if !defined(__GLIBC__)
#define strerrorname_np gateb_errname
#endif
#include <signal.h>
#ifndef SYS_SECCOMP
#define SYS_SECCOMP 1 /* glibc < 2.41 lacks it in <signal.h> */
#endif
