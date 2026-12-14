/* A glibc-linked program that reaches the kernel the way Bun does: it opens
 * and reads a file, and lists a directory, through syscall(2) alone, never
 * through open(3), read(3), opendir(3) or readdir(3). */
#define _GNU_SOURCE
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <sys/syscall.h>
#include <unistd.h>

struct linux_dirent64 {
  unsigned long long d_ino;
  long long d_off;
  unsigned short d_reclen;
  unsigned char d_type;
  char d_name[];
};

int main(int argc, char **argv) {
  if (argc != 3) return 2;
  char buf[4096];

  long fd = syscall(SYS_openat, AT_FDCWD, argv[1], O_RDONLY | O_CLOEXEC);
  if (fd < 0) return 3;
  long n = syscall(SYS_read, fd, buf, sizeof buf - 1);
  if (n < 0) return 4;
  buf[n] = 0;
  syscall(SYS_close, fd);
  printf("read: %s", buf);

  long dfd = syscall(SYS_openat, AT_FDCWD, argv[2], O_RDONLY | O_DIRECTORY | O_CLOEXEC);
  if (dfd < 0) return 5;
  printf("listed:");
  for (;;) {
    long got = syscall(SYS_getdents64, dfd, buf, sizeof buf);
    if (got < 0) return 6;
    if (got == 0) break;
    for (long off = 0; off < got;) {
      struct linux_dirent64 *entry = (struct linux_dirent64 *)(buf + off);
      if (strcmp(entry->d_name, ".") != 0 && strcmp(entry->d_name, "..") != 0)
        printf(" %s", entry->d_name);
      off += entry->d_reclen;
    }
  }
  printf("\n");
  syscall(SYS_close, dfd);
  return 0;
}
