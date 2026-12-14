#define _GNU_SOURCE
/* B9 variants of gateb/src/c/boehm.c (Boehm GC, 8 GC-registered threads, signal-driven stop-the-world).
 * Default build = same program plus a record of where the SIGUSR1 handler h runs (its own sp vs the thread's alternate
 * stack and normal stack). Flags:
 *   -DNOREG      sigaltstack + SA_ONSTACK handler, but no GC_register_altstack
 *   -DNOALT      no sigaltstack and no GC_register_altstack (h keeps SA_ONSTACK)
 *   -DNOSIG      no SIGUSR1 at all (a plain Boehm program)
 *   -DMAINRAISE  the main thread also runs the allocation loop (and raises, unless NOSIG)
 * The per-thread records are globals so gdb can read them from a core. */
#define GC_THREADS
#include <gc.h>
#include <pthread.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/mman.h>
#define SZ (64 * 1024)
#define NT 9
struct node { struct node *next; long v; };
static volatile sig_atomic_t handled;
char *alts[NT];
char *stk_lo[NT];
size_t stk_sz[NT];
static __thread int my_id = -1;
static long n_alt, n_stack, n_other;
static uintptr_t ex_other;
static long n_other_id[NT + 1];
static long n_other_r[4], n_r[4];
static __thread int my_r;
static long q_h_onstack, q_h_enabled, q_pre_enabled, q_n;
static void h(int s) {
  (void)s; handled++;
  char probe; uintptr_t sp = (uintptr_t)&probe; int id = my_id; int ri = my_r & 3;
  __atomic_fetch_add(&n_r[ri], 1, __ATOMIC_RELAXED);
  if (id >= 0 && alts[id] && sp > (uintptr_t)alts[id] && sp <= (uintptr_t)alts[id] + SZ) __atomic_fetch_add(&n_alt, 1, __ATOMIC_RELAXED);
  else if (id >= 0 && sp > (uintptr_t)stk_lo[id] && sp <= (uintptr_t)stk_lo[id] + stk_sz[id]) __atomic_fetch_add(&n_stack, 1, __ATOMIC_RELAXED);
  else { __atomic_fetch_add(&n_other, 1, __ATOMIC_RELAXED); __atomic_fetch_add(&n_other_id[id >= 0 ? id : NT], 1, __ATOMIC_RELAXED); __atomic_fetch_add(&n_other_r[ri], 1, __ATOMIC_RELAXED); ex_other = sp; }
#ifdef QUERY
  /* what the program reads back from inside the handler (fspy: a handler on the runtime's stack sees that stack, SS_ONSTACK) */
  stack_t q;
  if (!sigaltstack(NULL, &q)) {
    if (q.ss_flags & SS_ONSTACK) __atomic_fetch_add(&q_h_onstack, 1, __ATOMIC_RELAXED);
    if (!(q.ss_flags & SS_DISABLE)) __atomic_fetch_add(&q_h_enabled, 1, __ATOMIC_RELAXED);
  }
#endif
}
static void *work(void *arg) {
  long id = (long)arg, sum = 0;
  my_id = (int)id;
#ifndef NOALT
  char *alt = mmap(NULL, SZ, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
  stack_t ss = {.ss_sp = alt, .ss_size = SZ}; sigaltstack(&ss, NULL);
  alts[id] = alt;
#endif
  pthread_attr_t at; void *base = NULL; size_t sz = 0;
  if (!pthread_getattr_np(pthread_self(), &at)) { pthread_attr_getstack(&at, &base, &sz); pthread_attr_destroy(&at); }
  stk_lo[id] = base; stk_sz[id] = sz;
#if !defined(NOALT) && !defined(NOREG)
  GC_register_altstack(base, (GC_word)sz, alt, SZ);
#endif
  for (int r = 0; r < 200; r++) {
    struct node *head = NULL;
    for (long i = 0; i < 2000; i++) { struct node *n = GC_MALLOC(sizeof *n); n->next = head; n->v = i ^ id; head = n; }
    for (struct node *n = head; n; n = n->next) sum += n->v;
#ifndef NOSIG
    if (r % 50 == 0) {
      my_r = r / 50;
#ifdef QUERY
      /* the program's view right before raise(): is any stack recorded as enabled? */
      stack_t q; if (!sigaltstack(NULL, &q) && !(q.ss_flags & SS_DISABLE)) __atomic_fetch_add(&q_pre_enabled, 1, __ATOMIC_RELAXED);
      __atomic_fetch_add(&q_n, 1, __ATOMIC_RELAXED);
#endif
      raise(SIGUSR1);
    }
#endif
  }
  return (void *)sum;
}
int main(void) {
  GC_INIT();
#ifndef NOSIG
  struct sigaction sa = {0}; sa.sa_handler = h; sa.sa_flags = SA_ONSTACK; sigaction(SIGUSR1, &sa, NULL);
#endif
  pthread_t t[8]; long total = 0;
  for (long i = 0; i < 8; i++) pthread_create(&t[i], NULL, work, (void *)i);
#ifdef MAINRAISE
  total += (long)work((void *)8);
#endif
  for (int i = 0; i < 8; i++) { void *r; pthread_join(t[i], &r); total += (long)r; }
  GC_gcollect();
  printf("checksum=%ld collections_nonzero=%d handled=%d\n", total, GC_get_gc_no() > 0, (int)handled);
  printf("hsp alt=%ld stack=%ld other=%ld ex_other=%#lx\n", n_alt, n_stack, n_other, (unsigned long)ex_other);
  printf("other_by_thread");
  for (int i = 0; i <= NT; i++) printf(" %ld", n_other_id[i]);
  printf("\n");
  printf("other_by_raise %ld/%ld %ld/%ld %ld/%ld %ld/%ld\n", n_other_r[0], n_r[0], n_other_r[1], n_r[1], n_other_r[2], n_r[2], n_other_r[3], n_r[3]);
#ifdef QUERY
  printf("query n=%ld pre_enabled=%ld h_enabled=%ld h_onstack=%ld\n", q_n, q_pre_enabled, q_h_enabled, q_h_onstack);
#endif
  return 0;
}
