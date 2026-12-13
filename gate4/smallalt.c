/* Signal handlers on small program alternate stacks that make trapped syscalls (NEW4 re-check, R3).
 * Under the seccomp backend without sigaltstack virtualisation, each SIGSYS frame lands on the program's own
 * alternate stack when a handler running there makes a trapped call, so the handler needs one more kernel frame
 * of headroom than untracked. This measures, per scenario, the smallest alternate stack that still works.
 * Each attempt runs in a forked child: mapping = 64 KiB PROT_NONE guard + SIZE bytes; the stack is the top part.
 * Scenarios:
 *   none     SIGUSR1 handler on the alternate stack, no trapped syscall (control)
 *   open     the handler opens and stats a file (openat + newfstatat/statx: trapped)
 *   nested   SIGUSR1 handler opens a file, then raises SIGUSR2, whose handler (also SA_ONSTACK) opens it too
 *   mask     the handler only calls pthread_sigmask (rt_sigprocmask is trapped; abort() and raise() call it)
 *   thread   "open" from a second thread with its own alternate stack
 * Output: one line per attempt and one "min" line per scenario (smallest working size, 64-byte steps). */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <pthread.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/auxv.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <unistd.h>
#ifndef AT_MINSIGSTKSZ
#define AT_MINSIGSTKSZ 51
#endif
#define GUARD (64 * 1024)
static const char *path = "/etc/passwd";
static volatile int ran;
static void work(void) {
  volatile char pad[256];
  pad[0] = 1; pad[255] = pad[0];
  int fd = open(path, O_RDONLY);
  if (fd >= 0) close(fd);
  struct stat st;
  if (stat(path, &st) == 0) ran++;
}
static void h_none(int s) { (void)s; volatile char pad[256]; pad[0] = 1; pad[255] = pad[0]; ran++; }
static void h_open(int s) { (void)s; work(); }
static void h_outer(int s) { (void)s; work(); raise(SIGUSR2); }
static void h_mask(int s) {
  (void)s; volatile char pad[256]; pad[0] = 1; pad[255] = pad[0];
  sigset_t cur; if (pthread_sigmask(SIG_SETMASK, NULL, &cur) == 0) ran++;
}
static int setup(size_t size) {
  char *m = mmap(NULL, GUARD + size, PROT_NONE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
  if (m == MAP_FAILED) return 4;
  if (mprotect(m + GUARD, size, PROT_READ | PROT_WRITE)) return 4;
  stack_t ss = {.ss_sp = m + GUARD, .ss_size = size, .ss_flags = 0};
  if (sigaltstack(&ss, NULL)) return 3;  /* below the kernel's minimum */
  return 0;
}
static size_t g_size;
static void *thr(void *a) {
  (void)a;
  int r = setup(g_size);
  if (r) return (void *)(long)r;
  raise(SIGUSR1);
  return (void *)(long)(ran >= 1 ? 0 : 5);
}
static int attempt(int scenario, size_t size) {
  pid_t p = fork();
  if (p == 0) {
    struct sigaction sa = {0};
    sa.sa_flags = SA_ONSTACK | SA_NODEFER;
    sa.sa_handler = scenario == 0 ? h_none : scenario == 2 ? h_outer : scenario == 3 ? h_mask : h_open;
    sigaction(SIGUSR1, &sa, NULL);
    sa.sa_handler = h_open;
    sigaction(SIGUSR2, &sa, NULL);
    if (scenario == 4) {
      g_size = size; pthread_t t; void *rv;
      if (pthread_create(&t, NULL, thr, NULL)) _exit(6);
      pthread_join(t, &rv);
      _exit((int)(long)rv);
    }
    int r = setup(size);
    if (r) _exit(r);
    raise(SIGUSR1);
    int want = scenario == 2 ? 2 : 1;
    _exit(ran >= want ? 0 : 5);
  }
  int st;
  if (waitpid(p, &st, 0) < 0) return -1;
  if (WIFEXITED(st)) return WEXITSTATUS(st);           /* 0 ok, 3 rejected, 4 mmap, 5 handler incomplete */
  if (WIFSIGNALED(st)) return 100 + WTERMSIG(st);
  return -1;
}
static const char *res(int r, char *b) {
  if (r == 0) return "ok";
  if (r == 3) return "rejected";
  if (r >= 100) { snprintf(b, 32, "sig%d", r - 100); return b; }
  snprintf(b, 32, "rc%d", r); return b;
}
int main(int argc, char **argv) {
  if (argc > 1) path = argv[1];
  const char *names[] = {"none", "open", "nested", "mask", "thread"};
  size_t kmin = 0;
  for (size_t s = 512; s <= 65536; s += 64) {
    char *m = malloc(s); stack_t ss = {.ss_sp = m, .ss_size = s}, off = {.ss_flags = SS_DISABLE};
    if (sigaltstack(&ss, NULL) == 0) { sigaltstack(&off, NULL); free(m); kmin = s; break; }
    free(m);
  }
  long sc = sysconf(_SC_SIGSTKSZ);
  printf("smallalt at_minsigstksz=%lu sc_sigstksz=%ld kernel_min=%zu pagesize=%ld\n", getauxval(AT_MINSIGSTKSZ), sc, kmin,
         sysconf(_SC_PAGESIZE));
  size_t fixed[] = {kmin, 4096, 6144, 8192, 10240, 12288, 16384, (size_t)sc, 32768, 65536};
  char b[32];
  for (int s = 0; s < 5; s++) {
    printf("fixed %s", names[s]);
    for (unsigned i = 0; i < sizeof fixed / sizeof fixed[0]; i++) {
      if (fixed[i] < kmin) continue;
      printf(" %zu=%s", fixed[i], res(attempt(s, fixed[i]), b));
    }
    printf("\n");
    fflush(stdout);
    size_t lo = kmin, hi = 65536;  /* invariant: hi works (checked), lo - 64 fails or is below kmin */
    if (attempt(s, hi) != 0) { printf("min %s none_up_to=65536\n", names[s]); continue; }
    if (attempt(s, lo) == 0) { printf("min %s min_ok=%zu (kernel minimum)\n", names[s], lo); continue; }
    while (hi - lo > 64) {
      size_t mid = (lo + (hi - lo) / 2) & ~(size_t)63;
      if (mid <= lo) mid = lo + 64;
      if (attempt(s, mid) == 0) hi = mid; else lo = mid;
    }
    int fr = attempt(s, lo);
    printf("min %s min_ok=%zu first_fail=%zu fail=%s\n", names[s], hi, lo, res(fr, b));
    fflush(stdout);
  }
  return 0;
}
