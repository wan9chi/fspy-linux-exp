/* /proc/self/auxv vs getauxval, and stat startcode/startstack against maps. Prints one line per check. */
#include "common.h"
#include <elf.h>
#include <sys/auxv.h>
#ifndef AT_MINSIGSTKSZ
#define AT_MINSIGSTKSZ 51
#endif
#ifndef AT_HWCAP2
#define AT_HWCAP2 26
#endif
static const struct { unsigned long t; const char *n; int str; } K[] = {
  {AT_PHDR, "AT_PHDR", 0}, {AT_PHENT, "AT_PHENT", 0}, {AT_PHNUM, "AT_PHNUM", 0}, {AT_PAGESZ, "AT_PAGESZ", 0},
  {AT_BASE, "AT_BASE", 0}, {AT_FLAGS, "AT_FLAGS", 0}, {AT_ENTRY, "AT_ENTRY", 0}, {AT_UID, "AT_UID", 0},
  {AT_EUID, "AT_EUID", 0}, {AT_GID, "AT_GID", 0}, {AT_EGID, "AT_EGID", 0}, {AT_PLATFORM, "AT_PLATFORM", 1},
  {AT_HWCAP, "AT_HWCAP", 0}, {AT_HWCAP2, "AT_HWCAP2", 0}, {AT_CLKTCK, "AT_CLKTCK", 0}, {AT_SECURE, "AT_SECURE", 0},
  {AT_RANDOM, "AT_RANDOM", 0}, {AT_EXECFN, "AT_EXECFN", 1}, {AT_SYSINFO_EHDR, "AT_SYSINFO_EHDR", 0},
  {AT_MINSIGSTKSZ, "AT_MINSIGSTKSZ", 0},
};
static int stat_fields(unsigned long *startcode, unsigned long *endcode, unsigned long *startstack) {
  char b[2048]; int fd = open("/proc/self/stat", O_RDONLY); if (fd < 0) return -1;
  ssize_t n = read(fd, b, sizeof b - 1); close(fd); if (n <= 0) return -1; b[n] = 0;
  char *p = strrchr(b, ')'); if (!p) return -1; p += 2;
  /* p is field 3 */
  unsigned long v[60] = {0}; int f = 3;
  for (char *tok = strtok(p, " "); tok && f < 60; tok = strtok(NULL, " "), f++) v[f] = strtoul(tok, NULL, 10);
  *startcode = v[26]; *endcode = v[27]; *startstack = v[28];
  return 0;
}
/* Finds the maps line containing addr: returns the path column (or "" ) in out. */
static int maps_find(unsigned long addr, char *out, size_t outsz) {
  FILE *f = fopen("/proc/self/maps", "r"); if (!f) return -1;
  char l[8192]; int found = -1;
  while (fgets(l, sizeof l, f)) {
    unsigned long s, e; char perms[8]; unsigned long off; char dev[16]; unsigned long ino; int pos = 0;
    if (sscanf(l, "%lx-%lx %7s %lx %15s %lu %n", &s, &e, perms, &off, dev, &ino, &pos) < 6) continue;
    if (addr >= s && addr < e) {
      char *path = l + pos; path[strcspn(path, "\n")] = 0;
      snprintf(out, outsz, "%s", path); found = 0; break;
    }
  }
  fclose(f); return found;
}
int main(void) {
  int fd = open("/proc/self/auxv", O_RDONLY); if (fd < 0) { perror("auxv"); return 2; }
  unsigned long buf[1024]; ssize_t n = read(fd, buf, sizeof buf); close(fd);
  int bad = 0;
  for (size_t k = 0; k < sizeof K / sizeof K[0]; k++) {
    unsigned long pv = 0; int pres = 0;
    for (ssize_t i = 0; i + 1 < n / (ssize_t)sizeof(unsigned long); i += 2) {
      if (buf[i] == AT_NULL) break;
      if (buf[i] == K[k].t) { pv = buf[i + 1]; pres = 1; }
    }
    errno = 0; unsigned long gv = getauxval(K[k].t); int gpres = !(gv == 0 && errno == ENOENT);
    const char *res;
    if (!pres && !gpres) res = "absent";
    else if (pres != gpres) res = "presence-differs";
    else if (pv == gv) res = "equal";
    else if (K[k].str && pv && gv && !strcmp((char *)pv, (char *)gv)) res = "equal-string";
    else res = "DIFFERENT";
    if (!strcmp(res, "DIFFERENT") || !strcmp(res, "presence-differs")) bad++;
    printf("%s %s\n", K[k].n, res);
  }
  const char *execfn = (const char *)getauxval(AT_EXECFN);
  const char *b = execfn ? strrchr(execfn, '/') : NULL;
  printf("AT_EXECFN basename=%s\n", b ? b + 1 : execfn ? execfn : "(null)");
  unsigned long sc = 0, ec = 0, ss = 0; char path[8192], self[4096] = "";
  ssize_t m = readlink("/proc/self/exe", self, sizeof self - 1); if (m > 0) self[m] = 0;
  if (stat_fields(&sc, &ec, &ss)) { printf("stat unreadable\n"); return 3; }
  if (maps_find(ss, path, sizeof path)) printf("startstack_mapping=none\n");
  else printf("startstack_mapping=%s\n", path[0] ? path : "(anon)");
  if (maps_find(sc, path, sizeof path)) printf("startcode_mapping=none\n");
  else printf("startcode_mapping=%s\n", !strcmp(path, self) ? "self-exe" : path[0] ? "other" : "(anon)");
  printf("endcode_gt_startcode=%d\n", ec > sc);
  printf("auxv_mismatches=%d\n", bad);
  return 0;
}
