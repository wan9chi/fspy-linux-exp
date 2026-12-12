/* Traced observer looking up exe links of: an untraced process, an exited (reaped) child, a zombie child.
 * usage: exe-others UNTRACED_PID UNTRACED_EXE TARGET   (TARGET: firstout, run as `firstout --id`) */
#include "common.h"
static char mypath[4096];
static const char *cls(const char *p, const char *want) {
  static char o[4200];
  if (!strcmp(p, want)) return "target";
  if (!strcmp(p, mypath)) return "self";
  const char *b = strrchr(p, '/');
  if (b && !strncmp(b + 1, "fspy_preload_", 13)) return "launcher";
  snprintf(o, sizeof o, "other:%s", p); return o;
}
static void lookup(const char *label, pid_t pid, const char *want) {
  struct stat ws; int have = stat(want, &ws) == 0;
  char link[64], tl[64], dir[64], b[4096]; ssize_t n; struct stat st;
  snprintf(link, sizeof link, "/proc/%d/exe", (int)pid);
  snprintf(tl, sizeof tl, "/proc/%d/task/%d/exe", (int)pid, (int)pid);
  snprintf(dir, sizeof dir, "/proc/%d", (int)pid);
  printf("%s", label);
  n = readlink(link, b, sizeof b - 1);
  if (n < 0) printf(" readlink=err:%s", errname(errno)); else { b[n] = 0; printf(" readlink=%s", cls(b, want)); }
  n = readlink(tl, b, sizeof b - 1);
  if (n < 0) printf(" task_readlink=err:%s", errname(errno)); else { b[n] = 0; printf(" task_readlink=%s", cls(b, want)); }
  int dfd = open(dir, O_PATH | O_DIRECTORY | O_CLOEXEC);
  if (dfd < 0) printf(" dirfd=err:%s", errname(errno));
  else {
    n = readlinkat(dfd, "exe", b, sizeof b - 1);
    if (n < 0) printf(" dirfd_readlinkat=err:%s", errname(errno)); else { b[n] = 0; printf(" dirfd_readlinkat=%s", cls(b, want)); }
    close(dfd);
  }
  if (stat(link, &st)) printf(" stat=err:%s", errname(errno));
  else printf(" stat=%s", have && st.st_ino == ws.st_ino && st.st_dev == ws.st_dev ? "target" : "other");
  int fd = open(link, O_RDONLY | O_CLOEXEC);
  if (fd < 0) printf(" open=err:%s", errname(errno));
  else { printf(" open=%s", !fstat(fd, &st) && have && st.st_ino == ws.st_ino ? "target" : "other"); close(fd); }
  printf("\n");
}
static char state_of(pid_t pid) {
  char p[64], b[1024]; snprintf(p, sizeof p, "/proc/%d/stat", (int)pid);
  int fd = open(p, O_RDONLY); if (fd < 0) return '?';
  ssize_t n = read(fd, b, sizeof b - 1); close(fd); if (n <= 0) return '?';
  b[n] = 0; char *r = strrchr(b, ')'); return r && r[1] && r[2] ? r[2] : '?';
}
int main(int argc, char **argv) {
  if (argc != 4) { fprintf(stderr, "usage\n"); return 2; }
  ssize_t m = readlink("/proc/self/exe", mypath, sizeof mypath - 1); if (m > 0) mypath[m] = 0;
  char want[4096]; if (!realpath(argv[3], want)) { perror("target"); return 2; }
  char uwant[4096]; if (!realpath(argv[2], uwant)) { perror("untraced exe"); return 2; }
  lookup("untraced", (pid_t)atoi(argv[1]), uwant);
  /* zombie: exec'd program that exited, not yet reaped */
  pid_t z = fork();
  if (z == 0) { int nul = open("/dev/null", O_WRONLY); dup2(nul, 1); execl(want, "firstout", "--id", (char *)NULL); _exit(127); }
  int ok = 0;
  for (int i = 0; i < 20000 && !ok; i++) { if (state_of(z) == 'Z') ok = 1; else { struct timespec ts = {0, 1000000}; nanosleep(&ts, NULL); } }
  printf("zombie_state=%s\n", ok ? "Z" : "never");
  lookup("zombie", z, want);
  int st; waitpid(z, &st, 0);
  lookup("exited", z, want);
  return 0;
}
