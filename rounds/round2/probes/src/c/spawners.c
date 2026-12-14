/* usage: spawners posix_spawn|vfork|fork|clone3 PROG [ARGS...]   Runs PROG by that mechanism, waits, prints its status. */
#include "common.h"
#include <spawn.h>
#include <sched.h>
#include <sys/syscall.h>
#ifndef SYS_clone3
#define SYS_clone3 435
#endif
extern char **environ;
struct clone_args_ { uint64_t flags, pidfd, child_tid, parent_tid, exit_signal, stack, stack_size, tls, set_tid, set_tid_size, cgroup; };
int main(int argc, char **argv) {
  if (argc < 3) { fprintf(stderr, "usage\n"); return 2; }
  const char *how = argv[1]; char **av = &argv[2]; pid_t pid = -1;
  if (!strcmp(how, "posix_spawn")) { int e = posix_spawn(&pid, av[0], NULL, NULL, av, environ); if (e) { errno = e; perror("posix_spawn"); return 3; } }
  else if (!strcmp(how, "vfork")) { pid = vfork(); if (pid == 0) { execve(av[0], av, environ); _exit(127); } }
  else if (!strcmp(how, "fork")) { pid = fork(); if (pid == 0) { execve(av[0], av, environ); _exit(127); } }
  else if (!strcmp(how, "clone3")) {
    struct clone_args_ ca = {0}; ca.exit_signal = SIGCHLD;
    long r = syscall(SYS_clone3, &ca, sizeof ca);
    if (r < 0 && errno == ENOSYS) { fprintf(stderr, "spawners: clone3 ENOSYS, fork fallback\n"); r = fork(); }
    if (r == 0) { execve(av[0], av, environ); _exit(127); }
    pid = (pid_t)r;
  } else { fprintf(stderr, "usage\n"); return 2; }
  if (pid < 0) { perror(how); return 3; }
  int st; waitpid(pid, &st, 0);
  printf("spawners %s child_exit=%d\n", how, WIFEXITED(st) ? WEXITSTATUS(st) : 128 + WTERMSIG(st));
  return WIFEXITED(st) ? WEXITSTATUS(st) : 1;
}
