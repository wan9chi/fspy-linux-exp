/* usage: vfork-sas   A vfork child changes its alternate stack before exec; what does the parent's query show?
 * Cases: child registers another stack B; child disables. Prints the parent's query relative to A and B. */
#include "common.h"
#define SZ (64 * 1024)
static char *A, *B;
static const char *rel(const stack_t *q) {
  if (q->ss_flags & SS_DISABLE) return "disabled";
  if (q->ss_sp == A && q->ss_size == SZ) return "A";
  if (q->ss_sp == B && q->ss_size == SZ) return "B";
  return "other";
}
int main(void) {
  A = mmap(NULL, SZ, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
  B = mmap(NULL, SZ, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
  for (int c = 0; c < 2; c++) {
    stack_t a = {.ss_sp = A, .ss_size = SZ}, q;
    sigaltstack(&a, NULL);
    volatile int child_rc = -1;
    pid_t pid = vfork();
    if (pid == 0) {
      stack_t n = c == 0 ? (stack_t){.ss_sp = B, .ss_size = SZ} : (stack_t){.ss_flags = SS_DISABLE};
      child_rc = sigaltstack(&n, NULL);
      execl("/bin/true", "true", (char *)NULL);
      _exit(127);
    }
    int st; waitpid(pid, &st, 0);
    sigaltstack(NULL, &q);
    printf("case=%s child_sigaltstack_rc=%d child_exit=%d parent_query=%s\n", c == 0 ? "child-sets-B" : "child-disables",
           child_rc, WIFEXITED(st) ? WEXITSTATUS(st) : -1, rel(&q));
    /* a signal on the parent's stack afterwards must still work */
    struct sigaction sa = {0}; sa.sa_handler = SIG_IGN; sigaction(SIGUSR1, &sa, NULL); raise(SIGUSR1);
  }
  return 0;
}
