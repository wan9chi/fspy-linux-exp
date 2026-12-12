/* usage: fork500 NTHREADS NCHILD FILE
 * NTHREADS threads each register an alternate stack and wait; the main thread registers one too, then forks
 * NCHILD children one at a time. Each child opens and reads FILE (trapped calls), takes a SA_ONSTACK signal on the
 * inherited stack, maps and registers its own stack, takes another signal, and exits 0 if all went well. */
#include "common.h"
#include <pthread.h>
#define SZ (64 * 1024)
static volatile sig_atomic_t got;
static void h(int sig) { (void)sig; got++; }
static pthread_barrier_t bar;
static int quit_pipe[2];
static void *t(void *arg) {
  (void)arg;
  char *s = mmap(NULL, SZ, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
  stack_t ss = {.ss_sp = s, .ss_size = SZ}; sigaltstack(&ss, NULL);
  pthread_barrier_wait(&bar);
  char c; (void)!read(quit_pipe[0], &c, 1);
  return NULL;
}
int main(int argc, char **argv) {
  if (argc != 4) { fprintf(stderr, "usage\n"); return 2; }
  int nt = atoi(argv[1]), nc = atoi(argv[2]); const char *file = argv[3];
  struct sigaction sa = {0}; sa.sa_handler = h; sa.sa_flags = SA_ONSTACK; sigaction(SIGUSR1, &sa, NULL);
  if (pipe(quit_pipe)) return 3;
  pthread_barrier_init(&bar, NULL, (unsigned)nt + 1);
  pthread_t *ths = calloc((size_t)nt, sizeof *ths);
  for (int i = 0; i < nt; i++) pthread_create(&ths[i], NULL, t, NULL);
  pthread_barrier_wait(&bar);
  char *ms = mmap(NULL, SZ, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
  stack_t ss = {.ss_sp = ms, .ss_size = SZ}; sigaltstack(&ss, NULL);
  int ok = 0, peak = maps_lines(0), cpeak = 0;
  for (int i = 0; i < nc; i++) {
    int p[2]; if (pipe(p)) return 3;
    pid_t pid = fork();
    if (pid == 0) {
      close(p[0]);
      int good = 1; char b[64];
      int fd = open(file, O_RDONLY); if (fd < 0 || read(fd, b, sizeof b) <= 0) good = 0; if (fd >= 0) close(fd);
      struct stat st; if (stat(file, &st)) good = 0;
      got = 0; raise(SIGUSR1); if (got != 1) good = 0;
      char *cs = mmap(NULL, SZ, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
      stack_t c = {.ss_sp = cs, .ss_size = SZ}; if (sigaltstack(&c, NULL)) good = 0;
      raise(SIGUSR1); if (got != 2) good = 0;
      int m = maps_lines(0);
      (void)!write(p[1], &m, sizeof m);
      _exit(good ? 0 : 1);
    }
    close(p[1]);
    int m = 0; if (read(p[0], &m, sizeof m) == sizeof m && m > cpeak) cpeak = m;
    close(p[0]);
    int st; waitpid(pid, &st, 0);
    if (WIFEXITED(st) && WEXITSTATUS(st) == 0) ok++;
    if (i % 50 == 0) { int pm = maps_lines(0); if (pm > peak) peak = pm; }
  }
  int last = maps_lines(0); if (last > peak) peak = last;
  for (int i = 0; i < nt; i++) (void)!write(quit_pipe[1], "q", 1);
  for (int i = 0; i < nt; i++) pthread_join(ths[i], NULL);
  printf("children_ok=%d/%d\n", ok, nc);
  printf("MAPS parent_peak=%d parent_last=%d child_peak=%d\n", peak, last, cpeak);
  return 0;
}
