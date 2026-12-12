/* Variant of findings/B6-freed-altstack.c for old glibc: glibc 2.28's thread exit makes no trapped syscall, so the
   original repro doesn't fire there. This thread makes one itself (openat, traced by fspy) after freeing its
   alternate stack without SS_DISABLE. NEW1 (no #1106): the kernel delivers SIGSYS on the freed stack -> SIGSEGV. */
#include <fcntl.h>
#include <pthread.h>
#include <signal.h>
#include <stdio.h>
#include <sys/mman.h>
#include <unistd.h>

static void *thread_main(void *arg) {
    size_t size = 256 * 1024;
    void *stack = mmap(NULL, size, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    stack_t ss = {.ss_sp = stack, .ss_size = size, .ss_flags = 0};
    sigaltstack(&ss, NULL);
    munmap(stack, size);
    int fd = open("/etc/hostname", O_RDONLY);
    if (fd >= 0) close(fd);
    return arg;
}

int main(void) {
    pthread_t thread;
    pthread_create(&thread, NULL, thread_main, NULL);
    pthread_join(thread, NULL);
    puts("ok");
    return 0;
}
