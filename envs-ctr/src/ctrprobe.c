/* What the environment's seccomp profile does to clone3, unshare(CLONE_NEWUSER), clone(CLONE_NEWUSER), and
 * prctl(PR_SET_MM, PR_SET_MM_MAP_SIZE). Prints one line per call: name, result, errno name. */
#define _GNU_SOURCE
#include <errno.h>
#include <linux/sched.h>
#include <sched.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/prctl.h>
#include <sys/syscall.h>
#include <sys/wait.h>
#include <unistd.h>
#ifndef SYS_clone3
#define SYS_clone3 435
#endif
#ifndef PR_SET_MM_MAP_SIZE
#define PR_SET_MM_MAP_SIZE 15
#endif
static const char *en(int e) {
  switch (e) { case 0: return "ok"; case ENOSYS: return "ENOSYS"; case EPERM: return "EPERM"; case EINVAL: return "EINVAL";
  case EACCES: return "EACCES"; case EFAULT: return "EFAULT"; case ENOSPC: return "ENOSPC"; default: return strerror(e); }
}
static void child_result(const char *what, pid_t p) {
  int st = 0;
  waitpid(p, &st, 0);
  if (WIFEXITED(st)) printf("%s %s\n", what, WEXITSTATUS(st) == 0 ? "ok" : en(WEXITSTATUS(st)));
  else printf("%s signal %d\n", what, WTERMSIG(st));
}
int main(void) {
  struct clone_args ca; memset(&ca, 0, sizeof ca); ca.exit_signal = SIGCHLD;
  long r = syscall(SYS_clone3, &ca, sizeof ca);
  if (r == 0) _exit(0);
  if (r > 0) child_result("clone3(plain)", (pid_t)r); else printf("clone3(plain) -1 %s\n", en(errno));
  pid_t p = fork();
  if (p == 0) _exit(unshare(CLONE_NEWUSER) == 0 ? 0 : errno);
  child_result("unshare(CLONE_NEWUSER)", p);
  p = fork();
  if (p == 0) _exit(unshare(CLONE_NEWNS) == 0 ? 0 : errno);
  child_result("unshare(CLONE_NEWNS)", p);
  r = syscall(SYS_clone, CLONE_NEWUSER | SIGCHLD, 0, 0, 0, 0);
  if (r == 0) _exit(0);
  if (r > 0) child_result("clone(CLONE_NEWUSER)", (pid_t)r); else printf("clone(CLONE_NEWUSER) -1 %s\n", en(errno));
  unsigned int sz = 0;
  r = prctl(PR_SET_MM, PR_SET_MM_MAP_SIZE, (unsigned long)&sz, 0, 0);
  printf("prctl(PR_SET_MM, PR_SET_MM_MAP_SIZE) %ld %s size=%u\n", r, r < 0 ? en(errno) : "ok", sz);
  r = prctl(PR_SET_NAME, (unsigned long)"ctrprobe", 0, 0, 0);
  printf("prctl(PR_SET_NAME) %ld %s\n", r, r < 0 ? en(errno) : "ok");
  return 0;
}
