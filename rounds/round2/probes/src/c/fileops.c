/* A fixed set of file operations in the current directory, for the mechanism matrix.
 * Tries openat2 and faccessat2 first and falls back on ENOSYS (old kernels), like modern libcs and runtimes. */
#include "common.h"
#include <dirent.h>
#include <sys/syscall.h>
#ifndef SYS_openat2
#define SYS_openat2 437
#endif
#ifndef SYS_faccessat2
#define SYS_faccessat2 439
#endif
struct oh { unsigned long long flags, mode, resolve; };
static int ok, fails; static char fallbacks[128] = "";
#define CHECK(x) do { if (x) ok++; else { fails++; fprintf(stderr, "fileops: %s failed: %s\n", #x, strerror(errno)); } } while (0)
int main(int argc, char **argv) {
  const char *tag = argc > 1 ? argv[1] : "fileops";
  mkdir("fo", 0755);
  CHECK(mkdir("fo/sub", 0755) == 0 || errno == EEXIST);
  int fd = open("fo/a.txt", O_WRONLY | O_CREAT | O_TRUNC, 0644); CHECK(fd >= 0);
  CHECK(write(fd, "hello\n", 6) == 6); close(fd);
  struct oh h = {O_RDONLY | O_CLOEXEC, 0, 0};
  fd = (int)syscall(SYS_openat2, AT_FDCWD, "fo/a.txt", &h, sizeof h);
  if (fd < 0 && errno == ENOSYS) { strcat(fallbacks, "openat2->openat "); fd = openat(AT_FDCWD, "fo/a.txt", O_RDONLY | O_CLOEXEC); }
  char b[16]; CHECK(fd >= 0 && read(fd, b, sizeof b) == 6); if (fd >= 0) close(fd);
  struct stat st; CHECK(stat("fo/a.txt", &st) == 0);
  CHECK(symlink("a.txt", "fo/l") == 0 || errno == EEXIST);
  CHECK(lstat("fo/l", &st) == 0);
  char l[64]; CHECK(readlink("fo/l", l, sizeof l) == 5);
  CHECK(access("fo/a.txt", R_OK) == 0);
  long r = syscall(SYS_faccessat2, AT_FDCWD, "fo/a.txt", R_OK, AT_EACCESS);
  if (r < 0 && errno == ENOSYS) { strcat(fallbacks, "faccessat2->faccessat "); r = faccessat(AT_FDCWD, "fo/a.txt", R_OK, 0); }
  CHECK(r == 0);
  int dfd = open("fo", O_RDONLY | O_DIRECTORY | O_CLOEXEC); CHECK(dfd >= 0);
  CHECK(fstatat(dfd, "a.txt", &st, 0) == 0);
  fd = openat(dfd, "a.txt", O_RDONLY | O_CLOEXEC); CHECK(fd >= 0); if (fd >= 0) close(fd);
  DIR *d = opendir("fo"); int ents = 0; struct dirent *e;
  while (d && (e = readdir(d))) ents++;
  CHECK(d && ents >= 4); if (d) closedir(d);
  CHECK(rename("fo/a.txt", "fo/b.txt") == 0);
  CHECK(link("fo/b.txt", "fo/c.txt") == 0 || errno == EEXIST);
  CHECK(open("fo/missing", O_RDONLY) < 0 && errno == ENOENT);
  CHECK(stat("fo/missing-too", &st) < 0);
  unlink("fo/c.txt"); unlink("fo/l"); rename("fo/b.txt", "fo/a.txt"); close(dfd);
  printf("%s ok=%d fails=%d\n", tag, ok, fails);
  if (fallbacks[0]) fprintf(stderr, "fileops fallbacks: %s\n", fallbacks);
  return fails ? 1 : 0;
}
