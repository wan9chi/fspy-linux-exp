/* spawnstk: does a musl posix_spawn child (CLONE_VM|CLONE_VFORK on a small stack) keep its envp under a
 * seccomp/SIGSYS tracer, and how many bytes does each trapped syscall use on the child's stack?
 *
 *   spawnstk info                         AT_MINSIGSTKSZ, hwcaps
 *   spawnstk real  main|thread N          N x real posix_spawn(self "check" ...) with a large argv/envp;
 *                                         prints how many children saw the full argv+envp
 *   spawnstk copy  main|thread SIZE       one musl-style vfork child on a canary-filled SIZE-byte stack
 *                                         (buffer has 64 KiB of canary below it); child issues the same kind
 *                                         of trapped syscalls as musl's posix_spawn child (rt_sigaction x2 per
 *                                         handled signal, rt_sigprocmask, execve) as raw svc/syscall, records
 *                                         sp at the trap; parent reports the deepest byte touched
 *   spawnstk realfa main|thread N        as "real", with an (empty) file-actions object and attr NULL, like popen
 *   spawnstk popen main|thread N         N x popen("echo ran") (musl: posix_spawn with &fa, attr NULL)
 *   spawnstk lend N                      cost of a lent alternate stack: N threads block every signal and idle;
 *                                         maps count / VmRSS / VmSize before, while blocked, after unblock, after
 *                                         join, and after a second wave of N threads (reuse)
 *   spawnstk check NARGS NENV             exit 0 iff argv has NARGS extra args and env has MSTK_0..MSTK_{NENV-1}
 *
 * "thread" runs the spawn in a pthread that never calls sigaltstack (like a libuv/rayon/tokio thread in
 * a napi addon); "main" runs it on the initial thread.
 */
#define _GNU_SOURCE
#include <errno.h>
#include <pthread.h>
#include <sched.h>
#include <signal.h>
#include <spawn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/auxv.h>
#include <sys/syscall.h>
#include <sys/wait.h>
#include <unistd.h>

#ifndef AT_MINSIGSTKSZ
#define AT_MINSIGSTKSZ 51
#endif
#define NARGS 64
#define NENV 100
#define CANARY 0xA5
#define GUARD (64 * 1024)

extern char **environ;
static char self[4096];
static char **g_argv, **g_envp;
static int handled[] = {SIGHUP, SIGINT, SIGUSR1, SIGUSR2, SIGPIPE, SIGTERM, SIGWINCH, SIGCHLD};
#define NHANDLED (int)(sizeof handled / sizeof handled[0])

static void on_sig(int s) { (void)s; }

static void build_vectors(void) {
  g_argv = calloc(NARGS + 4, sizeof *g_argv);
  g_argv[0] = self; g_argv[1] = "check";
  static char na[16], ne[16];
  snprintf(na, sizeof na, "%d", NARGS); snprintf(ne, sizeof ne, "%d", NENV);
  g_argv[2] = na; g_argv[3] = ne;
  for (int i = 0; i < NARGS; i++) {
    g_argv[4 + i] = malloc(120);
    snprintf(g_argv[4 + i], 120, "arg%03d-%0100d", i, i);
  }
  int n = 0; while (environ[n]) n++;
  g_envp = calloc(n + NENV + 1, sizeof *g_envp);
  for (int i = 0; i < n; i++) g_envp[i] = environ[i];
  for (int i = 0; i < NENV; i++) {
    g_envp[n + i] = malloc(240);
    snprintf(g_envp[n + i], 240, "MSTK_%d=%0200d", i, i);
  }
  for (int i = 0; i < NHANDLED; i++) {
    struct sigaction sa = {0};
    sa.sa_handler = on_sig;
    sigaction(handled[i], &sa, 0);
  }
}

/* ---------- real posix_spawn ---------- */
static int use_fa;
static int real_once(void) {
  pid_t pid; int st;
  posix_spawn_file_actions_t fa;
  posix_spawn_file_actions_init(&fa);
  int rc = posix_spawn(&pid, self, use_fa ? &fa : 0, 0, g_argv, g_envp);
  posix_spawn_file_actions_destroy(&fa);
  if (rc) { fprintf(stderr, "posix_spawn: %s\n", strerror(rc)); return 2; }
  if (waitpid(pid, &st, 0) < 0) return 2;
  return WIFEXITED(st) ? WEXITSTATUS(st) : 128 + WTERMSIG(st);
}
struct real_job { int n, ok, bad, err, last_other; };
static int use_popen;
static int popen_once(void) {
  FILE *f = popen("echo ran", "r");
  if (!f) return 2;
  char line[64] = {0};
  int got = fgets(line, sizeof line, f) != 0;
  int st = pclose(f);
  if (got && !strcmp(line, "ran\n") && WIFEXITED(st) && WEXITSTATUS(st) == 0) return 0;
  fprintf(stderr, "popen: got=%d st=%#x\n", got, st);
  return WIFSIGNALED(st) ? 128 + WTERMSIG(st) : 3;
}
static void *real_thread(void *p) {
  struct real_job *j = p;
  for (int i = 0; i < j->n; i++) {
    int r = use_popen ? popen_once() : real_once();
    if (r == 0) j->ok++; else if (r == 3) j->bad++; else { j->err++; j->last_other = r; }
  }
  return 0;
}

