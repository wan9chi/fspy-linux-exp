/* usage: sigwrap STATUSFILE PROG [ARGS...]
 * Starts PROG as the leader of a new process group (as a shell's job control would), writes its pid to
 * STATUSFILE.pid, waits for it, writes "exit:N" or "signal:NAME" to STATUSFILE, and exits 0. */
#include "common.h"
static const char *signame(int s) {
  switch (s) {
  case SIGHUP: return "HUP"; case SIGINT: return "INT"; case SIGQUIT: return "QUIT"; case SIGILL: return "ILL";
  case SIGABRT: return "ABRT"; case SIGBUS: return "BUS"; case SIGFPE: return "FPE"; case SIGKILL: return "KILL";
  case SIGSEGV: return "SEGV"; case SIGPIPE: return "PIPE"; case SIGALRM: return "ALRM"; case SIGTERM: return "TERM";
  case SIGSYS: return "SYS"; case SIGUSR1: return "USR1"; case SIGUSR2: return "USR2";
  default: { static char b[16]; snprintf(b, sizeof b, "%d", s); return b; }
  }
}
int main(int argc, char **argv) {
  if (argc < 3) { fprintf(stderr, "usage\n"); return 2; }
  pid_t pid = fork();
  if (pid == 0) { setpgid(0, 0); execv(argv[2], &argv[2]); perror("execv"); _exit(127); }
  setpgid(pid, pid);
  char p[4200], b[64]; snprintf(p, sizeof p, "%s.pid", argv[1]); snprintf(b, sizeof b, "%d\n", (int)pid);
  char t[4300]; snprintf(t, sizeof t, "%s.tmp", p); write_file(t, b); rename(t, p);
  int st;
  while (waitpid(pid, &st, 0) < 0 && errno == EINTR) {}
  if (WIFEXITED(st)) snprintf(b, sizeof b, "exit:%d\n", WEXITSTATUS(st));
  else snprintf(b, sizeof b, "signal:%s\n", signame(WTERMSIG(st)));
  write_file(argv[1], b);
  return 0;
}
