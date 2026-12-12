#!/bin/bash
# verify-copy.sh [DIR [MANIFEST]]  -- check every file in MANIFEST (default DIR/MANIFEST; DIR defaults to this
# script's dir) by size and sha256. Exits 1 and names each bad file. Round 1 ran two scripts that had been copied
# as 0 bytes while the disk was full; every copy to a machine is followed by this check.
set -u
D=${1:-$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)}
M=${2:-$D/MANIFEST}
[ -s "$M" ] || { echo "verify-copy: manifest $M missing or empty"; exit 1; }
bad=0; n=0
while read -r size sum rel; do
  [ -n "$rel" ] || continue
  n=$((n+1))
  f="$D/$rel"
  if [ ! -f "$f" ]; then echo "verify-copy: MISSING $rel"; bad=$((bad+1)); continue; fi
  s=$(stat -c %s "$f" 2>/dev/null || stat -f %z "$f")
  if [ "$s" != "$size" ]; then echo "verify-copy: SIZE $rel $s != $size"; bad=$((bad+1)); continue; fi
  h=$( (sha256sum "$f" 2>/dev/null || shasum -a 256 "$f") | cut -d' ' -f1)
  if [ "$h" != "$sum" ]; then echo "verify-copy: SHA256 $rel"; bad=$((bad+1)); fi
done < "$M"
if [ "$bad" -ne 0 ]; then echo "verify-copy: FAILED $bad of $n files in $D"; exit 1; fi
echo "verify-copy: ok $n files in $D"
