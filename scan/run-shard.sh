#!/usr/bin/env bash
# Usage: scan/run-shard.sh <shard> <total> <outdir>
# Shallow-clones each repo of scan/repos.txt in this shard at its pinned commit (falls back to the
# default HEAD and records it), runs the static scanner on it (nothing in the clone is executed),
# writes <outdir>/<owner>__<repo>.json, and deletes the clone.
set -u
shard=$1; total=$2; out=$3
here=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$out"
work=$(mktemp -d "${RUNNER_TEMP:-/tmp}/scan-XXXXXX")
export GIT_LFS_SKIP_SMUDGE=1 GIT_TERMINAL_PROMPT=0
i=0
while read -r repo sha; do
  [ -n "$repo" ] || continue
  if [ $((i % total)) -ne "$shard" ]; then i=$((i + 1)); continue; fi
  i=$((i + 1))
  name=${repo//\//__}
  dir="$work/$name"
  status=ok; used=$sha
  start=$(date +%s)
  git init -q "$dir"
  git -C "$dir" remote add origin "https://github.com/$repo.git"
  if timeout 900 git -C "$dir" -c protocol.version=2 fetch -q --depth 1 --no-tags origin "$sha" 2>"$out/$name.fetch.err" \
     && timeout 600 git -C "$dir" -c core.hooksPath=/dev/null checkout -q FETCH_HEAD 2>>"$out/$name.fetch.err"; then
    :
  elif timeout 900 git -C "$dir" fetch -q --depth 1 --no-tags origin HEAD 2>>"$out/$name.fetch.err" \
     && timeout 600 git -C "$dir" -c core.hooksPath=/dev/null checkout -q FETCH_HEAD 2>>"$out/$name.fetch.err"; then
    status=fallback_head; used=$(git -C "$dir" rev-parse HEAD)
  else
    status=clone_failed; used=
  fi
  t_clone=$(( $(date +%s) - start ))
  if [ "$status" != clone_failed ]; then
    ( cd "$work" && timeout 900 python3 -I "$here/scan.py" "$dir" "$repo" "$used" ) > "$out/$name.json" 2>"$out/$name.scan.err" || status="${status}+scan_failed"
  fi
  printf '{"repo":"%s","commit":"%s","commit_used":"%s","status":"%s","t_clone":%s}\n' "$repo" "$sha" "$used" "$status" "$t_clone" > "$out/$name.status.json"
  echo "$(date -u +%H:%M:%S) $repo $status ${t_clone}s"
  rm -rf "$dir"
  df -h "$work" | tail -1
done < "$here/repos.txt"
rm -rf "$work"
