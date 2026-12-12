/* Traced observer racing a traced child's exe link. usage: exe-race N TARGET
 * Per iteration: fork+exec TARGET (firstout); from the fork on, look up /proc/<pid>/exe in a tight loop until the
 * child's first output arrives; afterwards check readlink, task readlink, readlinkat via a /proc/<pid> dirfd, stat,
 * open, and (every 10th iteration) exec through the link. Prints counts. */
#include "common.h"
static char tpath[4096], mypath[4096];
static struct stat tst;

static char classify(const char *p) {
  if (!strcmp(p, tpath)) return 'T';
  if (!strcmp(p, mypath)) return 'S';
  const char *b = strrchr(p, '/');
  if (b && !strncmp(b + 1, "fspy_preload_", 13)) return 'L';
  return 'O';
}
static char rl(const char *path, int dirfd) {
  char b[4096]; ssize_t n = dirfd >= 0 ? readlinkat(dirfd, path, b, sizeof b - 1) : readlink(path, b, sizeof b - 1);
  if (n < 0) return 'E';
  b[n] = 0; return classify(b);
}

int main(int argc, char **argv) {
  if (argc != 3) { fprintf(stderr, "usage\n"); return 2; }
  int n = atoi(argv[1]);
  if (!realpath(argv[2], tpath) || stat(tpath, &tst)) { perror("target"); return 2; }
  ssize_t m = readlink("/proc/self/exe", mypath, sizeof mypath - 1); if (m > 0) mypath[m] = 0;
  long launcher_iters = 0, launcher_samples = 0, other_pre = 0, timeouts = 0;
  long viol[6] = {0}; long exec_ok = 0, exec_tries = 0;
  uint64_t max_window = 0, sum_window = 0;
  for (int k = 0; k < n; k++) {
    int out[2], in[2];
    if (pipe(out) || pipe(in)) { perror("pipe"); return 3; }
    pid_t pid = fork();
    if (pid == 0) {
      dup2(out[1], 1); dup2(in[0], 0); close(out[0]); close(in[1]);
      execl(tpath, "firstout", (char *)NULL); _exit(127);
    }
    close(out[1]); close(in[0]);
    fcntl(out[0], F_SETFL, O_NONBLOCK);
    char link[64]; snprintf(link, sizeof link, "/proc/%d/exe", (int)pid);
    uint64_t t0 = now_ns(), first_l = 0, first_t = 0; int seenl = 0;
    for (;;) {
      char c = rl(link, -1);
      uint64_t t = now_ns();
      if (c == 'L') { launcher_samples++; if (!seenl) { seenl = 1; first_l = t; } }
      else if (c == 'T') { if (!first_t) first_t = t; }
      else if (c == 'O') other_pre++;
      char x; ssize_t r = read(out[0], &x, 1);
      if (r == 1) break;
      if (t - t0 > 20000000000ull) { timeouts++; break; }
    }
    uint64_t t_out = now_ns();
    if (seenl) {
      launcher_iters++;
      uint64_t end = first_t && first_t > first_l ? first_t : t_out;
      uint64_t w = end - first_l; sum_window += w; if (w > max_window) max_window = w;
    }
    /* after the first output: every lookup must name the program */
    char tl[64]; snprintf(tl, sizeof tl, "/proc/%d/task/%d/exe", (int)pid, (int)pid);
    char dir[64]; snprintf(dir, sizeof dir, "/proc/%d", (int)pid);
    for (int j = 0; j < 20; j++) {
      if (rl(link, -1) != 'T') viol[0]++;
      if (rl(tl, -1) != 'T') viol[1]++;
      int dfd = open(dir, O_PATH | O_DIRECTORY | O_CLOEXEC);
      if (dfd < 0 || rl("exe", dfd) != 'T') viol[2]++;
      if (dfd >= 0) close(dfd);
      struct stat st;
      if (stat(link, &st) || st.st_ino != tst.st_ino || st.st_dev != tst.st_dev) viol[3]++;
      int fd = open(link, O_RDONLY | O_CLOEXEC);
      char mg[4] = {0};
      if (fd < 0 || read(fd, mg, 4) != 4 || memcmp(mg, "\177ELF", 4) || fstat(fd, &st) || st.st_ino != tst.st_ino) viol[4]++;
      if (fd >= 0) close(fd);
    }
    if (k % 10 == 0) {
      exec_tries++;
      int p2[2]; if (pipe(p2)) return 3;
      pid_t g = fork();
      if (g == 0) { dup2(p2[1], 1); close(p2[0]); execl(link, "firstout", "--id", (char *)NULL); _exit(127); }
      close(p2[1]);
      char b[64] = {0}; ssize_t got = 0, r;
      while ((r = read(p2[0], b + got, sizeof b - 1 - got)) > 0) got += r;
      close(p2[0]);
      int st; waitpid(g, &st, 0);
      if (WIFEXITED(st) && WEXITSTATUS(st) == 0 && !strcmp(b, "firstout-id\n")) exec_ok++; else viol[5]++;
    }
    close(in[1]); close(out[0]);
    int st; waitpid(pid, &st, 0);
  }
  printf("iterations=%d\n", n);
  printf("pre_output_timeouts=%ld\n", timeouts);
  printf("violations_after_output readlink=%ld task_readlink=%ld dirfd_readlinkat=%ld stat=%ld open=%ld exec=%ld\n",
         viol[0], viol[1], viol[2], viol[3], viol[4], viol[5]);
  printf("exec_through_ok=%ld/%ld\n", exec_ok, exec_tries);
  fprintf(stderr, "INFO launcher_seen_iters=%ld launcher_samples=%ld other_pre=%ld launcher_window_max_us=%.1f launcher_window_mean_us=%.1f\n",
          launcher_iters, launcher_samples, other_pre, max_window / 1000.0,
          launcher_iters ? sum_window / 1000.0 / launcher_iters : 0.0);
  return 0;
}