/* ---------- musl-style child on a canary stack ---------- */
struct cargs { uintptr_t sp_min; long last_ret; int nsys; };
static struct cargs ca;

static inline long rsys(long n, long a, long b, long c, long d) {
  uintptr_t sp;
#if defined(__aarch64__)
  register long x8 __asm__("x8") = n;
  register long x0 __asm__("x0") = a;
  register long x1 __asm__("x1") = b;
  register long x2 __asm__("x2") = c;
  register long x3 __asm__("x3") = d;
  __asm__ volatile("mov %[sp], sp\n\tsvc #0" : "+r"(x0), [sp] "=&r"(sp) : "r"(x8), "r"(x1), "r"(x2), "r"(x3) : "memory");
  long ret = x0;
#elif defined(__x86_64__)
  long ret;
  register long r10 __asm__("r10") = d;
  __asm__ volatile("mov %%rsp, %[sp]\n\tsyscall" : "=a"(ret), [sp] "=&r"(sp) : "a"(n), "D"(a), "S"(b), "d"(c), "r"(r10) : "rcx", "r11", "memory");
#endif
  if (!ca.sp_min || sp < ca.sp_min) ca.sp_min = sp;
  ca.nsys++;
  return ret;
}

struct ksa { void *handler; unsigned long flags; void *restorer; unsigned long mask; };

static int child(void *unused) {
  (void)unused;
  struct ksa sa, old;
  for (int i = 0; i < NHANDLED; i++) {
    rsys(SYS_rt_sigaction, handled[i], 0, (long)&old, 8);
    memset(&sa, 0, sizeof sa); /* SIG_DFL */
    rsys(SYS_rt_sigaction, handled[i], (long)&sa, 0, 8);
  }
  unsigned long none = 0;
  rsys(SYS_rt_sigprocmask, SIG_SETMASK, (long)&none, 0, 8);
  ca.last_ret = rsys(SYS_execve, (long)self, (long)g_argv, (long)g_envp, 0);
  syscall(SYS_exit_group, 127);
  return 0;
}

static void copy_once(size_t size) {
  size_t total = GUARD + size;
  unsigned char *buf = aligned_alloc(4096, total + 4096);
  memset(buf, CANARY, total + 4096);
  unsigned char *top = buf + total;
  memset(&ca, 0, sizeof ca);
  sigset_t all, oldm; sigfillset(&all);
  pthread_sigmask(SIG_BLOCK, &all, &oldm); /* as musl's posix_spawn does */
  pid_t pid = clone(child, top, CLONE_VM | CLONE_VFORK | SIGCHLD, 0);
  pthread_sigmask(SIG_SETMASK, &oldm, 0);
  int st = 0;
  if (pid > 0) waitpid(pid, &st, 0);
  size_t low = 0; while (low < total && buf[low] == CANARY) low++;
  size_t depth = total - low;
  long trap = ca.sp_min ? (long)(ca.sp_min - (uintptr_t)(buf + low)) : -1;
  long child_frames = ca.sp_min ? (long)((uintptr_t)top - ca.sp_min) : -1;
  printf("copy size=%zu depth=%zu child_frames=%ld trap_bytes=%ld overflow=%ld nsys=%d exit=%d\n", size, depth,
         child_frames, trap, (long)depth - (long)size, ca.nsys, WIFEXITED(st) ? WEXITSTATUS(st) : 128 + WTERMSIG(st));
  free(buf);
}
static void *copy_thread(void *p) { copy_once(*(size_t *)p); return 0; }

