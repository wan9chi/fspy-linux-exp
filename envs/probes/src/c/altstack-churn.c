/* usage: altstack-churn NTHREADS SAMPLE_EVERY
 * Sequential short threads; each maps an alternate stack, registers it, takes one SA_ONSTACK signal on it, then
 * unmaps it: odd threads disable it first, even threads don't (as Wasmtime). The main thread samples its maps. */
#include "common.h"
#include <pthread.h>
#include <stdatomic.h>
#define SZ (64 * 1024)
static atomic_long handled, on_registered;
static __thread char *volatile my_stack; /* read by the handler: keep the stores */
static void h(int sig) {
  (void)sig; atomic_fetch_add(&handled, 1);
  uintptr_t sp = (uintptr_t)__builtin_frame_address(0), b = (uintptr_t)my_stack;
  if (b && sp > b && sp <= b + SZ) atomic_fetch_add(&on_registered, 1);
}
static void *t(void *arg) {
  long i = (long)arg;
  char *s = mmap(NULL, SZ, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
  if (s == MAP_FAILED) abort();
  stack_t ss = {.ss_sp = s, .ss_size = SZ, .ss_flags = 0};
  if (sigaltstack(&ss, NULL)) abort();
  my_stack = s;
  pthread_kill(pthread_self(), SIGUSR1);
  if (i & 1) { stack_t d = {.ss_flags = SS_DISABLE}; sigaltstack(&d, NULL); }
  my_stack = NULL;
  munmap(s, SZ);
  return NULL;
}
int main(int argc, char **argv) {
  long n = argc > 1 ? atol(argv[1]) : 20000, every = argc > 2 ? atol(argv[2]) : 500;
  struct sigaction sa = {0}; sa.sa_handler = h; sa.sa_flags = SA_ONSTACK; sigaction(SIGUSR1, &sa, NULL);
  int peak = maps_lines(0), first = peak;
  for (long i = 0; i < n; i++) {
    pthread_t th;
    if (pthread_create(&th, NULL, t, (void *)i)) { perror("pthread_create"); return 3; }
    pthread_join(th, NULL);
    if (i % every == 0) { int m = maps_lines(0); if (m > peak) peak = m; }
  }
  int last = maps_lines(0); if (last > peak) peak = last;
  printf("threads=%ld handled=%ld\n", n, (long)handled);
  printf("MAPS first=%d peak=%d last=%d\n", first, peak, last);
  fprintf(stderr, "INFO handler_on_registered_stack=%ld/%ld\n", (long)on_registered, (long)handled);
  return 0;
}
