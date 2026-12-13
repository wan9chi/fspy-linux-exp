#!/bin/bash
# A9: earlier fixes D, A + #1104, B and Chromium's sandbox; every row untracked and under each of MODES
. "$(dirname "$0")/common.sh"; item a9
export PLAYWRIGHT_BROWSERS_PATH=$W/a9/pw-browsers DOTNET_CLI_TELEMETRY_OPTOUT=1
A=$W/a9; C=$A/c
MODES="untracked ${MODES:-new3 new2 main}"
w() { case $1 in untracked) WR=();; *) WR=($B/fspy-cli-$1 -o /dev/null);; esac; }
tri() { label=$1; shift
  for m in $MODES; do w $m
    out=$(timeout -k 5 120 "${WR[@]}" "$@" 2>&1); rc=$?
    echo "[$label][$m] rc=$rc $(echo "$out" | grep -o 'status: .*' | tail -1) :: $(echo "$out" | grep -v '^fspy:' | grep -v '^$' | head -${LINES:-3} | tr '\n' '|' | cut -c1-${WIDTH:-260})"
  done; }
echo "### A: own seccomp trap (owntrap)"; LINES=12 WIDTH=900 tri owntrap $C/owntrap
echo "### #1104: TSYNC filter rejected"; tri tsync $C/tsync
echo "### A: Playwright Firefox (own seccomp sandbox)"
FF=$(ls -d $PLAYWRIGHT_BROWSERS_PATH/firefox-*/firefox/firefox | head -1)
for m in $MODES; do w $m; out=$(cd $A/js; FF=$FF timeout -k 5 150 "${WR[@]}" $NODE ff.mjs file://$A/www/page.html 2>&1); echo "[firefox][$m] rc=$? $(echo "$out" | grep -o 'status: .*' | tail -1) :: $(echo "$out" | grep -E 'CONTENT|ERROR|elapsed' | head -3 | tr '\n' '|' | cut -c1-200)"; done
echo "### Chromium headless with its sandbox (userns + seccomp-bpf)"
CR=$(ls -d $PLAYWRIGHT_BROWSERS_PATH/chromium-*/chrome-linux*/chrome | head -1)
HS=$(ls -d $PLAYWRIGHT_BROWSERS_PATH/chromium_headless_shell-*/chrome-headless-shell-linux*/chrome-headless-shell | head -1)
echo "chrome=$CR headless_shell=$HS"
for exe in $CR $HS; do for sb in true false; do
  for m in $MODES; do w $m; out=$(cd $A/js; timeout -k 5 150 "${WR[@]}" $NODE pw.mjs $exe $sb file://$A/www/page.html 2>&1); echo "[$(basename $exe) sandbox=$sb][$m] rc=$? $(echo "$out" | grep -o 'status: .*' | tail -1) :: $(echo "$out" | grep -E 'CONTENT|ERROR|elapsed' | head -3 | tr '\n' '|' | cut -c1-200)"; done
done; done
echo "### D: /proc/self/exe"
LINES=40 WIDTH=4000 tri selfexe $C/selfexe
LINES=8 WIDTH=600 tri reexec $C/reexec
LINES=4 WIDTH=600 tri eloop-nofollow-exec /bin/bash -c "cd $C && ./eloop"
[ -x $A/dl/dotnet/dotnet ] && tri dotnet $A/dl/dotnet/dotnet --list-runtimes || echo "[dotnet] not available"
[ -x $A/pyi/dist/pyiapp ] && tri pyinstaller $A/pyi/dist/pyiapp || echo "[pyinstaller] not available"
[ -x $A/dl/appimagetool-x86_64.AppImage ] && { tri appimage-offset $A/dl/appimagetool-x86_64.AppImage --appimage-offset; tri appimage-extract-and-run /bin/bash -c "cd $W/tmp/a9 && $A/dl/appimagetool-x86_64.AppImage --appimage-extract-and-run --version"; } || echo "[appimage] not available"
echo "### E: executable stack tunable"; GLIBC_TUNABLES=glibc.rtld.execstack=2 tri execstack-tunable /usr/bin/true
echo "### M: process name (comm of a uniquely named child)"; cp /bin/sleep $C/gatea-sleepy; tri comm /bin/sh -c "$C/gatea-sleepy 0.3 & sleep 0.1; cat /proc/\$!/comm; pgrep -x gatea-sleepy >/dev/null && echo pgrep-found || echo pgrep-missed; wait"
echo "### B: vfork mapping leak (glibc posix_spawn x500, main thread and pthread)"
for m in $MODES; do w $m; echo "[spawn500][$m] $("${WR[@]}" $C/spawnloop-glibc 500 2>&1 | grep -v '^fspy:' | grep -E 'spawns=(0|1|500) ' | tr '\n' '|')"; done
for m in $MODES; do w $m; echo "[spawn500-thread][$m] $(THREAD=1 "${WR[@]}" $C/spawnloop-glibc 500 2>&1 | grep -v '^fspy:' | grep -E 'spawns=(0|1|500) ' | tr '\n' '|')"; done
echo "A9-DONE $(date -u +%T)"
