/* Exec styles. usage:
 *   execvariants fexecve PROG [ARGS...]      open PROG, fexecve (execveat AT_EMPTY_PATH)
 *   execvariants execveat DIR NAME [ARGS...] execveat(dirfd, NAME, ..., 0)
 *   execvariants rel DIR ./NAME [ARGS...]    chdir DIR, execv relative path
 * argv[0] of the new program is the last path component. */
#include "common.h"
#include <sys/syscall.h>
extern char **environ;
int main(int argc, char **argv) {
  if (argc < 3) { fprintf(stderr, "usage\n"); return 2; }
  if (!strcmp(argv[1], "fexecve")) {
    int fd = open(argv[2], O_RDONLY | O_CLOEXEC);
    if (fd < 0) { perror("open"); return 4; }
    char *b = strrchr(argv[2], '/'); argv[2] = b ? b + 1 : argv[2];
    fexecve(fd, &argv[2], environ);
    perror("fexecve"); return 5;
  } else if (!strcmp(argv[1], "execveat") && argc >= 4) {
    int dfd = open(argv[2], O_PATH | O_DIRECTORY | O_CLOEXEC);
    if (dfd < 0) { perror("open dir"); return 4; }
    syscall(SYS_execveat, dfd, argv[3], &argv[3], environ, 0);
    perror("execveat"); return 5;
  } else if (!strcmp(argv[1], "rel") && argc >= 4) {
    if (chdir(argv[2])) { perror("chdir"); return 4; }
    execv(argv[3], &argv[3]);
    perror("execv"); return 5;
  }
  fprintf(stderr, "usage\n"); return 2;
}
