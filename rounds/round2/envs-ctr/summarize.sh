#!/bin/bash
# summarize cargo test logs: per binary passed/failed/ignored + failing tests
for f in "$@"; do
  echo "## $f"
  awk '/Running /{r=$2} /Doc-tests/{r="doctests "$2} /^test result/{gsub(/;/,""); printf "%-70s %s %s %s\n", r, $4, $6, $8}' "$f" | sed 's/[^ ]*\/target\/[^ ]*\///' | awk '$2!=0||$3!=0||$4!=0'
  echo "TOTAL: $(awk '/^test result/{gsub(/;/,""); p+=$4; fl+=$6; ig+=$8} END{print p" passed, "fl" failed, "ig" ignored"}' "$f")"
  grep -E '^test .* FAILED$|^---- .* stdout ----' "$f" | sort -u | head -40
done
