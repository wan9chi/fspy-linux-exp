#!/bin/sh
# Traced observer for the /proc identity probes.
# usage: ident-observe.sh DIR NAME TARGET [ARGS...]   (TARGET writes DIR/ready "pid\ncomm\nexecfn", waits for DIR/release)
# Prints key=value lines; then hands over to the driver (DIR/traced-done -> DIR/driver-done) before releasing the target.
D=$1; NAME=$2; shift 2
"$@" &
T=$!
i=0; while [ ! -e "$D/ready" ]; do i=$((i+1)); if [ $i -gt 6000 ]; then echo "ready=timeout"; break; fi; sleep 0.01; done
P=$(head -n 1 "$D/ready")
echo "pid_is_child=$([ "$P" = "$T" ] && echo yes || echo no)"
echo "ps_comm=$(ps -o comm= -p "$P" 2>/dev/null)"
echo "top_name=$(top -b -n 1 -p "$P" 2>/dev/null | awk -v p="$P" '$1==p {print $NF}')"
echo "pgrep_x=$(pgrep -x "$NAME" 2>/dev/null | grep -qx "$P" && echo found || echo missing)"
echo "stat_comm=$(sed -e 's/^[0-9]* (//' -e 's/) [A-Za-z] .*//' /proc/$P/stat)"
echo "status_name=$(sed -n 's/^Name:[[:space:]]*//p' /proc/$P/status)"
echo "exe=$(readlink /proc/$P/exe)"
echo "cmdline=$(tr '\0' ' ' < /proc/$P/cmdline)"
if [ -e "$D/ready.env" ]; then
  echo "environ_equal_own=$(cmp -s /proc/$P/environ "$D/ready.env" && echo yes || echo no)"
fi
echo "fspy_launch_in_environ=$(tr '\0' '\n' < /proc/$P/environ | grep -c '^FSPY_LAUNCH=')"
echo "self_comm=$(sed -n 2p "$D/ready")"
echo "self_execfn=$(sed -n 3p "$D/ready")"
if [ -n "$GATEB_GDB" ]; then
  "$GATEB_GDB" -p "$P" -batch -nx -ex 'info proc exe' -ex bt > "$D/gdb-traced.txt" 2>&1
  echo "gdb_bt_has_func=$(grep -q gateb_wait_here "$D/gdb-traced.txt" && echo yes || echo no)"
  echo "gdb_exe=$(sed -n "s/^exe = '\(.*\)'/\1/p" "$D/gdb-traced.txt")"
fi
touch "$D/traced-done"
i=0; while [ ! -e "$D/driver-done" ]; do i=$((i+1)); [ $i -gt 6000 ] && break; sleep 0.01; done
touch "$D/release"
wait $T; echo "target_status=$?"
