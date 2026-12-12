/* Nested SS_AUTODISARM stacks set from a handler, and SS_ONSTACK reported to a handler.
 * Prints, per query, the flags and whether the reported stack is the registered one and contains the handler's sp.
 * Pass compares flags and sp-in-reported with untracked; "reported" differs under #1106 by design (D4). */
#include "common.h"
#define SZ (64 * 1024)
#ifndef SS_AUTODISARM
#define SS_AUTODISARM (1U << 31)
#endif
static char *S1, *S2, *S3;
static char line[8][256]; static int nl;
static const char *who(void *sp) { return sp == S1 ? "S1" : sp == S2 ? "S2" : sp == S3 ? "S3" : sp ? "other" : "none"; }
static const char *fl(int f) {
  static char b[4][64]; static int k; char *o = b[k++ & 3]; o[0] = 0;
  if (f & SS_ONSTACK) strcat(o, "ONSTACK|"); if (f & SS_DISABLE) strcat(o, "DISABLE|"); if (f & SS_AUTODISARM) strcat(o, "AUTODISARM|");
  if (!o[0]) strcat(o, "0|"); o[strlen(o) - 1] = 0; return o;
}
static void rec(const char *tag, char *sp, char *registered) {
  stack_t q; sigaltstack(NULL, &q);
  int in_rep = !(q.ss_flags & SS_DISABLE) && q.ss_sp && sp > (char *)q.ss_sp && sp <= (char *)q.ss_sp + q.ss_size;
  int in_reg = registered && sp > registered && sp <= registered + SZ;
  snprintf(line[nl++], 256, "%s flags=%s reported=%s sp_in_reported=%d sp_in_registered=%d", tag, fl(q.ss_flags),
           who(q.ss_sp), in_rep, in_reg);
}
static void h2(int s) { (void)s; char x; rec("h2(on S2, autodisarm)", &x, S2); }
static void h1(int s) {
  (void)s; char x; rec("h1(on S1, autodisarm)", &x, S1);
  stack_t n = {.ss_sp = S2, .ss_size = SZ, .ss_flags = SS_AUTODISARM}; sigaltstack(&n, NULL);
  raise(SIGUSR2);
  char y; rec("h1 after nested", &y, NULL);
}
static void h3(int s) { (void)s; char x; rec("h3(on S3, plain)", &x, S3); }
int main(void) {
  S1 = mmap(NULL, SZ, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
  S2 = mmap(NULL, SZ, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
  S3 = mmap(NULL, SZ, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
  struct sigaction sa = {0}; sa.sa_flags = SA_ONSTACK | SA_NODEFER;
  sa.sa_handler = h1; sigaction(SIGUSR1, &sa, NULL);
  sa.sa_handler = h2; sigaction(SIGUSR2, &sa, NULL);
  sa.sa_handler = h3; sigaction(SIGURG, &sa, NULL);
  rec("main initial", NULL, NULL);
  stack_t s1 = {.ss_sp = S1, .ss_size = SZ, .ss_flags = SS_AUTODISARM};
  int r = sigaltstack(&s1, NULL);
  snprintf(line[nl++], 256, "set S1 autodisarm rc=%d", r);
  raise(SIGUSR1);
  rec("main after h1", NULL, NULL);
  stack_t s3 = {.ss_sp = S3, .ss_size = SZ, .ss_flags = 0}; sigaltstack(&s3, NULL);
  raise(SIGURG);
  rec("main after h3", NULL, NULL);
  for (int i = 0; i < nl; i++) puts(line[i]);
  return 0;
}
