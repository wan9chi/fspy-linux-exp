#!/usr/bin/env bash
# vp run integration checks for the fspy Linux backend round 2 (ROUND-2.md A10, A12, A8, §4.5, B7 at vp level).
# usage: checks.sh CHECK...   CHECK = a10 a12 a8 race nested seccomp paths b7
# env:   VPN  preview vp (vite-task NEW2)        VPM  released vp (main's LD_PRELOAD backend), optional
#        W    work dir for repos                 T    exec-allowed temp root
#        OUT  results dir                        NX   writable noexec dir (a12), optional
#        F2 / F1  fspy-cli NEW2 / NEW1 (nested, paths), optional   CPUS  command prefix such as "taskset -c 6-7"
#        B7N  iterations for b7 (100)            RACEN iterations for race (20)
set -u
: "${VPN:?}" "${W:?}" "${T:?}" "${OUT:?}"
VPM=${VPM:-}; F2=${F2:-}; F1=${F1:-}; NX=${NX:-}; CPUS=${CPUS:-}; B7N=${B7N:-100}; RACEN=${RACEN:-20}
HERE=$(cd "$(dirname "$0")" && pwd); UTIL=$HERE/util.mjs
NODE=$(command -v node); UIDN=$(id -u); TO="timeout -k 5 300"
mkdir -p "$OUT/logs" "$W" "$T"
res() { echo "RESULT $*" | tee -a "$OUT/results.txt"; }
note() { echo "NOTE $*" | tee -a "$OUT/results.txt"; }
hexof() { printf '%s' "$1" | od -An -v -tx1 | tr -d ' \n'; }
clearcache() { rm -rf "$1/node_modules/.vite"; }
oneline() { tr '\n' '|' < "$1" | sed 's/\x1b\[[0-9;]*m//g' | cut -c1-${2:-700}; }

