#!/bin/bash
# Traced observer: starts csleep and sleep and inspects them from this (traced) shell.
D=$(dirname "$(readlink -f "$0")"); C=$D/csleep
$C 30 & p=$!
/usr/bin/sleep 30 & s=$!
sleep 0.5
echo "exe(csleep)=$(readlink /proc/$p/exe)"
echo "exe(sleep)=$(readlink /proc/$s/exe)"
echo "comm(csleep)=$(cat /proc/$p/comm) stat2=$(cut -d" " -f2 /proc/$p/stat) ps=$(ps -o comm= -p $p)"
echo "comm(sleep)=$(cat /proc/$s/comm) ps=$(ps -o comm= -p $s)"
echo "pgrep -x csleep: $(pgrep -x csleep | grep -qx $p && echo found || echo missing)"
echo "pgrep -x sleep: $(pgrep -x sleep | grep -qx $s && echo found || echo missing)"
echo "pidof csleep: $(pidof csleep | tr " " "\n" | grep -qx $p && echo found || echo missing)"
echo "pidof $C: $(pidof $C | tr " " "\n" | grep -qx $p && echo found || echo missing)"
echo "pidof /usr/bin/sleep: $(pidof /usr/bin/sleep | tr " " "\n" | grep -qx $s && echo found || echo missing)"
echo "killall -0 csleep: $(killall -0 csleep 2>&1 && echo match || echo no-match)"
echo "killall -0 $C: $(killall -0 $C 2>&1 && echo match || echo no-match)"
echo "killall -0 sleep: $(killall -0 sleep 2>&1 && echo match || echo no-match)"
echo "palot scan csleep: $(node $D/palot.mjs $C $p)"
echo "palot scan sleep: $(node $D/palot.mjs /usr/bin/sleep $s)"
echo "process.title cmdline: $(node $D/title.mjs)"
echo "FSPY_LAUNCH in sibling environ: $(tr "\0" "\n" < /proc/$p/environ | grep -c "^FSPY_LAUNCH=")"
echo "exec /proc/<sibling>/exe 0.01: $(/proc/$p/exe 0.01 2>&1 | head -2 | tr "\n" " "; echo rc=${PIPESTATUS[0]})"
kill $p $s; wait 2>/dev/null
