#!/bin/bash
# VM: remove envs-ctr scratch. usage: clean.sh WHAT...   (paths relative to ~/exp/r2/envs-ctr; must stay inside it)
W=$HOME/exp/r2/envs-ctr
for p in "$@"; do
  case "$p" in *..*|/*|"") echo "refusing $p"; continue;; esac
  [ -e "$W/$p" ] || { echo "absent $p"; continue; }
  rm -rf "$W/$p" 2>/dev/null || sudo rm -rf "$W/$p"
  echo "removed $p"
done
df -h / | tail -1
