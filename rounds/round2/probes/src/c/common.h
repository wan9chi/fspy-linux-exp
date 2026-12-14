/* Shared helpers for the Gate B probes. glibc and musl. */
#ifndef GATEB_COMMON_H
#define GATEB_COMMON_H
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

static inline const char *errname(int e) {
  switch (e) {
  case 0: return "OK";
  case ENOENT: return "ENOENT"; case EACCES: return "EACCES"; case EPERM: return "EPERM";
  case EINVAL: return "EINVAL"; case ENOSYS: return "ENOSYS"; case ESRCH: return "ESRCH";
  case ELOOP: return "ELOOP"; case ENOEXEC: return "ENOEXEC"; case ENOTDIR: return "ENOTDIR";
  case EFAULT: return "EFAULT"; case ENAMETOOLONG: return "ENAMETOOLONG"; case EBUSY: return "EBUSY";
  case EEXIST: return "EEXIST"; case ENOMEM: return "ENOMEM"; case EBADF: return "EBADF";
  default: { static char b[32]; snprintf(b, sizeof b, "E%d", e); return b; }
  }
}

static inline uint64_t now_ns(void) {
  struct timespec ts; clock_gettime(CLOCK_MONOTONIC, &ts);
  return (uint64_t)ts.tv_sec * 1000000000ull + (uint64_t)ts.tv_nsec;
}

/* Number of lines in /proc/<pid>/maps ("self" for pid 0). */
static inline int maps_lines(pid_t pid) {
  char p[64];
  if (pid) snprintf(p, sizeof p, "/proc/%d/maps", (int)pid); else snprintf(p, sizeof p, "/proc/self/maps");
  int fd = open(p, O_RDONLY | O_CLOEXEC);
  if (fd < 0) return -1;
  static char buf[65536];
  int n = 0; ssize_t r;
  while ((r = read(fd, buf, sizeof buf)) > 0)
    for (ssize_t i = 0; i < r; i++) n += buf[i] == '\n';
  close(fd);
  return n;
}

/* Waits until `path` exists; 0 on success, -1 after `secs`. Polling here is synchronisation, not a pass rule. */
static inline int wait_file(const char *path, int secs) {
  for (long i = 0; i < (long)secs * 200; i++) {
    if (access(path, F_OK) == 0) return 0;
    struct timespec ts = {0, 5000000}; nanosleep(&ts, NULL);
  }
  return -1;
}

static inline void write_file(const char *path, const char *s) {
  int fd = open(path, O_WRONLY | O_CREAT | O_TRUNC | O_CLOEXEC, 0644);
  if (fd < 0) { perror(path); exit(90); }
  size_t n = strlen(s);
  if (write(fd, s, n) != (ssize_t)n) { perror("write"); exit(90); }
  close(fd);
}
#endif
