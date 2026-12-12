/* Target for exe-race. `firstout`: write "R" to stdout at once, then read stdin to EOF and exit 0.
 * `firstout --id`: print "firstout-id" and exit 0 (used by exec through /proc/<pid>/exe). */
#include <string.h>
#include <unistd.h>
int main(int argc, char **argv) {
  if (argc > 1 && !strcmp(argv[1], "--id")) { (void)!write(1, "firstout-id\n", 12); return 0; }
  (void)!write(1, "R", 1);
  char b[64];
  while (read(0, b, sizeof b) > 0) {}
  return 0;
}
