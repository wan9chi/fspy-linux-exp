/* usage: nest N DATA   Reads DATA, then execs itself with N-1, rotating exec styles: absolute execv, relative
 * path after chdir, /bin/sh -c 'exec ...', fexecve. At 0 prints "bottom". */
#include "common.h"
extern char **environ;
int main(int argc, char **argv) {
  if (argc != 3) { fprintf(stderr, "usage\n"); return 2; }
  int n = atoi(argv[1]);
  int fd = open(argv[2], O_RDONLY); char b[16];
  if (fd < 0 || read(fd, b, sizeof b) <= 0) { perror("data"); return 3; }
  close(fd);
  if (n == 0) { printf("bottom\n"); return 0; }
  char self[4096]; ssize_t m = readlink("/proc/self/exe", self, sizeof self - 1); if (m <= 0) return 4; self[m] = 0;
  char next[16]; snprintf(next, sizeof next, "%d", n - 1);
  switch (n % 4) {
  case 0: execl(self, "nest", next, argv[2], (char *)NULL); break;
  case 1: { char *s = strrchr(self, '/'); *s = 0; if (chdir(self)) return 5; execl("./nest", "nest", next, argv[2], (char *)NULL); break; }
  case 2: execl("/bin/sh", "sh", "-c", "exec \"$0\" \"$1\" \"$2\"", self, next, argv[2], (char *)NULL); break;
  case 3: { int e = open(self, O_RDONLY | O_CLOEXEC); char *av[] = {"nest", next, argv[2], NULL}; fexecve(e, av, environ); break; }
  }
  perror("exec"); return 6;
}
