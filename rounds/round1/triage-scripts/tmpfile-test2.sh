#!/bin/bash
# O_TMPFILE / O_DIRECTORY opens on a real dir on /tmp and through a symlink to it, under each backend
rm -rf /tmp/fspy-tf && mkdir -p /tmp/fspy-tf/real && ln -sfn /tmp/fspy-tf/real /tmp/fspy-tf/link
cd /tmp/fspy-tf
cat > t.py <<'PY'
import os, sys
for p in ("/tmp/fspy-tf/real", "/tmp/fspy-tf/link"):
    fd = os.open(p, os.O_TMPFILE | os.O_RDWR, 0o600); os.write(fd, b"x"); os.close(fd)
    fd = os.open(p, os.O_RDONLY | os.O_DIRECTORY); os.close(fd)
print("ok")
PY
for m in new main; do
  ~/exp/bin/fspy-cli-$m -o $m.csv python3 -I t.py > $m.log 2>&1
  echo "== $m: $(head -1 $m.log)"; grep -E 'fspy-tf/(real|link)' $m.csv | sort -u
done
