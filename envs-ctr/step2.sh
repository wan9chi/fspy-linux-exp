#!/bin/bash
# INSIDE a container: per-environment step 2 checks (B6 C repro, B4 table, A9 rows, PR_SET_MM_MAP evidence, profile probe).
# env: MODES (e.g. "untracked new1 new2"), B (bin dir with fspy-cli-<mode>), WK (work dir), SRC (dir with sources)
set -u
MODES=${MODES:-untracked new1 new2}; B=${B:-/eb}; WK=${WK:-/w/step2}; SRC=${SRC:-/scripts/src}
mkdir -p $WK; cd $WK
export TMPDIR=$WK/tmp; mkdir -p $TMPDIR
wrap() { case $1 in untracked) w=();; *) w=($B/fspy-cli-$1 -o /dev/null);; esac; }
tri() { label=$1; shift
  for m in $MODES; do wrap $m
    out=$(timeout -k 5 120 "${w[@]}" "$@" 2>&1); rc=$?
    echo "[$label][$m] rc=$rc :: $(echo "$out" | grep -v "^fspy:" | grep -v "^$" | head -${LINES_:-3} | tr "\n" "|" | cut -c1-${CUT:-230}) $(echo "$out" | grep -o "status: .*")"
  done; }
for f in B6-freed-altstack csleep owntrap selfexe spawnloop tsync eloop rtrue ctrprobe; do
  s=$SRC/$f.c; [ -f $s ] || s=/scripts/src/$f.c
  gcc -O2 -pthread -include /scripts/src/errname.h -o $WK/$f $s 2>&1 | grep -v warning | head -3
done
ln -sf rtrue link-rtrue
cp $SRC/../observe-ctr.sh $SRC/palot.mjs $SRC/title.mjs $WK/ 2>/dev/null || cp /scripts/observe-ctr.sh /scripts/src/palot.mjs /scripts/src/title.mjs $WK/
echo "### environment"
uname -srm; cat /etc/os-release | grep PRETTY; (ldd --version 2>&1 || true) | head -2; node -v; grep -E 'Seccomp|NoNewPrivs|CapEff' /proc/self/status
for m in $MODES; do [ $m = untracked ] || echo "$m: $(sha256sum $B/fspy-cli-$m | cut -c1-16)"; done
echo; echo "### profile probe (ctrprobe: clone3, unshare/clone NEWUSER, PR_SET_MM_MAP_SIZE)"
for m in $MODES; do wrap $m; echo "-- $m"; "${w[@]}" $WK/ctrprobe 2>&1 | grep -v '^fspy:'; done
echo; echo "### A1/B6 C repro (findings/B6-freed-altstack.c), 3 runs per mode"
for m in $MODES; do wrap $m; for i in 1 2 3; do echo "[b6][$m][$i] $( { timeout 60 "${w[@]}" $WK/B6-freed-altstack; echo rc=$?; } 2>&1 | tr '\n' ' ')"; done; done
echo; echo "### A6/B4: traced observer (observe-ctr.sh in a traced bash)"
for m in $MODES; do wrap $m; echo "-- $m"; "${w[@]}" /bin/bash $WK/observe-ctr.sh 2>&1 | grep -v '^fspy: ' | sed 's/^/  /'; done
echo; echo "### A6/B4: untracked observer of a traced csleep"
for m in $MODES; do [ $m = untracked ] && continue
  $B/fspy-cli-$m -o /dev/null $WK/csleep 3 >/dev/null 2>&1 & cli=$!
  sleep 0.7; t=$(grep -l "^PPid:[[:space:]]*$cli\$" /proc/[0-9]*/status 2>/dev/null | head -1 | cut -d/ -f3)
  echo "[$m] pid=$t exe=$(readlink /proc/$t/exe) comm=$(cat /proc/$t/comm) cmdline=$(tr '\0' ' ' < /proc/$t/cmdline) pgrep-x=$(pgrep -x csleep | grep -qx "$t" && echo found || echo missing) pidof-path=$(pidof $WK/csleep | tr ' ' '\n' | grep -qx "$t" && echo found || echo missing) killall-path=$(killall -0 $WK/csleep 2>/dev/null && echo match || echo no-match)"
  wait $cli
