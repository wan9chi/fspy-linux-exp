#!/bin/bash
# A11: B2 i386 exec
. "$(dirname "$0")/common.sh"; item a11
python3 -I $F/B2-mk-i386.py a32 && chmod +x a32
file a32 2>/dev/null
rm -f i386-out.txt; echo "untracked: $(/bin/sh -c './a32; echo $?' 2>&1 | oneline) out-file=$(ls i386-out.txt 2>/dev/null || echo none)"
for m in new3 new2 main; do
  rm -f i386-out.txt
  echo "$m: $(timeout -k 5 60 $B/fspy-cli-$m -o /dev/null /bin/sh -c './a32; echo $?' 2>&1 | oneline) [cli rc=${PIPESTATUS[0]}] out-file=$(ls i386-out.txt 2>/dev/null || echo none)"
done
