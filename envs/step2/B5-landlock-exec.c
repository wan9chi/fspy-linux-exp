// Minimal Landlock exec restriction (like Lingwcy/eta's sandbox launcher): allow EXECUTE/READ only beneath the
// given directories, set NO_NEW_PRIVS, restrict self, then execv the command.
// usage: landlock-exec DIR[:DIR...] -- CMD [ARGS...]
#define _GNU_SOURCE
#include <fcntl.h>
#include <linux/landlock.h>
#include <stdio.h>
#include <string.h>
#include <sys/prctl.h>
#include <sys/syscall.h>
#include <unistd.h>
int main(int argc, char **argv) {
  if (argc < 4 || strcmp(argv[2], "--")) { fprintf(stderr, "usage\n"); return 2; }
  struct landlock_ruleset_attr ra = { .handled_access_fs = LANDLOCK_ACCESS_FS_EXECUTE | LANDLOCK_ACCESS_FS_READ_FILE | LANDLOCK_ACCESS_FS_READ_DIR };
  int rs = syscall(SYS_landlock_create_ruleset, &ra, sizeof ra, 0);
  if (rs < 0) { perror("landlock_create_ruleset"); return 3; }
  char *dirs = strdup(argv[1]);
  for (char *d = strtok(dirs, ":"); d; d = strtok(NULL, ":")) {
    int fd = open(d, O_PATH | O_CLOEXEC);
    if (fd < 0) { perror(d); return 3; }
    struct landlock_path_beneath_attr pb = { .allowed_access = ra.handled_access_fs, .parent_fd = fd };
    if (syscall(SYS_landlock_add_rule, rs, LANDLOCK_RULE_PATH_BENEATH, &pb, 0)) { perror("landlock_add_rule"); return 3; }
    close(fd);
  }
  if (prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0)) { perror("no_new_privs"); return 3; }
  if (syscall(SYS_landlock_restrict_self, rs, 0)) { perror("landlock_restrict_self"); return 3; }
  execv(argv[3], &argv[3]);
  perror("execv");
  return 1;
}
