#!/bin/bash
# per mode: in how many cases does the CSV hold Read/ReadWrite of the lane TMPDIR itself?
cd ~/exp/results
declare -A tot hit
for d in */c*/; do case "$d" in *.attempt*|*.partial-*) continue;; esac; [ -f $d/main.raw.gz ] || continue
  for m in main new1 new2; do [ -f $d/$m.raw.gz ] || continue; tot[$m]=$((${tot[$m]:-0}+1))
    zcat $d/$m.raw.gz | grep -qE '(exp/tmp|exp-tmp)/[a-z0-9]+"' && hit[$m]=$((${hit[$m]:-0}+1)) && [ $m = main ] && echo "$d" >> /tmp/tmpself-main.txt
  done; done
for m in main new1 new2; do echo "$m: ${hit[$m]:-0}/${tot[$m]:-0} cases with TMPDIR-itself rows"; done
