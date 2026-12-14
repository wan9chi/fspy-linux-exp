#!/bin/bash
# cmp.sh NEW3DIR OLDDIR : diff NEW3 messages/inputs against round-2 NEW2 files and against the same run's NEW2 slot
N=$1; O=$2
norm(){ sed 's/\x1b\[[0-9;]*m//g; s/[0-9.]\+m\?s\b/T/g; s/vt_socket_ipc_[A-Za-z0-9]*/X/; s#/opt/hostedtoolcache/node/[0-9.]*#NODE#' "$1"; }
for f in a12-new2-noexec-message.txt a8-new2-message.txt seccomp-message.txt nested/vpvp-new2-new2.vp.inputs nested/dry.vp.inputs; do
  [ -f "$N/$f" ] || { echo "$f missing in new3"; continue; }
  printf '%s vs round-2 NEW2: ' "$f"
  if [ -f "$O/$f" ]; then diff <(norm "$N/$f") <(norm "$O/$f") > /dev/null && echo identical || { echo differs; diff <(norm "$N/$f") <(norm "$O/$f") | head -8; }; else echo "no old file"; fi
  g=${f/new2-new2/main-new2}; g=${g/a12-new2/a12-main}; g=${g/a8-new2/a8-main}
  if [ "$g" != "$f" ]; then printf '   vs same-run NEW2 slot: '; diff <(norm "$N/$f") <(norm "$N/$g") > /dev/null && echo identical || echo differs; fi
done
echo "race iterations (bad / launchers):"; awk '{print $3,$4}' "$N/race-iterations.txt" | sort | uniq -c
