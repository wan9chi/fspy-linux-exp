// Round 2 E2/E4 syscall probe: which syscalls the running kernel implements (RHEL kernels carry backports,
// so the version number is not proof). Every call goes through syscall(2) with the generic numbers,
// so glibc's own fallbacks are not involved. Build: gcc -O2 -o syscall-probe syscall-probe.c
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/prctl.h>
#include <sys/syscall.h>
#include <sys/wait.h>
#include <unistd.h>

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
#define SYS_statx 291 /* generic table (aarch64); x86-64 is 332 and glibc defines it */
#endif
#ifndef SYS_pidfd_open
#define SYS_pidfd_open 434
#endif
#ifndef SYS_close_range
#define SYS_close_range 436
#endif
#ifndef PR_SET_MM
#define PR_SET_MM 35
#endif
#ifndef PR_SET_MM_MAP
#define PR_SET_MM_MAP 14
#endif
#ifndef PR_SET_MM_MAP_SIZE
#define PR_SET_MM_MAP_SIZE 15
#endif

static void report(const char *name, long rc, int err, const char *note) {
  if (rc >= 0)
    printf("%-38s ok (rc=%ld)%s%s\n", name, rc, note ? " " : "", note ? note : "");
  else
    printf("%-38s %s (errno %d %s)%s%s\n", name, err == ENOSYS ? "ENOSYS" : "error", err, strerror(err),
           note ? " " : "", note ? note : "");
}

struct open_how_ { uint64_t flags, mode, resolve; };
struct clone_args_ {
  uint64_t flags, pidfd, child_tid, parent_tid, exit_signal, stack, stack_size, tls;
};
struct prctl_mm_map_ {
  uint64_t start_code, end_code, start_data, end_data, start_brk, brk, start_stack, arg_start, arg_end,
      env_start, env_end;
  uint64_t *auxv;
  uint32_t auxv_size, exe_fd;
};

int main(void) {
  long rc;

  struct open_how_ how = {.flags = O_RDONLY | O_DIRECTORY};
  rc = syscall(SYS_openat2, AT_FDCWD, "/", &how, sizeof how);
  report("openat2(\"/\")", rc, errno, NULL);
  if (rc >= 0) close((int)rc);

  rc = syscall(SYS_faccessat2, AT_FDCWD, "/", F_OK, 0);
  report("faccessat2(\"/\", F_OK, 0)", rc, errno, NULL);

  // Invalid size first: EINVAL means implemented, ENOSYS means absent. Then a real fork + wait.
  rc = syscall(SYS_clone3, NULL, 0);
  report("clone3(NULL, 0)", rc, errno, rc < 0 && errno == EINVAL ? "(EINVAL = implemented)" : NULL);
  if (!(rc < 0 && errno == ENOSYS)) {
    struct clone_args_ ca = {.exit_signal = SIGCHLD};
    rc = syscall(SYS_clone3, &ca, sizeof ca);
    if (rc == 0) syscall(SYS_exit_group, 7);
    int status = 0;
    char note[64] = "";
    if (rc > 0 && waitpid((pid_t)rc, &status, 0) == rc)
      snprintf(note, sizeof note, "(child exit %d)", WIFEXITED(status) ? WEXITSTATUS(status) : -1);
    report("clone3(fork-like)", rc, errno, note);
  }

  unsigned char stx[256];
  rc = syscall(SYS_statx, AT_FDCWD, "/", 0, 0x7ffU /* STATX_BASIC_STATS */, stx);
  report("statx(\"/\")", rc, errno, NULL);

  rc = syscall(SYS_pidfd_open, getpid(), 0);
  report("pidfd_open(self)", rc, errno, NULL);
  if (rc >= 0) close((int)rc);

  rc = syscall(SYS_close_range, 1000000U, 1000010U, 0U);
  report("close_range(1000000..1000010)", rc, errno, NULL);

  unsigned int sz = 0;
  rc = prctl(PR_SET_MM, PR_SET_MM_MAP_SIZE, (unsigned long)&sz, 0, 0);
  char note[64];
  snprintf(note, sizeof note, "(size %u; EINVAL = no CONFIG_CHECKPOINT_RESTORE)", sz);
  report("prctl(PR_SET_MM, PR_SET_MM_MAP_SIZE)", rc, errno, note);

  // PR_SET_MM_MAP with this process's own current values, unprivileged, exe_fd = -1 (what the launcher does,
  // minus the new values): shows whether the kernel lets an unprivileged process publish a map at all.
  FILE *f = fopen("/proc/self/stat", "r");
  char buf[4096];
  size_t n = f ? fread(buf, 1, sizeof buf - 1, f) : 0;
  if (f) fclose(f);
  buf[n] = 0;
  char *p = strrchr(buf, ')');
  unsigned long long field[64] = {0};
  if (p) {
    p += 2;  // field 3 starts here
    for (int i = 3; i < 64 && *p; i++) {
      if (i == 3) { p += 2; continue; }  // state (a char)
      field[i] = strtoull(p, &p, 10);
      while (*p == ' ') p++;
    }
  }
  struct prctl_mm_map_ m = {
      .start_code = field[26], .end_code = field[27], .start_stack = field[28], .start_data = field[45],
      .end_data = field[46], .start_brk = field[47], .brk = (uint64_t)syscall(SYS_brk, 0),
      .arg_start = field[48], .arg_end = field[49], .env_start = field[50], .env_end = field[51],
      .auxv = NULL, .auxv_size = 0, .exe_fd = (uint32_t)-1,
  };
  rc = prctl(PR_SET_MM, PR_SET_MM_MAP, (unsigned long)&m, sizeof m, 0);
  report("prctl(PR_SET_MM_MAP, own values)", rc, errno, NULL);

  rc = prctl(PR_GET_SECCOMP, 0, 0, 0, 0);
  report("prctl(PR_GET_SECCOMP)", rc, errno, NULL);
  uint32_t act = 0x00030000U; /* SECCOMP_RET_TRAP */
  rc = syscall(SYS_seccomp, 2 /* SECCOMP_GET_ACTION_AVAIL */, 0, &act);
  report("seccomp(GET_ACTION_AVAIL, RET_TRAP)", rc, errno, NULL);
  return 0;
}
