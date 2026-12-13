// execveat(AT_SYMLINK_NOFOLLOW): ELOOP for a symlink as the last component (including /proc/self/exe), success otherwise.
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <sys/syscall.h>
#include <sys/wait.h>
#include <unistd.h>
static void t(const char *label, const char *path) {
  fflush(stdout);
  pid_t p = fork();
  if (p == 0) {
    char *av[] = {(char *)path, NULL}, *ev[] = {NULL};
    long r = syscall(SYS_execveat, AT_FDCWD, path, av, ev, AT_SYMLINK_NOFOLLOW);
    printf("%s: execveat NOFOLLOW = %ld (%s)\n", label, r, strerror(errno));
    fflush(stdout);
    _exit(100);
  }
  int st;
  waitpid(p, &st, 0);
  if (WIFEXITED(st) && WEXITSTATUS(st) != 100) printf("%s: exec ran the program, exit %d\n", label, WEXITSTATUS(st));
  else if (WIFSIGNALED(st)) printf("%s: child killed by signal %d\n", label, WTERMSIG(st));
}
int main(void) {
  t("proc-self-exe", "/proc/self/exe");
  t("symlink", "./link-true");
  t("regular", "/usr/bin/true");
  return 0;
}
