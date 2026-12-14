#!/usr/bin/env bash
# Runs each cached task, changes one input, and runs it again. A task whose
# input changed must re-execute; a replayed cache hit there is stale output.
set -uo pipefail

VT="$1"
HARNESS="$(cd "$(dirname "$0")" && pwd)"
WORK="$(mktemp -d)"
LOGS="$(mktemp -d)"
SUMMARY="${GITHUB_STEP_SUMMARY:-/dev/stdout}"

cp -R "$HARNESS/fixture/." "$WORK/"
cd "$WORK"
gcc -O1 -o rawsys rawsys.c
npm install --no-audit --no-fund --silent

{
  echo "### $(uname -m), $(ldd --version | head -1)"
  echo
  echo "vite-task \`${VITE_TASK_REF:-unknown}\`, Bun $(bun --version), Node $(node --version), $(file -b rawsys | cut -d, -f1-2)"
  echo
  echo "| Step | Task | Expected | Got | Exit | Miss reason |"
  echo "| --- | --- | --- | --- | --- | --- |"
} >>"$SUMMARY"

step=0
failures=0
run() {
  local phase="$1" task="$2" expect="$3"
  step=$((step + 1))
  local log
  log="$LOGS/$(printf '%02d' "$step")-${phase//[^a-zA-Z0-9]/_}-$task.log"
  "$VT" run --cache "$task" >"$log" 2>&1
  local code=$?
  local got=executed
  grep -q 'cache hit' "$log" && got=replayed
  local reason
  reason="$(grep -o "cache miss: [^,]*" "$log" | head -1 | sed 's/|/\\|/g')"
  local mark=ok
  if [[ "$code" != 0 || "$got" != "$expect" ]]; then
    mark=FAIL
    failures=$((failures + 1))
  fi
  echo "::group::$phase $task: $got (expected $expect, exit $code) $mark"
  cat "$log"
  echo "::endgroup::"
  echo "| $phase | \`$task\` | $expect | $got $([[ $mark == FAIL ]] && echo '**FAIL**') | $code | $reason |" >>"$SUMMARY"
}

all=(read-node read-bun list-node list-bun raw-c vitest-node vitest-bun)

for task in "${all[@]}"; do run first "$task" executed; done
for task in "${all[@]}"; do run unchanged "$task" replayed; done

printf 'export const sum = (a, b) => b + a\n' >src/sum.js
for task in vitest-node vitest-bun; do run "src/sum.js edited" "$task" executed; done
for task in vitest-node vitest-bun; do run unchanged "$task" replayed; done

printf 'v2\n' >data.txt
for task in read-node read-bun raw-c; do run "data.txt edited" "$task" executed; done
for task in read-node read-bun raw-c; do run unchanged "$task" replayed; done

printf 'b\n' >dir/b
for task in list-node list-bun raw-c; do run "dir/b added" "$task" executed; done
for task in list-node list-bun raw-c; do run unchanged "$task" replayed; done

rm dir/a
for task in list-node list-bun raw-c; do run "dir/a removed" "$task" executed; done


echo >>"$SUMMARY"
echo "**$failures step(s) failed.**" >>"$SUMMARY"
echo >>"$SUMMARY"
exit $((failures > 0))