# vprun LABEL TMPDIR VP ARGS...   (cwd = repo) -> RC, ST, DUR, FLAG; log in $OUT/logs/LABEL.txt
vprun() {
  local label=$1 tmp=$2 vp=$3; shift 3
  LOG="$OUT/logs/$label.txt"; rm -f node_modules/.vite/task-cache/*/last-summary.json
  local t0; t0=$(date +%s%N)
  TMPDIR=$tmp $CPUS $TO "$vp" "$@" > "$LOG" 2>&1 < /dev/null; RC=$?
  DUR=$(( ($(date +%s%N) - t0) / 1000000 ))
  ST=$("$NODE" "$UTIL" status . 2>&1)
  FLAG=$(grep -o -i -E 'not cached[^.]*|tracking[^.]*incomplete|cannot be preloaded|text file busy|os error [0-9]+' "$LOG" | sort -u | tr '\n' ';')
  res "$label rc=$RC ms=$DUR status=[$ST] flags=[$FLAG]"
}

mkrepo() { sh "$HERE/mkrepo.sh" "$@" > /dev/null; }

check_a10() {
  for m in new2 main; do
    local vp=$VPN; [ $m = main ] && { [ -n "$VPM" ] || continue; vp=$VPM; }
    local R=$W/a10-$m tmp=$T/a10-$m; rm -rf "$R" "$tmp"; mkdir -p "$tmp"; mkrepo "$R"; cd "$R" || return
    vprun a10-$m-run1 "$tmp" "$vp" run build; local s1=$ST f1=$FLAG
    vprun a10-$m-run2 "$tmp" "$vp" run -vv build; local s2=$ST f2=$FLAG
    "$NODE" "$UTIL" inputs "$LOG" > "$OUT/a10-$m.inputs"
    local v=FAIL
    [[ $s1 == "build:Miss(NotFound)->Updated exit=0" && $s2 == "build:hit exit=0" && -z $f1$f2 ]] && v=PASS
    res "A10 $m verdict=$v inputs=$(tr '\n' ',' < "$OUT/a10-$m.inputs")"
  done
}

check_a12() {
  [ -n "$NX" ] || { note "a12 skipped: no NX"; return; }
  grep -q noexec <<< "$(awk -v d="$NX" '$2==d{print $4}' /proc/mounts)" || note "a12: $NX not listed as noexec in /proc/mounts"
  for m in new2 main; do
    local vp=$VPN; [ $m = main ] && { [ -n "$VPM" ] || continue; vp=$VPM; }
    local R=$W/a12-$m tmp=$T/a12-$m; rm -rf "$R" "$tmp" "$NX/vp_run-$UIDN"; mkdir -p "$tmp"; mkrepo "$R"; cd "$R" || return
    vprun a12-$m-noexec1 "$NX" "$vp" run -v build; local s1=$ST r1=$RC; cp "$LOG" "$OUT/a12-$m-noexec-message.txt"
    vprun a12-$m-noexec2 "$NX" "$vp" run -v build; local s2=$ST r2=$RC
    echo "changed after the noexec runs" >> src/input.txt
    vprun a12-$m-noexec-modified "$NX" "$vp" run -vv build; local sm=$ST
    vprun a12-$m-exec1 "$tmp" "$vp" run -v build; local s3=$ST
    vprun a12-$m-exec2 "$tmp" "$vp" run -v build; local s4=$ST
    ls -la "$NX/vp_run-$UIDN" > "$OUT/a12-$m-noexec-dir.txt" 2>&1
    res "A12 $m noexec1=[$s1 rc=$r1] noexec2=[$s2 rc=$r2] noexec_after_input_change=[$sm] exec1=[$s3] exec2=[$s4]"
    res "A12 $m message: $(oneline "$OUT/a12-$m-noexec-message.txt" 1200)"
  done
}

check_a8() {
  mkdir -p "$W/bin"; gcc -O2 -o "$W/bin/landlock-exec" "$HERE/landlock-exec.c" || { note "a8: gcc failed"; return; }
  local dirs="" d; for d in /usr /lib /lib64 /etc /bin; do [ -d $d ] && dirs="$dirs${dirs:+:}$d"; done
  local cmd="$W/bin/landlock-exec $dirs -- /bin/echo hello"
  res "A8 untracked: $($TO $cmd 2>&1 | tr '\n' '|') rc=$?"
  for m in new2 main; do
    local vp=$VPN; [ $m = main ] && { [ -n "$VPM" ] || continue; vp=$VPM; }
    local R=$W/a8-$m tmp=$T/a8-$m; rm -rf "$R" "$tmp"; mkdir -p "$tmp"; mkrepo "$R" "$cmd"; cd "$R" || return
    vprun a8-$m-run1 "$tmp" "$vp" run -v build; local s1=$ST r1=$RC; cp "$LOG" "$OUT/a8-$m-message.txt"
    vprun a8-$m-run2 "$tmp" "$vp" run -v build; local s2=$ST r2=$RC
    res "A8 $m run1=[$s1 rc=$r1] run2=[$s2 rc=$r2]"
    res "A8 $m message: $(oneline "$OUT/a8-$m-message.txt" 1200)"
  done
}

check_race() {
  local base=$W/race tmp=$T/race k it fails=0 multi=0
  rm -rf "$base" "$tmp"; mkdir -p "$tmp"; for k in 1 2 3 4 5 6 7 8; do mkrepo "$base/r$k"; done
  for it in $(seq "$RACEN"); do
    rm -rf "$tmp/vp_run-$UIDN"; for k in 1 2 3 4 5 6 7 8; do clearcache "$base/r$k"; done
    local pids=()
    for k in 1 2 3 4 5 6 7 8; do
      (cd "$base/r$k" && TMPDIR=$tmp $CPUS $TO "$VPN" run build > "$OUT/logs/race-$it-$k.txt" 2>&1 < /dev/null; echo "rc=$?" >> "$OUT/logs/race-$it-$k.txt") &
      pids+=($!)
    done
    wait "${pids[@]}"
    local bad=0 st
    for k in 1 2 3 4 5 6 7 8; do
      st=$(cd "$base/r$k" && "$NODE" "$UTIL" status .)
      { grep -q '^rc=0$' "$OUT/logs/race-$it-$k.txt" && [[ $st == "build:Miss(NotFound)->Updated exit=0" ]]; } || { bad=$((bad+1)); note "race it=$it r$k status=[$st] log=$(oneline "$OUT/logs/race-$it-$k.txt" 400)"; }
    done
    local n; n=$(ls "$tmp/vp_run-$UIDN" | grep -c '^fspy_preload_'); local other; other=$(ls -A "$tmp/vp_run-$UIDN" | grep -v -E '^(fspy_preload_|vt_client_napi_|run-plan_|task-graph_)' | tr '\n' ' ')
    [ "$n" = 1 ] || multi=$((multi+1)); fails=$((fails+bad))
    echo "race it=$it bad=$bad launchers=$n other=[$other]" >> "$OUT/race-iterations.txt"
  done
  local v=PASS; [ $fails = 0 ] && [ $multi = 0 ] || v=FAIL
  res "RACE verdict=$v iterations=$RACEN processes=8 failed_runs=$fails iterations_without_exactly_one_launcher=$multi"
}

# vp's recorded inputs for repo $1's build task with vp $2 (miss then -vv hit) -> file $3
vp_inputs() {
  local R=$1 vp=$2 out=$3 tmp=$4 label=$5; cd "$R" || return
  vprun $label-run1 "$tmp" "$vp" run build >&2; local s1=$ST
  vprun $label-run2 "$tmp" "$vp" run -vv build >&2; local s2=$ST
  "$NODE" "$UTIL" inputs "$LOG" > "$out"
  echo "[$s1] [$s2]"
}

check_nested() {
  [ -n "$F2" ] && [ -n "$F1" ] || { note "nested skipped: no F2/F1"; return; }
  local base=$W/nested tmp=$T/nested; rm -rf "$base" "$tmp"; mkdir -p "$tmp" "$OUT/nested"
  mkrepo "$base/plain"; local sp; sp=$(vp_inputs "$base/plain" "$VPN" "$OUT/nested/vp-plain.inputs" "$tmp" nested-plain)
  # 1. fspy-cli as a task (a second tracker inside a traced task)
  local combo
  for combo in new2:F2:VPN new2:F1:VPN main:F2:VPM main:F1:VPM; do
    local vm=${combo%%:*} fv=${combo#*:}; fv=${fv%%:*}; local vv=${combo##*:}
    local vp=${!vv} fc=${!fv}; [ -n "$vp" ] || continue
    local tag=vp$vm-$(basename "$fc"); local R=$base/$tag inner=$tmp/$tag-inner.csv
    mkrepo "$R" "$fc -o $inner $NODE build.mjs"
    local s; s=$(vp_inputs "$R" "$vp" "$OUT/nested/$tag.vp.inputs" "$tmp/$tag" nested-$tag)
    (cd "$R" && TMPDIR=$tmp $CPUS $TO "$fc" -o "$tmp/$tag-alone.csv" "$NODE" build.mjs > "$OUT/logs/nested-$tag-alone.txt" 2>&1)
    res "NESTED fspy-cli $tag vp=[$s] task_output=$(oneline "$OUT/logs/nested-$tag-run1.txt" 300) inner_csv=$([ -s "$inner" ] && wc -l < "$inner" || echo none) alone=[$(grep -o 'fspy: .*' "$OUT/logs/nested-$tag-alone.txt")]"
  done
  # 2. a second vp (a process, not inlined) inside a traced task: outer vp X runs `env <vp Y> run build` in a separate
  #    workspace `inner/`; compare outer's recorded inputs with fspy-cli NEW2 around the same command run alone
  for combo in new2:new2 new2:main main:new2; do
    local o=${combo%%:*} i=${combo##*:}; local ov=$VPN iv=$VPN
    [ $o = main ] && ov=$VPM; [ $i = main ] && iv=$VPM; [ -n "$ov" ] && [ -n "$iv" ] || continue
    local tag=vpvp-$o-$i R=$base/vpvp-$o-$i
    mkrepo "$R" "cd inner && env $iv run build"; mkrepo "$R/inner"
    cd "$R" || return
    vprun nested-$tag-run1 "$tmp/$tag" "$ov" run -v build; local s1=$ST r1=$RC; cp "$LOG" "$OUT/nested/$tag-run1.txt"
    vprun nested-$tag-run2 "$tmp/$tag" "$ov" run -vv build; local s2=$ST
    "$NODE" "$UTIL" inputs "$LOG" > "$OUT/nested/$tag.vp.inputs"
    local innerst; innerst=$(cd inner && "$NODE" "$UTIL" status .)
    echo "changed" >> inner/src/input.txt
    vprun nested-$tag-run3 "$tmp/$tag" "$ov" run -v build; local s3=$ST
    (cd "$R/inner" && TMPDIR=$tmp $CPUS $TO "$F2" -o "$tmp/$tag-alone.csv" env "$iv" run build > "$OUT/logs/nested-$tag-alone.txt" 2>&1)
    "$NODE" "$UTIL" csv "$tmp/$tag-alone.csv" "$(hexof "$R")" | grep -v -E '^(Write|Mkdir|ReadWrite) ' > "$OUT/nested/$tag.alone.norm"
    res "NESTED $tag outer1=[$s1 rc=$r1] outer2=[$s2] after_inner_input_change=[$s3] inner_last_summary=[$innerst] inner_line=$(grep -i -E 'not cached|nested' "$OUT/nested/$tag-run1.txt" | sed 's/\x1b\[[0-9;]*m//g' | tr '\n' '|' | cut -c1-300)"
    res "NESTED $tag outer_inputs=$(tr '\n' ',' < "$OUT/nested/$tag.vp.inputs")"
    res "NESTED $tag fspy_new2_alone_reads=$(tr '\n' ',' < "$OUT/nested/$tag.alone.norm")"
  done
  # 3. vp run --dry-run inside a task
  local R=$base/dry; mkrepo "$R"
  cat > "$R/vite.config.ts" <<EOT
export default {
  run: {
    cache: true,
    tasks: {
      build: { command: 'node build.mjs' },
      dry: { command: $("$NODE" -e 'process.stdout.write(JSON.stringify(process.argv[1]))' "$VPN run --dry-run build") },
    },
  },
};
EOT
  cd "$R" || return
  vprun nested-dry-build1 "$tmp" "$VPN" run build; vprun nested-dry-build2 "$tmp" "$VPN" run build; local sb=$ST
  vprun nested-dry-run1 "$tmp" "$VPN" run -v dry; local d1=$ST; cp "$LOG" "$OUT/nested/dry-run1.txt"
  vprun nested-dry-run2 "$tmp" "$VPN" run -vv dry; local d2=$ST
  "$NODE" "$UTIL" inputs "$LOG" > "$OUT/nested/dry.vp.inputs"
  (cd "$R" && TMPDIR=$tmp $CPUS $TO "$F2" -o "$tmp/dry-alone.csv" "$VPN" run --dry-run build > "$OUT/logs/nested-dry-alone.txt" 2>&1)
  "$NODE" "$UTIL" csv "$tmp/dry-alone.csv" "$(hexof "$R")" | grep -v -E '^(Write|Mkdir|ReadWrite) ' > "$OUT/nested/dry.alone.norm"
  res "NESTED dry build2=[$sb] dry1=[$d1] dry2=[$d2] inner_output=$(grep -i -o -E 'cache hit[^|]*|cache miss[^|]*' "$OUT/nested/dry-run1.txt" | head -2 | tr '\n' ';')"
  res "NESTED dry outer_inputs=$(tr '\n' ',' < "$OUT/nested/dry.vp.inputs")"
  res "NESTED dry fspy_new2_alone_reads=$(tr '\n' ',' < "$OUT/nested/dry.alone.norm")"
}

check_seccomp() {
  mkdir -p "$W/bin"; gcc -O2 -o "$W/bin/noseccomp" "$HERE/noseccomp.c" || { note "seccomp: gcc failed"; return; }
  local R=$W/seccomp tmp=$T/seccomp; rm -rf "$R" "$tmp"; mkdir -p "$tmp"; mkrepo "$R"; cd "$R" || return
  vprun seccomp-denied1 "$tmp" "$W/bin/noseccomp" "$VPN" run -v build; local s1=$ST r1=$RC; cp "$LOG" "$OUT/seccomp-message.txt"
  vprun seccomp-denied2 "$tmp" "$W/bin/noseccomp" "$VPN" run -v build; local s2=$ST r2=$RC
  vprun seccomp-allowed1 "$tmp" "$VPN" run build; local s3=$ST
  vprun seccomp-allowed2 "$tmp" "$VPN" run build; local s4=$ST
  local out; out=$(cat "$R/dist/out.txt" 2>/dev/null)
  local v=FAIL
  [[ $r1 == 0 && $s1 == *"NotUpdated(TrackingIncomplete)"* && $s2 != *hit* && $s3 == *"->Updated"* && $s4 == "build:hit exit=0" ]] && v=PASS
  res "SECCOMP verdict=$v denied1=[$s1 rc=$r1] denied2=[$s2 rc=$r2] allowed1=[$s3] allowed2=[$s4] task_output=[$out]"
  res "SECCOMP message: $(grep -i -E 'not cached|seccomp|tracking' "$OUT/seccomp-message.txt" | sed 's/\x1b\[[0-9;]*m//g' | tr '\n' '|')"
}

check_paths() {
  local base=$W/paths tmp=$T/paths; rm -rf "$base" "$tmp"; mkdir -p "$tmp" "$OUT/paths"
  local deep=src; while [ ${#deep} -lt 3700 ]; do deep=$deep/$(printf 'd%.0s' $(seq 120)); done
  local longroot=$base/longroot; while [ ${#longroot} -lt 1000 ]; do longroot=$longroot/$(printf 'r%.0s' $(seq 120)); done
  local names=(spaces nonutf8 nonutf8-file long longroot)
  local roots=("$base/dir with spaces/ünïcödé ✓ 日本/repo" "$base/bad-"$'\xff\xfe'"-bytes/repo" "$base/plain-with-badfile/repo" "$base/deep/repo" "$longroot/repo")
  local i
  for i in 0 1 2 3 4; do
    local n=${names[$i]} R=${roots[$i]} cmd="node build.mjs"
    mkdir -p "$R" || { res "PATHS $n mkdir failed (len ${#R})"; continue; }
    case $n in
      nonutf8) cmd="sh build.sh"; mkrepo "$R" "$cmd"
        printf 'mkdir -p dist\ntr a-z A-Z < src/input.txt > dist/out.txt\n' > "$R/build.sh" ;;
      nonutf8-file) mkrepo "$R"; printf 'bad name\n' > "$R/src/x-"$'\xff'"-y.txt"
        cat > "$R/build.mjs" <<'EOT'
import { mkdirSync, readFileSync, readdirSync, writeFileSync } from 'node:fs';
let n = 0;
for (const f of readdirSync('src', { encoding: 'buffer' })) n += readFileSync(Buffer.concat([Buffer.from('src/'), f])).length;
mkdirSync('dist', { recursive: true }); writeFileSync('dist/out.txt', String(n)); console.log('read', n, 'bytes');
EOT
        ;;
      long) cmd="sh build.sh"; mkrepo "$R" "$cmd"; mkdir -p "$R/$deep"; echo "deep input" > "$R/$deep/input.txt"
        printf 'mkdir -p dist\ntr a-z A-Z < %s/input.txt > dist/out.txt\n' "$deep" > "$R/build.sh" ;;
      *) mkrepo "$R" ;;
    esac
    local abslen=$(( ${#R} + ${#deep} + 11 )); [ $n = long ] || abslen=${#R}
    local h m; h=$(hexof "$R")
    for m in new2 main; do
      local vp=$VPN; [ $m = main ] && { [ -n "$VPM" ] || continue; vp=$VPM; }
      clearcache "$R"; rm -rf "$R/dist"
      local s; s=$(vp_inputs "$R" "$vp" "$OUT/paths/$n.vp$m.inputs" "$tmp/$n" paths-$n-$m)
      res "PATHS $n vp=$m path_len=$abslen runs=$s inputs=$(sed "s#$deep#<DEEP>#g" "$OUT/paths/$n.vp$m.inputs" | tr '\n' ',')"
    done
    clearcache "$R"; rm -rf "$R/dist"
    local f
    for f in F1 F2; do
      local fc=${!f}; [ -n "$fc" ] || continue
      (cd "$R" && TMPDIR=$tmp/$n $CPUS $TO "$fc" -o "$tmp/$n-$f.csv" $cmd > "$OUT/logs/paths-$n-$f.txt" 2>&1)
      "$NODE" "$UTIL" csv "$tmp/$n-$f.csv" "$h" | grep -v -E '^(Write|Mkdir|ReadWrite) |node_modules| dist$' > "$OUT/paths/$n.$f.norm"
      res "PATHS $n fspy-$f: $(grep -o 'fspy: .*' "$OUT/logs/paths-$n-$f.txt") in_repo_reads=$(sed -E 's/^[A-Za-z]+ //' "$OUT/paths/$n.$f.norm" | sort -u | sed "s#$deep#<DEEP>#g" | tr '\n' ',' | cut -c1-600)"
    done
    sed -E 's/^[A-Za-z]+ //; s#^\./##; s#/\.$##; s#^$#.#' "$OUT/paths/$n.F1.norm" | sort -u > "$OUT/paths/$n.F1.paths"
    sed -E 's/ \((folder|listing|missing)\)$//' "$OUT/paths/$n.vpnew2.inputs" | grep -v -E 'node_modules|^dist$' | sort -u > "$OUT/paths/$n.vpnew2.paths"
    diff "$OUT/paths/$n.F1.paths" "$OUT/paths/$n.vpnew2.paths" > "$OUT/paths/$n.F1-vs-vpnew2.diff"
    res "PATHS $n F1_reads_vs_vpnew2_inputs: $(grep '^[<>]' "$OUT/paths/$n.F1-vs-vpnew2.diff" | sed "s#$deep#<DEEP>#g" | tr '\n' ',')"
    diff "$OUT/paths/$n.F1.norm" "$OUT/paths/$n.F2.norm" > "$OUT/paths/$n.F1-vs-F2.diff"
    res "PATHS $n F1_vs_F2_difflines=$(grep -c '^[<>]' "$OUT/paths/$n.F1-vs-F2.diff")"
  done
}

mkb7() { # DIR mixed|cached
  local R=$1 v=$2 k; mkrepo "$R"
  printf 'for i in $(seq 50); do /bin/true; done\n' > "$R/spin.sh"
  cat > "$R/build.mjs" <<'EOT'
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
const n = process.argv[2] ?? '0';
const src = readFileSync('src/input.txt', 'utf8');
mkdirSync('dist', { recursive: true });
writeFileSync(`dist/out-${n}.txt`, src.toUpperCase());
EOT
  {
    echo 'export default { run: { cache: true, tasks: {'
    if [ "$v" = wide ]; then
      local deps=""
      for k in $(seq 16); do
        case $k in 3|8|13) echo "  t$k: { command: 'node build.mjs $k' },";;
          *[02468]) echo "  t$k: { command: 'node -e 0', cache: false },";;
          *) echo "  t$k: { command: 'sh spin.sh', cache: false },";; esac
        deps="$deps${deps:+, }'t$k'"
      done
      echo "  all: { command: 'node -e 0', cache: false, dependsOn: [$deps] },"
    elif [ "$v" = mixed ]; then
      echo "  c1: { command: 'node build.mjs 1' },"
      for k in 1 2 3 4 5 6 7; do echo "  u$k: { command: 'sh spin.sh', cache: false },"; done
      echo "  all: { command: 'node -e 0', cache: false, dependsOn: ['c1', 'u1', 'u2', 'u3', 'u4', 'u5', 'u6', 'u7'] },"
    else
      for k in 1 2 3 4 5 6 7 8; do echo "  c$k: { command: 'node build.mjs $k' },"; done
      echo "  all: { command: 'node -e 0', cache: false, dependsOn: ['c1', 'c2', 'c3', 'c4', 'c5', 'c6', 'c7', 'c8'] },"
    fi
    echo '} } };'
  } > "$R/vite.config.ts"
}

check_b7() {
  local v m
  for v in ${B7VARIANTS:-mixed cached wide}; do
    for m in new2 main; do
      local vp=$VPN; [ $m = main ] && { [ -n "$VPM" ] || continue; vp=$VPM; }
      local R=$W/b7-$v-$m it fails=0 first=""; rm -rf "$R"; mkb7 "$R" $v; cd "$R" || return
      for it in $(seq "$B7N"); do
        local tmp=$T/b7-$v-$m-$it; rm -rf "$tmp"; mkdir -p "$tmp"; clearcache "$R"
        local L=$OUT/logs/b7-$v-$m-$it.txt
        TMPDIR=$tmp $CPUS $TO "$vp" run --concurrency-limit 16 all > "$L" 2>&1 < /dev/null; local rc=$?
        local st; st=$("$NODE" "$UTIL" status .)
        if [ $rc != 0 ] || grep -q -i -E 'text file busy|os error|failed to spawn|spawn' "$L"; then
          fails=$((fails+1)); [ -n "$first" ] || first=$it
          note "b7 $v $m it=$it rc=$rc status=[$st] log=$(oneline "$L" 900)"
        else rm -f "$L"; fi
        rm -rf "$tmp"
      done
      res "B7 variant=$v vp=$m iterations=$B7N failed=$fails first_failed_iteration=${first:-none}"
    done
  done
}

for c in "$@"; do echo "== $c $(date -u +%FT%TZ)"; "check_$c"; done
echo "== done $(date -u +%FT%TZ)"
