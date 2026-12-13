#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <fcntl.h>
#include <errno.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <linux/limits.h>

static void rl(const char *p) {
    char buf[PATH_MAX]; ssize_t n = readlink(p, buf, sizeof buf - 1);
    if (n < 0) printf("readlink(%s) = -1 %s\n", p, strerror(errno));
    else { buf[n] = 0; printf("readlink(%s) = %s\n", p, buf); }
}
static void rlat(int dirfd, const char *p, const char *label) {
    char buf[PATH_MAX]; ssize_t n = readlinkat(dirfd, p, buf, sizeof buf - 1);
    if (n < 0) printf("readlinkat(%s) = -1 %s\n", label, strerror(errno));
    else { buf[n] = 0; printf("readlinkat(%s) = %s\n", label, buf); }
}
static void st(const char *p) {
    struct stat s;
    if (stat(p, &s) < 0) printf("stat(%s) = -1 %s\n", p, strerror(errno));
    else printf("stat(%s): ino=%lu size=%ld\n", p, (unsigned long)s.st_ino, (long)s.st_size);
}
static void op(const char *p) {
    int fd = open(p, O_RDONLY | O_CLOEXEC);
    if (fd < 0) { printf("open(%s) = -1 %s\n", p, strerror(errno)); return; }
    struct stat s; fstat(fd, &s);
    unsigned char hdr[20] = {0}; pread(fd, hdr, sizeof hdr, 0);
    char fdl[64], buf[PATH_MAX]; snprintf(fdl, sizeof fdl, "/proc/self/fd/%d", fd);
    ssize_t n = readlink(fdl, buf, sizeof buf - 1); buf[n > 0 ? n : 0] = 0;
    printf("open(%s): ino=%lu size=%ld e_type=%d fdpath=%s\n", p, (unsigned long)s.st_ino, (long)s.st_size, hdr[16], buf);
    close(fd);
}
int main(int argc, char **argv) {
    char pidexe[64], tidexe[64], tasks[96];
    snprintf(pidexe, sizeof pidexe, "/proc/%d/exe", getpid());
    snprintf(tidexe, sizeof tidexe, "/proc/self/task/%ld/exe", (long)syscall(SYS_gettid));
    rl("/proc/self/exe"); rl(pidexe); rl("/proc/thread-self/exe"); rl(tidexe); rl("//proc/self/exe");
    int procself = open("/proc/self", O_RDONLY | O_DIRECTORY);
    rlat(procself, "exe", "fd(/proc/self), \"exe\"");
    int exepath = open("/proc/self/exe", O_PATH | O_NOFOLLOW);
    rlat(exepath, "", "O_PATH|O_NOFOLLOW fd, \"\"");
    char *rp = realpath("/proc/self/exe", NULL); printf("realpath(/proc/self/exe) = %s\n", rp ? rp : strerror(errno));
    st(argv[0][0] == 0x2f ? argv[0] : "/proc/self/exe");
    st("/proc/self/exe"); st(pidexe);
    op("/proc/self/exe"); op(pidexe);
    printf("access(/proc/self/exe, X_OK) = %d\n", access("/proc/self/exe", X_OK));
    return 0;
}
