#!/bin/sh
# Gate B probe suite driver. See README.md.
# usage: run-probes.sh --bin-dir DIR --modes untracked,main,new1,new2 --out DIR [--only NAME,...] [--work DIR]
#                      [--cpus 4-7] [--repeat-failing 3] [--cc CC] [--keep] [--list]
here=$(cd "$(dirname "$0")" && pwd)
command -v python3 >/dev/null 2>&1 || { echo "run-probes.sh: python3 is required" >&2; exit 2; }
exec python3 -I "$here/lib/driver.py" "$@"
