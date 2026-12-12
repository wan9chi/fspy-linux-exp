#define _GNU_SOURCE
/* Boehm GC with GC_register_altstack: 8 GC-registered threads, each with its own alternate stack registered with
 * the collector, allocate linked lists while collections stop the world (signals). Prints a checksum. */
#define GC_THREADS
#include <gc.h>
#include <pthread.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/mman.h>
#define SZ (64 * 1024)
struct node { struct node *next; long v; };
static volatile sig_atomic_t handled;
static void h(int s) { (void)s; handled++; }
static void *work(void *arg) {
  long id = (long)arg, sum = 0;
  char *alt = mmap(NULL, SZ, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
  stack_t ss = {.ss_sp = alt, .ss_size = SZ}; sigaltstack(&ss, NULL);
  pthread_attr_t at; void *base = NULL; size_t sz = 0;
  if (!pthread_getattr_np(pthread_self(), &at)) { pthread_attr_getstack(&at, &base, &sz); pthread_attr_destroy(&at); }
  GC_register_altstack(base, (GC_word)sz, alt, SZ);
  for (int r = 0; r < 200; r++) {
    struct node *head = NULL;
    for (long i = 0; i < 2000; i++) { struct node *n = GC_MALLOC(sizeof *n); n->next = head; n->v = i ^ id; head = n; }
    for (struct node *n = head; n; n = n->next) sum += n->v;
    if (r % 50 == 0) raise(SIGUSR1);
  }
  return (void *)sum;
}
int main(void) {
  GC_INIT();
  struct sigaction sa = {0}; sa.sa_handler = h; sa.sa_flags = SA_ONSTACK; sigaction(SIGUSR1, &sa, NULL);
  pthread_t t[8]; long total = 0;
  for (long i = 0; i < 8; i++) pthread_create(&t[i], NULL, work, (void *)i);
  for (int i = 0; i < 8; i++) { void *r; pthread_join(t[i], &r); total += (long)r; }
  GC_gcollect();
  printf("checksum=%ld collections_nonzero=%d handled=%d\n", total, GC_get_gc_no() > 0, (int)handled);
  return 0;
}
