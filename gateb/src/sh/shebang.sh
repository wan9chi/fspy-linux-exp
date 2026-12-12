#!/bin/sh
# #! script for the matrix: file ops through coreutils, then the C fileops. usage: shebang.sh FILEOPS
mkdir -p sb && echo hi > sb/x.txt && cat sb/x.txt >/dev/null && ls sb >/dev/null && [ -e sb/missing ] || true
"$1" shebang