done
echo; echo "### A6/B4: ps-list 9 finds the started node process"
D=$WK/pslist
if [ ! -d $D/node_modules/ps-list ]; then mkdir -p $D; (cd $D && echo '{ "name": "b4pslist", "private": true, "type": "module" }' > package.json && npm install -q --no-audit --no-fund ps-list@9 2>&1 | tail -1); fi
cp /scripts/src/find.mjs $D/find.mjs 2>/dev/null
for m in $MODES; do wrap $m; echo "[pslist][$m] $(cd $D && "${w[@]}" $(command -v node) find.mjs 2>&1 | grep -v '^fspy:' | tr '\n' ' ' | cut -c1-300)"; done
echo; echo "### B4: strace -f -e trace=prctl (the launcher's PR_SET_NAME / PR_SET_MM calls)"
for m in $MODES; do [ $m = untracked ] && continue; echo "-- $m, /bin/true"
  strace -f -qq -e trace=prctl -e signal=none $B/fspy-cli-$m -o /dev/null $WK/rtrue 2>&1 | grep -v '^fspy: ' | sed 's/^\[pid *[0-9]*\] //' | sed -E 's/\{start_code=[^}]*\}/{...}/' | head -8
  echo "-- $m, node child exec'ing true (counts)"
  strace -f -qq -e trace=prctl -e signal=none $B/fspy-cli-$m -o /dev/null $(command -v node) -e 'require("child_process").execFileSync(process.argv[1])' $WK/rtrue 2>&1 | grep -E 'PR_SET_MM|PR_SET_NAME' | sed 's/^\[pid *[0-9]*\] //' | sed -E 's/\{start_code=[^}]*\}/{...}/' | sort | uniq -c
done
echo; echo "### A9: own seccomp trap"
tri owntrap $WK/owntrap
echo "### A9/#1104: TSYNC rejected"
tri tsync $WK/tsync
echo "### A9/D: /proc/self/exe forms (selfexe; pids normalised)"
norm() { grep -v "^fspy:" "$1" | sed -E 's#/proc/[0-9]+/#/proc/PID/#g; s#/task/[0-9]+/#/task/TID/#g'; }
for m in $MODES; do wrap $m
  "${w[@]}" $WK/selfexe > $TMPDIR/selfexe-$m.txt 2>&1
  echo "[selfexe][$m] $(norm $TMPDIR/selfexe-$m.txt | md5sum | cut -c1-8) $(norm $TMPDIR/selfexe-$m.txt | grep -c .) lines; lines differing from untracked: $(diff <(norm $TMPDIR/selfexe-untracked.txt) <(norm $TMPDIR/selfexe-$m.txt) | grep -c '^[+>] ')"
done
for m in $MODES; do [ $m = untracked ] && continue; echo "-- selfexe diff $m:"; diff <(norm $TMPDIR/selfexe-untracked.txt) <(norm $TMPDIR/selfexe-$m.txt) | grep -E '^[-+<>] ' | sed 's/^/   /' | head -10; done
cat $TMPDIR/selfexe-untracked.txt | sed 's/^/   untracked: /'
echo "### A9/D: ELOOP for NOFOLLOW exec"
LINES_=2 tri eloop $WK/eloop ./link-rtrue ./rtrue
echo "### A9/M: process name"
tri comm /bin/sh -c "sleep 0.3 & sleep 0.1; cat /proc/\$!/comm; pgrep -x sleep >/dev/null && echo pgrep-found || echo pgrep-missed; wait"
echo "### A9/B: vfork leak (500 posix_spawns)"
for m in $MODES; do wrap $m; echo "[spawn][$m] $("${w[@]}" $WK/spawnloop 500 2>&1 | grep -v "^fspy:" | grep . | tr "\n" "|")"; done
echo; echo STEP2-DONE
