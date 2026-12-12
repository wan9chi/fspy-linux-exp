#!/bin/sh
# B4 checks from a traced shell (b4-design "Reproduction" table) on its child `sleep`.
/usr/bin/sleep 5 &
c=$!
sleep 0.5
echo "exe=$(readlink /proc/$c/exe)"
echo "comm=$(cat /proc/$c/comm)"
echo "stat2=$(cut -d' ' -f2 /proc/$c/stat)"
echo "ps_comm=$(ps -o comm= -p $c)"
echo "cmdline=$(tr '\0' ' ' < /proc/$c/cmdline)"
pgrep -x sleep | grep -qx $c && echo "pgrep_x_sleep=found" || echo "pgrep_x_sleep=missing"
pidof sleep | tr ' ' '\n' | grep -qx $c && echo "pidof_sleep=found" || echo "pidof_sleep=missing"
pidof /usr/bin/sleep | tr ' ' '\n' | grep -qx $c && echo "pidof_path=found" || echo "pidof_path=missing"
killall -0 sleep 2>/dev/null && echo "killall_sleep=match" || echo "killall_sleep=no-match"
killall -0 /usr/bin/sleep 2>/dev/null && echo "killall_path=match" || echo "killall_path=no-match"
echo "sibling_FSPY_LAUNCH_entries=$(tr '\0' '\n' < /proc/$c/environ | grep -c '^FSPY_LAUNCH=')"
kill $c 2>/dev/null; wait $c 2>/dev/null
exit 0
