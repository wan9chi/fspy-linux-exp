/* usage: altstack-race ROUNDS THREADS ITERS
 * Each round starts THREADS threads that ITERS times map, register (checking the query), disable and unmap an
 * alternate stack while a signaller thread keeps sending SIGUSR1 to them; a quarter of the threads exit with their
 * last stack still registered (and unmapped). Threads of later rounds take over stacks of exited ones. */
#include "common.h"
#include <pthread.h>
#include <stdatomic.h>
#define SZ (32 * 1024)
static atomic_long handled, mismatch, done_threads;
static atomic_int stop;
static pthread_t ths[1024];
static atomic_int live[1024];
static int nth;
static void h(int sig) { (void)sig; atomic_fetch_add(&handled, 1); }
static long iters;
static void *worker(void *arg) {
  long id = (long)arg;
  for (long i = 0; i < iters; i++) {
    char *s = mmap(NULL, SZ, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    if (s == MAP_FAILED) abort();
    stack_t ss = {.ss_sp = s, .ss_size = SZ, .ss_flags = 0}, q;
    if (sigaltstack(&ss, NULL)) abort();
    if (sigaltstack(NULL, &q) || q.ss_sp != s || q.ss_size != SZ || (q.ss_flags & SS_DISABLE)) atomic_fetch_add(&mismatch, 1);
    sched_yield();
    int last = i == iters - 1;
    if (last && (id % 4 == 0)) {
      /* exit with the stack still registered but unmapped (as Wasmtime): block our signal first, so a late one
         stays pending instead of landing on the unmapped stack (which would crash untracked too) */
      sigset_t m; sigemptyset(&m); sigaddset(&m, SIGUSR1); pthread_sigmask(SIG_BLOCK, &m, NULL);
    } else { stack_t d = {.ss_flags = SS_DISABLE}; sigaltstack(&d, NULL); }
    munmap(s, SZ);
  }
  atomic_store(&live[id], 0);
  atomic_fetch_add(&done_threads, 1);
  return NULL;
}
static void *signaller(void *arg) {
  (void)arg; unsigned k = 0;
  while (!atomic_load(&stop)) {
    int i = (int)(k++ % (unsigned)nth);
    if (atomic_load(&live[i])) pthread_kill(ths[i], SIGUSR1);
    if (k % 64 == 0) sched_yield();
  }
  return NULL;
}
int main(int argc, char **argv) {
  int rounds = argc > 1 ? atoi(argv[1]) : 10; nth = argc > 2 ? atoi(argv[2]) : 64; iters = argc > 3 ? atol(argv[3]) : 200;
  if (nth > 1024) return 2;
  struct sigaction sa = {0}; sa.sa_handler = h; sa.sa_flags = SA_ONSTACK | SA_RESTART; sigaction(SIGUSR1, &sa, NULL);
  for (int r = 0; r < rounds; r++) {
    for (int i = 0; i < nth; i++) atomic_store(&live[i], 1);
    for (int i = 0; i < nth; i++) if (pthread_create(&ths[i], NULL, worker, (void *)(long)i)) { perror("create"); return 3; }
    atomic_store(&stop, 0);
    pthread_t sg; pthread_create(&sg, NULL, signaller, NULL);
    /* stop the signaller before joining, so it never signals a joined (freed) thread */
    while (atomic_load(&done_threads) < (long)nth * (r + 1)) sched_yield();
    atomic_store(&stop, 1);
    pthread_join(sg, NULL);
    for (int i = 0; i < nth; i++) pthread_join(ths[i], NULL);
  }
  printf("rounds=%d threads=%d iters=%ld done=%ld query_mismatch=%ld signals_handled_nonzero=%d\n", rounds, nth, iters,
         (long)done_threads, (long)mismatch, handled > 0);
  printf("MAPS last=%d\n", maps_lines(0));
  return 0;
}
