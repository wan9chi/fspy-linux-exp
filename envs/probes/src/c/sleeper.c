/* Identity target. usage: sleeper [-t TITLE] [-p] [-e] READY RELEASE
 * Writes READY (pid, comm, AT_EXECFN) once running, then waits for RELEASE (60 s cap) and exits 0.
 * -t: rewrite argv in place (setproctitle style) before READY.  -p: PR_SET_PTRACER_ANY (gdb under Yama 1).
 * -e: also write READY.env with the process's own environment (NUL separated). */
#include "common.h"
#include <sys/auxv.h>
#include <sys/prctl.h>
extern char **environ;

__attribute__((noinline)) void gateb_wait_here(const char *release) {
  if (wait_file(release, 60)) exit(3);
  __asm__ volatile("" ::: "memory");
}

int main(int argc, char **argv) {
  const char *title = NULL; int ptr = 0, env = 0, i = 1;
  for (; i < argc && argv[i][0] == '-' && argv[i][1]; i++) {
    if (!strcmp(argv[i], "-t")) title = argv[++i];
    else if (!strcmp(argv[i], "-p")) ptr = 1;
    else if (!strcmp(argv[i], "-e")) env = 1;
  }
  if (argc - i != 2) { fprintf(stderr, "usage\n"); return 2; }
  char ready[4096], release[4096];
  snprintf(ready, sizeof ready, "%s", argv[i]);
  snprintf(release, sizeof release, "%s", argv[i + 1]);
#ifdef PR_SET_PTRACER
  if (ptr) prctl(PR_SET_PTRACER, PR_SET_PTRACER_ANY, 0, 0, 0);
#endif
  if (env) {
    char p[4200]; snprintf(p, sizeof p, "%s.env", ready);
    int fd = open(p, O_WRONLY | O_CREAT | O_TRUNC, 0644);
    for (char **e = environ; *e; e++) { if (write(fd, *e, strlen(*e) + 1) < 0) return 90; }
    close(fd);
  }
  if (title) {
    /* argv strings are contiguous; overwrite the whole argv area (title itself lives there: copy it first). */
    static char tbuf[256]; snprintf(tbuf, sizeof tbuf, "%s", title); title = tbuf;
    char *start = argv[0], *end = argv[argc - 1] + strlen(argv[argc - 1]);
    size_t room = (size_t)(end - start);
    memset(start, 0, room);
    strncpy(start, title, room);
  }
  char comm[64] = "?";
  int fd = open("/proc/self/comm", O_RDONLY);
  if (fd >= 0) { ssize_t n = read(fd, comm, sizeof comm - 1); if (n > 0) comm[n - 1] = 0; close(fd); }
  const char *execfn = (const char *)getauxval(AT_EXECFN);
  char buf[8400];
  snprintf(buf, sizeof buf, "%d\n%s\n%s\n", (int)getpid(), comm, execfn ? execfn : "(null)");
  char tmp[4200]; snprintf(tmp, sizeof tmp, "%s.tmp", ready);
  write_file(tmp, buf);
  rename(tmp, ready);
  gateb_wait_here(release);
  return 0;
}
