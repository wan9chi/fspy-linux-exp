# sourced by every Gate A item script (GitHub Actions port of round 2's codespace scripts).
# Env: GATEA_BIN (fspy-cli-<mode> builds), GATEA_WORK (work dir, exec-allowed local disk).
G=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
B=${GATEA_BIN:?}; W=${GATEA_WORK:?}
F=$G/files; S=$G/a9src
NODE=$(command -v node)
item() { mkdir -p "$W/$1" "$W/tmp/$1"; cd "$W/$1"; export TMPDIR=$W/tmp/$1; echo "# $1 on $(uname -r) $(uname -m) glibc $(ldd --version | head -1 | awk '{print $NF}') $(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2 | sed 's/^ //')$(lscpu | sed -n 's/^Model name: *//p' | head -1 | sed 's/^/ /') at $(date -u +%FT%TZ)"; }
oneline() { tr '\n' ' ' | sed 's/  */ /g' | cut -c1-${1:-300}; }
