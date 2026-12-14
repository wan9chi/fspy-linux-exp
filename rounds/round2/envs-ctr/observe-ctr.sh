#!/bin/bash
# Traced observer (B4 checks table) for containers: starts csleep (a C sleeper) and the system `sleep`
# (BusyBox applet on Alpine, coreutils on Debian) and inspects both from this shell.
D=$(dirname "$(readlink -f "$0")"); C=${CSLEEP:-$D/csleep}; S=$(command -v sleep)
$C 30 & p=$!
$S 30 & s=$!
sleep 0.5
echo "exe(csleep)=$(readlink /proc/$p/exe)"
echo "exe(sleep)=$(readlink /proc/$s/exe)"
echo "comm(csleep)=$(cat /proc/$p/comm) stat2=$(cut -d" " -f2 /proc/$p/stat) ps=$(ps -o pid,comm | awk -v p=$p '$1==p{print $2}')"
echo "comm(sleep)=$(cat /proc/$s/comm) ps=$(ps -o pid,comm | awk -v p=$s '$1==p{print $2}')"
echo "cmdline(csleep)=$(tr '\0' ' ' < /proc/$p/cmdline)"
echo "pgrep -x csleep: $(pgrep -x csleep | grep -qx $p && echo found || echo missing)"
echo "pgrep -x sleep: $(pgrep -x sleep | grep -qx $s && echo found || echo missing)"
echo "pidof csleep: $(pidof csleep | tr " " "\n" | grep -qx $p && echo found || echo missing)"
echo "pidof $C: $(pidof $C | tr " " "\n" | grep -qx $p && echo found || echo missing)"
echo "pidof sleep: $(pidof sleep | tr " " "\n" | grep -qx $s && echo found || echo missing)"
echo "pidof $S: $(pidof $S | tr " " "\n" | grep -qx $s && echo found || echo missing)"
echo "killall -0 csleep: $(killall -0 csleep 2>&1 && echo match || echo no-match)"
echo "killall -0 $C: $(killall -0 $C 2>&1 && echo match || echo no-match)"
echo "killall -0 sleep: $(killall -0 sleep 2>&1 && echo match || echo no-match)"
echo "palot scan csleep: $(node $D/palot.mjs $C $p)"
echo "palot scan sleep: $(node $D/palot.mjs $S $s)"
echo "process.title cmdline: $(node $D/title.mjs)"
echo "FSPY_LAUNCH in sibling environ: $(tr "\0" "\n" < /proc/$p/environ | grep -c "^FSPY_LAUNCH=")"
echo "exec /proc/<sibling>/exe 0.01: $(/proc/$p/exe 0.01 2>&1 | head -2 | tr "\n" " "; echo rc=${PIPESTATUS[0]})"
kill $p $s; wait 2>/dev/null
exit 0
