/* Program for odd paths: prints its comm, the length of AT_EXECFN, whether /proc/self/exe equals AT_EXECFN's
 * realpath, and reads data.txt next to itself. */
#include "common.h"
#include <sys/auxv.h>
int main(void) {
  char self[4200]; ssize_t m = readlink("/proc/self/exe", self, sizeof self - 1); if (m <= 0) { perror("exe"); return 3; } self[m] = 0;
  const char *execfn = (const char *)getauxval(AT_EXECFN);
  char comm[64] = "?"; int fd = open("/proc/self/comm", O_RDONLY);
  if (fd >= 0) { ssize_t n = read(fd, comm, sizeof comm - 1); if (n > 0) comm[n - 1] = 0; close(fd); }
  char data[4300]; snprintf(data, sizeof data, "%s", self); *strrchr(data, '/') = 0; strcat(data, "/data.txt");
  fd = open(data, O_RDONLY); char b[16] = {0};
  int ok = fd >= 0 && read(fd, b, sizeof b - 1) > 0; if (fd >= 0) close(fd);
  printf("comm=%s long_path=%d exe_eq_execfn=%d data=%s\n", comm, strlen(self) >= 3990,
         execfn && !strcmp(execfn, self), ok ? b : "MISSING");
  return ok ? 0 : 4;
}
