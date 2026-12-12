/* Is Landlock available? landlock_create_ruleset(NULL, 0, LANDLOCK_CREATE_RULESET_VERSION) returns the ABI version. */
#include <errno.h>
#include <stdio.h>
#include <string.h>
#include <sys/syscall.h>
#include <unistd.h>
int main(void) {
  long r = syscall(444 /* landlock_create_ruleset */, NULL, 0, 1U << 0);
  if (r < 0) printf("landlock_create_ruleset(VERSION): errno %d %s\n", errno, strerror(errno));
  else printf("landlock ABI version %ld\n", r);
  return 0;
}
