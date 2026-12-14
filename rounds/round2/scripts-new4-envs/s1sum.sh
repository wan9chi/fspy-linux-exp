#!/bin/bash
# usage: s1sum.sh STEP1_DIR -> passed/failed/ignored per log and failing test names
for f in test test-release-fspy test-elf test-release test-ignored; do
  [ -f $1/$f.log ] || continue
  echo "## $f: $(grep -E '^test result:' $1/$f.log | awk '{p+=$4; f+=$6; i+=$8} END {print p" passed, "f" failed, "i" ignored"}')"
  grep -E '^---- .* stdout ----' $1/$f.log | head -12
done
