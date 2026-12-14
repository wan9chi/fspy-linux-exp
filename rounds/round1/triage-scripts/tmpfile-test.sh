#!/bin/bash
# does each backend record open(dir, O_TMPFILE|O_RDWR)?
mkdir -p ~/tmpfile-t/d && cd ~/tmpfile-t
for m in new main; do
  ~/exp/bin/fspy-cli-$m -o $m.csv python3 -I -c 'import os; fd=os.open("d", os.O_TMPFILE|os.O_RDWR, 0o600); os.write(fd, b"x"); print("fd", fd)' > $m.log 2>&1
  echo "== $m: $(head -1 $m.log)"; grep -E 'tmpfile-t/d"' $m.csv | sort -u
done
