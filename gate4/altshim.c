/* LD_PRELOAD shim: clamp every enabling sigaltstack() to ALTSHIM_SIZE bytes (keeps ss_sp, so the stack's low end and
 * any guard page below it stay where the program put them). Used to emulate Rust std's x86-64 alternate stack size
 * (libc::SIGSTKSZ = 8192) on hosts whose AT_MINSIGSTKSZ makes std pick a larger one, and to find the smallest stack
 * std's overflow handler still works on. ALTSHIM_LOG=1 prints each clamp to stderr. */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
int sigaltstack(const stack_t *ss, stack_t *old) {
  static int (*real)(const stack_t *, stack_t *);
  if (!real) real = (int (*)(const stack_t *, stack_t *))dlsym(RTLD_NEXT, "sigaltstack");
  const char *e = getenv("ALTSHIM_SIZE");
  if (ss && !(ss->ss_flags & SS_DISABLE) && e) {
    stack_t s = *ss;
    size_t n = strtoul(e, NULL, 10);
    if (n && n < s.ss_size) {
      if (getenv("ALTSHIM_LOG")) { char b[96]; int k = snprintf(b, sizeof b, "altshim: %zu -> %zu\n", s.ss_size, n); if (k > 0) (void)!write(2, b, (size_t)k); }
      s.ss_size = n;
    }
    return real(&s, old);
  }
  return real(ss, old);
}