/* ---------- lend cost ---------- */
static pthread_mutex_t lm = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t lc = PTHREAD_COND_INITIALIZER;
static int l_blocked, l_unblocked, l_phase;
static void lend_wait(int phase) { while (l_phase < phase) pthread_cond_wait(&lc, &lm); }
static void *lend_thread(void *p) {
  (void)p;
  /* every bit, as musl's posix_spawn, glibc's pthread_create and Go's runtime block (sigfillset leaves out
     libc-internal signals) */
  unsigned long all = ~0UL, old = 0;
  syscall(SYS_rt_sigprocmask, SIG_BLOCK, &all, &old, 8);
  pthread_mutex_lock(&lm); l_blocked++; pthread_cond_broadcast(&lc); lend_wait(1); pthread_mutex_unlock(&lm);
  syscall(SYS_rt_sigprocmask, SIG_SETMASK, &old, 0, 8);
  pthread_mutex_lock(&lm); l_unblocked++; pthread_cond_broadcast(&lc); lend_wait(2); pthread_mutex_unlock(&lm);
  return 0;
}
static void lend_report(const char *what) {
  char line[256]; long rss = -1, vsz = -1; int maps = 0;
  FILE *f = fopen("/proc/self/status", "r");
  while (f && fgets(line, sizeof line, f)) {
    if (!strncmp(line, "VmRSS:", 6)) rss = atol(line + 6);
    if (!strncmp(line, "VmSize:", 7)) vsz = atol(line + 7);
  }
  if (f) fclose(f);
  f = fopen("/proc/self/maps", "r");
  while (f && fgets(line, sizeof line, f)) if (strchr(line, '\n')) maps++;
  if (f) fclose(f);
  printf("lend %-14s maps=%d rss_kb=%ld vsz_kb=%ld\n", what, maps, rss, vsz);
}
static void lend_wave(int n, int report) {
  pthread_t *t = calloc(n, sizeof *t);
  l_blocked = l_unblocked = l_phase = 0;
  for (int i = 0; i < n; i++) pthread_create(&t[i], 0, lend_thread, 0);
  pthread_mutex_lock(&lm); while (l_blocked < n) pthread_cond_wait(&lc, &lm); pthread_mutex_unlock(&lm);
  if (report) lend_report("blocked");
  pthread_mutex_lock(&lm); l_phase = 1; pthread_cond_broadcast(&lc); while (l_unblocked < n) pthread_cond_wait(&lc, &lm); pthread_mutex_unlock(&lm);
  if (report) lend_report("unblocked");
  pthread_mutex_lock(&lm); l_phase = 2; pthread_cond_broadcast(&lc); pthread_mutex_unlock(&lm);
  for (int i = 0; i < n; i++) pthread_join(t[i], 0);
  free(t);
}

int main(int argc, char **argv) {
  if (argc >= 4 && !strcmp(argv[1], "check")) {
    int na = atoi(argv[2]), ne = atoi(argv[3]);
    if (argc - 4 != na) return 3;
    for (int i = 0; i < ne; i++) {
      char k[32]; snprintf(k, sizeof k, "MSTK_%d", i);
      if (!getenv(k)) return 3;
    }
    return 0;
  }
  ssize_t l = readlink("/proc/self/exe", self, sizeof self - 1);
  if (l < 0) return 2;
  self[l] = 0;
  if (argc >= 2 && !strcmp(argv[1], "info")) {
    printf("AT_MINSIGSTKSZ=%lu AT_HWCAP=%#lx AT_HWCAP2=%#lx MINSIGSTKSZ=%d SIGSTKSZ=%d\n", getauxval(AT_MINSIGSTKSZ),
           getauxval(AT_HWCAP), getauxval(AT_HWCAP2), (int)MINSIGSTKSZ, (int)SIGSTKSZ);
    stack_t ss; sigaltstack(0, &ss);
    printf("main-thread altstack flags=%d size=%zu\n", ss.ss_flags, (size_t)ss.ss_size);
    return 0;
  }
  if (argc >= 3 && !strcmp(argv[1], "lend")) {
    int n = atoi(argv[2]);
    lend_report("before");
    lend_wave(n, 1);
    lend_report("joined");
    lend_wave(n, 0);
    lend_report("second-wave");
    return 0;
  }
  if (argc < 4) { fprintf(stderr, "usage: see source\n"); return 2; }
  build_vectors();
  int thread = !strcmp(argv[2], "thread");
  use_fa = !strcmp(argv[1], "realfa");
  use_popen = !strcmp(argv[1], "popen");
  if (!strcmp(argv[1], "real") || use_fa || use_popen) {
    struct real_job j = {.n = atoi(argv[3])};
    if (thread) { pthread_t t; pthread_create(&t, 0, real_thread, &j); pthread_join(t, 0); }
    else real_thread(&j);
    printf("%s %s n=%d ok=%d missing_env_or_args=%d other=%d last_other_status=%d\n", argv[1], argv[2], j.n, j.ok, j.bad, j.err, j.last_other);
    return 0;
  }
  if (!strcmp(argv[1], "copy")) {
    size_t size = strtoul(argv[3], 0, 0);
    if (thread) { pthread_t t; pthread_create(&t, 0, copy_thread, &size); pthread_join(t, 0); }
    else copy_once(size);
    return 0;
  }
  return 2;
}
