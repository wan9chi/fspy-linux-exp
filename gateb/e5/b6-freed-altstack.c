/* A thread installs an alternate signal stack, then frees it without SS_DISABLE before exiting, as a per-thread
   TLS destructor does. No signal arrives after the free, so the program is fine untracked and under main. Under new,
   glibc's thread exit calls rt_sigprocmask, which the filter traps: the kernel puts the SIGSYS frame on the freed
   stack, fails, and kills the process with SIGSEGV (SI_KERNEL). */
#include <pthread.h>
#include <signal.h>
#include <stdio.h>
#include <sys/mman.h>

static void *thread_main(void *arg) {
    size_t size = 256 * 1024;
    void *stack = mmap(NULL, size, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    stack_t ss = {.ss_sp = stack, .ss_size = size, .ss_flags = 0};
    sigaltstack(&ss, NULL);
    munmap(stack, size);
    return arg;
}

int main(void) {
    pthread_t thread;
    pthread_create(&thread, NULL, thread_main, NULL);
    pthread_join(thread, NULL);
    puts("ok");
    return 0;
}
