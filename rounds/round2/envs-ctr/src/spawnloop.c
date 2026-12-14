#define _GNU_SOURCE
#include <errno.h>
#include <pthread.h>
#include <signal.h>
#include <spawn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/wait.h>
#include <unistd.h>
#include <sys/mman.h>
extern char **environ;

static long count_maps(void) {
  FILE *f = fopen("/proc/self/maps", "r");
  if (!f) return -1;
  int c; long n = 0;
  while ((c = fgetc(f)) != EOF) if (c == '\n') n++;
  fclose(f);
  return n;
}
static long status_kb(const char *key) {
  FILE *f = fopen("/proc/self/status", "r");
  char line[256]; long v = -1; size_t k = strlen(key);
  while (fgets(line, sizeof line, f)) if (!strncmp(line, key, k)) v = atol(line + k);
  fclose(f);
  return v;
}
static void report(int i) {
  printf("spawns=%d maps=%ld VmSize_kB=%ld VmRSS_kB=%ld\n", i, count_maps(), status_kb("VmSize:"), status_kb("VmRSS:"));
  fflush(stdout);
}
static int n;
static const char *prog;
static void *loop(void *unused) {
  (void)unused;
  int spawnp = getenv("SPAWNP") != NULL;
  report(0);
  for (int i = 1; i <= n; i++) {
    pid_t pid;
    char *args[] = {(char *)prog, NULL};
    int r = spawnp ? posix_spawnp(&pid, prog, NULL, NULL, args, environ)
                   : posix_spawn(&pid, prog, NULL, NULL, args, environ);
    if (r) { fprintf(stderr, "spawn %d failed: %s\n", i, strerror(r)); report(i - 1); exit(1); }
    int st;
    if (waitpid(pid, &st, 0) < 0) { perror("waitpid"); exit(1); }
    if (!WIFEXITED(st) || WEXITSTATUS(st) != 0) {
      fprintf(stderr, "spawn %d: child status 0x%x (signal %d)\n", i, st, WIFSIGNALED(st) ? WTERMSIG(st) : 0);
      report(i); exit(2);
    }
    if (i == 1 || i == 10 || i == 100 || i % 1000 == 0 || i == n) report(i);
  }
  return NULL;
}

static void fill_maps(long target) {
  long have = count_maps(), made = 0;
  while (have + made < target) {
    void *p = mmap(NULL, 4096, (made & 1) ? PROT_READ : PROT_NONE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    if (p == MAP_FAILED) { perror("fill mmap"); break; }
    made++;
  }
  fprintf(stderr, "filled: maps now %ld\n", count_maps());
}
static void on_signal(int sig) { (void)sig; }
int main(int argc, char **argv) {
  if (getenv("HANDLER")) signal(SIGINT, on_signal);
  if (getenv("FILL_MAPS")) fill_maps(atol(getenv("FILL_MAPS")));
  n = atoi(argv[1]);
  prog = argc > 2 ? argv[2] : "/bin/true";
  if (getenv("THREAD")) {
    pthread_t t;
    pthread_attr_t a;
    pthread_attr_init(&a);
    int err = pthread_create(&t, &a, loop, NULL);
    if (err) { fprintf(stderr, "pthread_create: %s\n", strerror(err)); return 1; }
    pthread_join(t, NULL);
  } else {
    loop(NULL);
  }
  return 0;
}
