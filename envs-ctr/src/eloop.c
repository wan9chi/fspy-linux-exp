/* execveat(AT_SYMLINK_NOFOLLOW) on a symlink must fail with ELOOP; on a regular file it must run. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <sys/syscall.h>
#include <sys/wait.h>
#include <unistd.h>
static void try(const char *path) {
    pid_t pid = fork();
    if (pid == 0) {
        char *argv[] = {(char *)path, NULL}, *envp[] = {NULL};
        syscall(SYS_execveat, AT_FDCWD, path, argv, envp, AT_SYMLINK_NOFOLLOW);
        printf("execveat(%s, NOFOLLOW) = -1 %s\n", path, strerrorname_np(errno));
        fflush(stdout); _exit(111);
    }
    int st; waitpid(pid, &st, 0);
    if (WIFEXITED(st) && WEXITSTATUS(st) != 111) printf("execveat(%s, NOFOLLOW) ran, exit %d\n", path, WEXITSTATUS(st));
}
int main(int argc, char **argv) { for (int i = 1; i < argc; i++) try(argv[i]); return 0; }
