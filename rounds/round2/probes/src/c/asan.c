/* usage: asan clean|overflow   (built with -fsanitize=address)
 * clean: 8 threads (each gets ASan's alternate stack, which ASan unmaps at thread exit from what a query reports).
 * overflow: unbounded recursion; ASan's SIGSEGV handler on its alternate stack reports a stack-overflow. */
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static void *t(void *a) { char *p = malloc(1000); memset(p, (int)(long)a, 1000); int s = p[10]; free(p); return (void *)(long)s; }
__attribute__((noinline)) static int rec(int n) { volatile char buf[512]; buf[0] = (char)n; return rec(n + 1) + buf[0]; }
int main(int argc, char **argv) {
  if (argc > 1 && !strcmp(argv[1], "overflow")) { printf("%d\n", rec(0)); return 0; }
  pthread_t th[8]; long s = 0;
  for (long i = 0; i < 8; i++) pthread_create(&th[i], NULL, t, (void *)i);
  for (int i = 0; i < 8; i++) { void *r; pthread_join(th[i], &r); s += (long)r; }
  printf("ok %ld\n", s);
  return 0;
}
