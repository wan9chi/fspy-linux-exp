#!/usr/bin/env bash
# Extra vp run checks for the NEW3 re-check (round 2): unwritable TMPDIR, smoke cache on a real repo.
# usage: extra.sh CHECK...   CHECK = unwritable smoke
# env as integ/checks.sh (VPN, VPM, W, T, OUT, F2, F1); smoke also needs PREV (vite-plus version for the repo),
# BRIDGE (registry for it).
set -u
: "${VPN:?}" "${W:?}" "${T:?}" "${OUT:?}"
VPM=${VPM:-}; F2=${F2:-}; F1=${F1:-}
HERE=$(cd "$(dirname "$0")" && pwd); UTIL=$HERE/../integ/util.mjs; MKREPO=$HERE/../integ/mkrepo.sh
NODE=$(command -v node); UIDN=$(id -u); TO="timeout -k 5 300"
mkdir -p "$OUT/logs" "$W" "$T"
res() { echo "RESULT $*" | tee -a "$OUT/results.txt"; }
note() { echo "NOTE $*" | tee -a "$OUT/results.txt"; }
oneline() { tr '\n' '|' < "$1" | sed 's/\x1b\[[0-9;]*m//g' | cut -c1-${2:-700}; }
vprun() {
  local label=$1 tmp=$2 vp=$3; shift 3
  LOG="$OUT/logs/$label.txt"; rm -f node_modules/.vite/task-cache/*/last-summary.json
  TMPDIR=$tmp $TO "$vp" "$@" > "$LOG" 2>&1 < /dev/null; RC=$?
  ST=$("$NODE" "$UTIL" status . 2>&1)
  FLAG=$(grep -o -i -E 'panick?ed[^|]*|not cached[^.]*|tracking[^.]*incomplete|permission denied|os error [0-9]+' "$LOG" | sort -u | tr '\n' ';' | cut -c1-300)
  res "$label rc=$RC status=[$ST] flags=[$FLAG]"
}

check_unwritable() {
  [ "$UIDN" != 0 ] || { note "unwritable skipped: running as root"; return; }
  local R=$W/unw ro=$T/unw-ro rovp=$T/unw-rovp ok=$T/unw-ok
  chmod -R u+w "$T"/unw-* 2>/dev/null; rm -rf "$R" "$ro" "$rovp" "$ok"
  mkdir -p "$ro" "$rovp/vp_run-$UIDN" "$ok"; chmod 555 "$ro" "$rovp/vp_run-$UIDN"
  sh "$MKREPO" "$R" > /dev/null; cd "$R" || return
  local m vp
  for m in new2 main; do
    vp=$VPN; [ $m = main ] && { [ -n "$VPM" ] || continue; vp=$VPM; }
    rm -rf node_modules/.vite dist
    # (a) TMPDIR itself unwritable (vp_run-<uid> can't be created)
    vprun unw-$m-tmpdir1 "$ro" "$vp" run -v build; local a1="$ST rc=$RC"; cp "$LOG" "$OUT/unw-$m-tmpdir-message.txt"
    vprun unw-$m-tmpdir2 "$ro" "$vp" run -v build; local a2="$ST rc=$RC"
    # (b) TMPDIR writable, vp_run-<uid> exists but is unwritable and empty
    vprun unw-$m-vpdir1 "$rovp" "$vp" run -v build; local b1="$ST rc=$RC"; cp "$LOG" "$OUT/unw-$m-vpdir-message.txt"
    # (c) vp_run-<uid> populated by an earlier run, then the launcher removed and the dir made unwritable: vp's own
    #     artifacts exist, so the first thing to materialize is fspy's launcher
    local pre=$T/unw-pre-$m; chmod u+w "$pre/vp_run-$UIDN" 2>/dev/null; rm -rf "$pre"; mkdir -p "$pre"
    vprun unw-$m-pre0 "$pre" "$vp" run build; rm -rf node_modules/.vite dist
    local arts; arts=$(ls "$pre/vp_run-$UIDN" | tr '\n' ' ')
    rm -f "$pre/vp_run-$UIDN"/fspy_preload_*; chmod 555 "$pre/vp_run-$UIDN"
    vprun unw-$m-nolauncher1 "$pre" "$vp" run -v build; local e1="$ST rc=$RC"; cp "$LOG" "$OUT/unw-$m-nolauncher-message.txt"
    vprun unw-$m-nolauncher2 "$pre" "$vp" run -v build; local e2="$ST rc=$RC"
    chmod u+w "$pre/vp_run-$UIDN"
    # then a writable TMPDIR: expect miss, then hit
    rm -rf "$ok"; mkdir -p "$ok"
    vprun unw-$m-ok1 "$ok" "$vp" run build; local c1=$ST
    vprun unw-$m-ok2 "$ok" "$vp" run build; local c2=$ST
    res "UNWRITABLE $m tmpdir1=[$a1] tmpdir2=[$a2] vpdir1=[$b1] artifacts=[$arts] nolauncher1=[$e1] nolauncher2=[$e2] then_ok1=[$c1] ok2=[$c2] dist=$([ -f dist/out.txt ] && echo yes || echo no)"
    res "UNWRITABLE $m tmpdir message: $(oneline "$OUT/unw-$m-tmpdir-message.txt" 1500)"
    res "UNWRITABLE $m vpdir message: $(oneline "$OUT/unw-$m-vpdir-message.txt" 1500)"
    res "UNWRITABLE $m nolauncher message: $(oneline "$OUT/unw-$m-nolauncher-message.txt" 1500)"
  done
  local f fc
  for f in F2 F1; do
    fc=${!f}; [ -n "$fc" ] || continue
    TMPDIR=$ro $TO "$fc" -o "$T/unw-$f.csv" /bin/true > "$OUT/logs/unw-fspy-$f.txt" 2>&1; local rc=$?
    res "UNWRITABLE fspy-cli-$f rc=$rc out=$(oneline "$OUT/logs/unw-fspy-$f.txt" 600)"
  done
  chmod u+w "$ro" "$rovp/vp_run-$UIDN"
}

# smoke: the official create-vite vanilla-ts template with vite-plus (+ vite aliased to vite-plus-core) at PREV
check_smoke() {
  : "${PREV:?}" "${BRIDGE:?}"
  smoke_one new2 "$PREV"
  [ -z "${PREVREF:-}" ] || smoke_one main "$PREVREF"
}
smoke_one() {
  local m=$1 PREV=$2
  local D=$W/smoke-dl-$m R=$W/smoke-$m tmp=$T/smoke-$m
  rm -rf "$D" "$R" "$tmp"; mkdir -p "$D" "$tmp"
  (cd "$D" && npm pack -q create-vite@latest > pack.txt 2>&1 && tar xzf create-vite-*.tgz) || { note "smoke: npm pack failed $(oneline "$D/pack.txt")"; return; }
  cp -r "$D/package/template-vanilla-ts" "$R"; [ -f "$R/_gitignore" ] && mv "$R/_gitignore" "$R/.gitignore"
  cd "$R" || return
  "$NODE" -e '
    const fs = require("fs"); const p = JSON.parse(fs.readFileSync("package.json", "utf8")); const v = process.argv[1];
    p.name = "smoke"; p.devDependencies = { ...p.devDependencies, vite: "npm:@voidzero-dev/vite-plus-core@" + v, "vite-plus": v };
    delete p.scripts.build; fs.writeFileSync("package.json", JSON.stringify(p, null, 2) + "\n");' "$PREV"
  printf 'packages:\n  - "."\ntrustPolicyExclude:\n  - vite-plus\n  - "@voidzero-dev/*"\n' > pnpm-workspace.yaml
  cat > vite.config.ts <<'EOT'
export default {
  run: {
    cache: true,
    tasks: {
      build: { command: 'tsc && vp build' },
    },
  },
};
EOT
  npm_config_registry=$BRIDGE pnpm_config_registry=$BRIDGE pnpm install > "$OUT/logs/smoke-install.txt" 2>&1 || { note "smoke: install failed $(tail -c 600 "$OUT/logs/smoke-install.txt" | tr '\n' '|')"; return; }
  local vp=$R/node_modules/.bin/vp
  res "SMOKE $m versions: template=$(cat "$D"/package/package.json | "$NODE" -e 'process.stdout.write(JSON.parse(require("fs").readFileSync(0,"utf8")).version)') vp=$("$vp" --version 2>&1 | tr '\n' ' ' | cut -c1-200) deps=$(tr -d '\n ' < package.json | grep -o '"devDependencies":{[^}]*}')"
  # `tsc && vp build` is two subtasks; tsc lists the workspace root, so its second run misses once on the new dist/
  vprun smoke-$m-run1 "$tmp" "$vp" run build; local s1=$ST
  vprun smoke-$m-run2 "$tmp" "$vp" run -v build; local s2=$ST; local why2; why2=$(grep -E 'Cache miss' "$LOG" | sed 's/\x1b\[[0-9;]*m//g' | sed 's/^ *//' | tr '\n' '|')
  vprun smoke-$m-run3 "$tmp" "$vp" run -vv build; local s3=$ST
  "$NODE" "$UTIL" inputs "$LOG" > "$OUT/smoke-$m.inputs"
  echo "// edited by the smoke check" >> src/counter.ts
  vprun smoke-$m-run4 "$tmp" "$vp" run -v build; local s4=$ST; local why; why=$(grep -E 'Cache miss' "$LOG" | sed 's/\x1b\[[0-9;]*m//g' | sed 's/^ *//' | tr '\n' '|')
  vprun smoke-$m-run5 "$tmp" "$vp" run build; local s5=$ST
  local v=FAIL
  [[ $s1 == "build:Miss(NotFound)->Updated build:Miss(NotFound)->Updated exit=0" && $s3 == "build:hit build:hit exit=0" && $s4 == "build:Miss(Changed)->Updated build:Miss(Changed)->Updated exit=0" && $s5 == "build:hit build:hit exit=0" ]] && v=PASS
  res "SMOKE $m verdict=$v run1=[$s1] run2=[$s2] run2_miss=$why2 run3=[$s3] after_edit=[$s4] edit_miss=$why run5=[$s5] dist=$(ls dist 2>/dev/null | tr '\n' ' ')"
  res "SMOKE $m inputs($(wc -l < "$OUT/smoke-$m.inputs")): $(grep -v node_modules "$OUT/smoke-$m.inputs" | tr '\n' ',' | cut -c1-900)"
}

for c in "$@"; do echo "== $c $(date -u +%FT%TZ)"; "check_$c"; done
echo "== extra done $(date -u +%FT%TZ)"
