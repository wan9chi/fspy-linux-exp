#!/bin/bash
# Gate B probe suite on a GitHub-hosted runner (used by .github/workflows/gateb-x86.yml). Paths come from the
# environment: GATEB_BIN (fspy-cli-<mode> builds), GATEB_WORK (work dir and TMPDIR, exec-allowed local disk),
# GATEB_OUT (results). MODES, ONLY, SKIP, KEEP (non-empty: keep run dirs, copy their logs and CSVs), CPUS, PERPR (probe list for the per-PR attribution pass; '' = none) optional.
# The per-PR pass runs untracked,pr13,pr14,pr15 on PERPR plus every probe whose NEW2 verdict is FAIL or ERROR.
set -u
here=$(cd "$(dirname "$0")" && pwd)
: "${GATEB_BIN:?}" "${GATEB_WORK:?}" "${GATEB_OUT:?}"
MODES=${MODES:-untracked,main,new1,new2}
CPUS=${CPUS:-0-$(($(nproc) - 1))}
export TMPDIR="$GATEB_WORK/tmpdir"
mkdir -p "$TMPDIR" "$GATEB_OUT"
M="$GATEB_OUT/machine.txt"
{
  echo "== uname"; uname -a
  echo "== os"; grep -E '^(PRETTY_NAME|VERSION_ID)=' /etc/os-release
  echo "== libc"; ldd --version 2>&1 | head -1
  echo "== nproc / memory"; nproc; free -m | head -2
  echo "== lscpu"; lscpu
  echo "== cpu flags"; grep -m1 -E '^(flags|Features)' /proc/cpuinfo
  echo "== avx512 / sve"; grep -m1 -oE 'avx512[a-z_0-9]*' /proc/cpuinfo | sort -u | tr '\n' ' '; echo
  grep -m1 -oE '\b(sve|sve2|sme|sme2)\b' /proc/cpuinfo | sort -u | tr '\n' ' '; echo
  [ -r /proc/sys/abi/sve_default_vector_length ] && echo "sve_default_vector_length=$(cat /proc/sys/abi/sve_default_vector_length)"
  echo "== auxv"; LD_SHOW_AUXV=1 /bin/true | grep -E 'MINSIGSTKSZ|HWCAP|PLATFORM|PAGESZ'
  echo "== lsm / userns"; cat /sys/kernel/security/lsm; echo
  sysctl kernel.apparmor_restrict_unprivileged_userns kernel.unprivileged_userns_clone 2>&1
  echo "== tools"
  for t in cc gcc musl-gcc rustc go node npm pnpm yarn bun python3 strace gdb git; do
    printf '%s: ' "$t"
    if ! command -v "$t" >/dev/null; then echo missing; elif [ "$t" = go ]; then go version; else "$t" --version 2>&1 | head -1; fi
  done
  echo "dotnet: ${GATEB_DOTNET:-unset} $("${GATEB_DOTNET:-false}" --list-sdks 2>/dev/null | tr '\n' ' ')"
  echo "chromium: ${GATEB_CHROMIUM:-unset}"
  echo "== builds"; cat "$GATEB_BIN"/BUILDS-*.txt 2>/dev/null
  ls -l "$GATEB_BIN"
} > "$M" 2>&1
cat "$M"

args=(--bin-dir "$GATEB_BIN" --work "$GATEB_WORK/work" --cpus "$CPUS" --repeat-failing 3)
[ -n "${ONLY:-}" ] && args+=(--only "$ONLY")
[ -n "${SKIP:-}" ] && args+=(--skip "$SKIP")
[ -n "${KEEP:-}" ] && args+=(--keep)
t0=$(date +%s)
"$here/run-probes.sh" "${args[@]}" --modes "$MODES" --out "$GATEB_OUT/main" 2>&1 | tee "$GATEB_OUT/main.log"
echo "full run: $(( $(date +%s) - t0 )) s" | tee -a "$M"

if [ -n "${KEEP:-}" ]; then  # raw strace logs and CSVs of the full run's run dirs (debugging; before the per-PR pass)
  rsync -a --include='*/' --include='*.log' --include='*.csv' --exclude='*' "$GATEB_WORK/work/runs/" "$GATEB_OUT/runs-main/"
fi
failing=$(python3 -I - "$GATEB_OUT/main/results.jsonl" <<'PY'
import json, sys
bad = set()
for l in open(sys.argv[1]):
    r = json.loads(l)
    if r.get("type") == "run" and r.get("mode") == "new2" and r.get("verdict") in ("FAIL", "ERROR"):
        bad.add(r["probe"])
print(",".join(sorted(bad)))
PY
)
echo "NEW2 FAIL/ERROR probes: ${failing:-none}" | tee -a "$M"
[ "${PERPR-}" = none ] && failing=""  # NEW3 re-check: no per-PR pass
list=$(printf '%s\n%s\n' "${PERPR/#none/}" "$failing" | tr ',' '\n' | grep -v '^$' | sort -u | paste -sd, -)
if [ -n "$list" ]; then
  t0=$(date +%s)
  pa=(--bin-dir "$GATEB_BIN" --work "$GATEB_WORK/work" --cpus "$CPUS" --repeat-failing 3 --only "$list")
  "$here/run-probes.sh" "${pa[@]}" --modes untracked,pr13,pr14,pr15 --out "$GATEB_OUT/perpr" 2>&1 | tee "$GATEB_OUT/perpr.log"
  echo "per-PR run ($list): $(( $(date +%s) - t0 )) s" | tee -a "$M"
fi
for d in main perpr; do
  [ -d "$GATEB_OUT/$d/sets" ] && tar -C "$GATEB_OUT/$d" -czf "$GATEB_OUT/$d/sets.tgz" sets && rm -rf "$GATEB_OUT/$d/sets"
done
exit 0
