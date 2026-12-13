#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <fcntl.h>
#include <sys/wait.h>
#include <sys/mman.h>
#include <sys/sendfile.h>
#include <sys/stat.h>
extern char **environ;
int main(int argc, char **argv) {
    if (argc > 1 && strcmp(argv[1], "child") == 0) { printf("  child ok (%s)\n", argv[2]); return 0; }
    const char *modes[] = {"proc-self-exe", "proc-pid-exe", "proc-thread-self-exe", "fexecve-proc-self-exe", "memfd-copy-fexecve"};
    for (int m = 0; m < 5; m++) {
        fflush(stdout);
        pid_t pid = fork();
        if (pid == 0) {
            char *args[] = {argv[0], "child", (char *)modes[m], NULL};
            char p[64];
            switch (m) {
            case 0: execve("/proc/self/exe", args, environ); break;
            case 1: snprintf(p, sizeof p, "/proc/%d/exe", getpid()); execve(p, args, environ); break;
            case 2: execve("/proc/thread-self/exe", args, environ); break;
            case 3: { int fd = open("/proc/self/exe", O_RDONLY | O_CLOEXEC); fexecve(fd, args, environ); break; }
            case 4: { int src = open("/proc/self/exe", O_RDONLY | O_CLOEXEC); struct stat st; fstat(src, &st);
                      int mfd = memfd_create("clone", MFD_CLOEXEC); sendfile(mfd, src, NULL, st.st_size);
                      fexecve(mfd, args, environ); break; }
            }
            perror("exec"); _exit(127);
        }
        int st; waitpid(pid, &st, 0);
        printf("%-24s -> %s %d\n", modes[m], WIFSIGNALED(st) ? "signal" : "exit", WIFSIGNALED(st) ? WTERMSIG(st) : WEXITSTATUS(st));
    }
}
