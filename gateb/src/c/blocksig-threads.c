/* blocksig-threads N FILE: N threads each block every signal, make a trapped call (open + read FILE), then idle
   until the main thread has measured the peak (/proc/self/maps lines, VmRSS, VmHWM) and releases them; then they
   exit (glibc's thread exit makes more trapped calls with all signals still blocked). NEW3's #1117 lends such a thread
   one of the runtime's alternate stacks. Output: threads, ok, maps, rss_kb, hwm_kb, maps_after (after the joins). */
#include <fcntl.h>
#include <pthread.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

static pthread_mutex_t mu = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t cv = PTHREAD_COND_INITIALIZER;
static int ready, ok, go;
static const char *file;

static int maps_lines(void) {
    FILE *f = fopen("/proc/self/maps", "r");
    int n = 0, c;
    if (!f) return -1;
    while ((c = fgetc(f)) != EOF) n += c == '\n';
    fclose(f);
    return n;
}

static long status_kb(const char *key) {
    FILE *f = fopen("/proc/self/status", "r");
    char line[256];
    long v = -1;
    size_t k = strlen(key);
    if (!f) return -1;
    while (fgets(line, sizeof line, f))
        if (!strncmp(line, key, k) && line[k] == ':') { v = atol(line + k + 1); break; }
    fclose(f);
    return v;
}

static void *thread_main(void *arg) {
    sigset_t all;
    char buf[16];
    sigfillset(&all);
    pthread_sigmask(SIG_SETMASK, &all, NULL);
    int fd = open(file, O_RDONLY | O_CLOEXEC);
    ssize_t n = fd >= 0 ? read(fd, buf, sizeof buf) : -1;
    if (fd >= 0) close(fd);
    pthread_mutex_lock(&mu);
    if (n > 0) ok++;
    ready++;
    pthread_cond_broadcast(&cv);
    while (!go) pthread_cond_wait(&cv, &mu);
    pthread_mutex_unlock(&mu);
    return arg;
}

int main(int argc, char **argv) {
    if (argc < 3) { fprintf(stderr, "usage: %s N FILE\n", argv[0]); return 2; }
    int n = atoi(argv[1]);
    file = argv[2];
    pthread_t *t = calloc(n, sizeof *t);
    for (int i = 0; i < n; i++)
        if (pthread_create(&t[i], NULL, thread_main, NULL)) { perror("pthread_create"); return 1; }
    pthread_mutex_lock(&mu);
    while (ready < n) pthread_cond_wait(&cv, &mu);
    pthread_mutex_unlock(&mu);
    int maps = maps_lines();
    long rss = status_kb("VmRSS"), hwm = status_kb("VmHWM");
    pthread_mutex_lock(&mu);
    go = 1;
    pthread_cond_broadcast(&cv);
    pthread_mutex_unlock(&mu);
    for (int i = 0; i < n; i++) pthread_join(t[i], NULL);
    printf("threads=%d\nok=%d\nmaps=%d\nrss_kb=%ld\nhwm_kb=%ld\nmaps_after=%d\n", n, ok, maps, rss, hwm, maps_lines());
    return 0;
}
