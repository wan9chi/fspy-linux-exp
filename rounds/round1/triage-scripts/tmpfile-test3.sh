#!/bin/bash
# dirfd-relative opens of "." (O_TMPFILE|O_RDWR and O_RDONLY) where the dirfd was opened through a symlink or the real path
rm -rf /tmp/fspy-tf && mkdir -p /tmp/fspy-tf/real && ln -sfn /tmp/fspy-tf/real /tmp/fspy-tf/link
cd /tmp/fspy-tf
cat > t.py <<'PY'
import os, sys
p = sys.argv[1]
d = os.open(p, os.O_RDONLY | os.O_DIRECTORY)
fd = os.open(".", os.O_TMPFILE | os.O_RDWR, 0o600, dir_fd=d); os.write(fd, b"x"); os.close(fd)
fd = os.open(".", os.O_RDONLY, dir_fd=d); os.close(fd)
print("ok")
PY
for which in real link; do for m in new main; do
  ~/exp/bin/fspy-cli-$m -o $m-$which.csv python3 -I t.py /tmp/fspy-tf/$which > $m.log 2>&1
  echo "== $m via $which: $(head -1 $m.log)"; grep -E 'fspy-tf/(real|link)' $m-$which.csv | sort -u
done; done
