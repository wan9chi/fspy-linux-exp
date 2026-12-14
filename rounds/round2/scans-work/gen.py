import json, os, collections, re
W = os.path.expanduser('$EXP/round2/scans-work')
OUT = os.path.expanduser('$EXP/round2/results/scans')
B = json.load(open(f'{W}/b6_full.json')); P = json.load(open(f'{W}/proc_full.json'))
T = json.load(open(f'{W}/next_traces2.json')); PT = json.load(open(f'{W}/proc_traces.json'))
corpus = json.load(open(f'{W}/corpus.json'))
st = collections.Counter(r['scan_status'] for r in B)
failed = [r['repo'] for r in B if r['scan_status'] != 'ok']
RUN = 'https://github.com/wan9chi/fspy-linux-exp/actions/runs/48999326584'
def pair(r, c): return (r['repo'], c['machine'])
strict, broad, n15 = [], [], []
for r in B:
    for c in r['cases']:
        t = T.get(c['dir'], {})
        row = {'repo': r['repo'], 'machine': c['machine'], 'arch': c['arch'], 'case': c['case'], 'dir': c['dir'], 'command': c['command'],
               'next_versions': c['next_versions'], 'version_source': c['version_source'], 'next_cli': bool(t.get('next_bin')),
               'next_swc_binding_loaded': c['next_swc_binding_loaded'], 'swc_wasm_plugins_loaded': c['swc_wasm_plugins_loaded'],
               'round1_classes': c['round1_classes']}
        if c['next16']:
            broad.append(row)
            if row['next_swc_binding_loaded']: strict.append(row)
        elif c['next_swc_binding_loaded']:
            n15.append(row)
flag_keys = ['swcPlugins', 'swcrc_plugins', 'swc_options_plugins', 'swc_plugin_deps_direct', 'swc_plugin_pkgs_transitive', 'jest_workerThreads_true', 'next_jest']
flagged = [r for r in B if any(k in r['flags'] for k in flag_keys[:-1])]
b6_cases = []
for r in flagged:
    for c in r['cases']:
        b6_cases.append({'repo': r['repo'], 'machine': c['machine'], 'case': c['case'], 'command': c['command'], 'flags': sorted(r['flags']),
                         'swc_wasm_plugins_loaded': c['swc_wasm_plugins_loaded'], 'next16': c['next16'], 'round1_classes': c['round1_classes'],
                         'a5_relevant': bool(c['swc_wasm_plugins_loaded']) or (r['b6_flagged'] and c['next_swc_binding_loaded'])})
a5 = {(x['repo'], x['machine'], x['case']) for x in strict} | {(x['repo'], x['machine'], x['case']) for x in b6_cases if x['a5_relevant']}
next_repos = [r for r in B if r['next_lock_versions'] or r['next_direct']]
b6 = {
 'generated': '2026-12-13', 'scan_run': RUN, 'scanner': 'wan9chi/fspy-linux-exp scan/scan.py',
 'corpus_repos': len(B), 'scan_status': dict(st), 'failed_clones': failed,
 'definitions': {
   'ran_next16_strict': 'round-1 trace (main/new1/new2) Reads node_modules/next/dist/bin/next AND a @next/swc native binding (next-swc.*.node), with Next 16 by store path or the lockfile; this is when Next’s SWC (and its Wasmtime plugin runner) is loaded',
   'ran_next16_broad': 'round-1 trace Reads any JS under node_modules/next/dist/ of Next 16 (includes knip/eslint/typecheck/vitest loading next modules in-process without @next/swc)',
   'b6_flagged': 'swcPlugins in a Next config, experimental.plugins in .swcrc or swc options in jest/vite/webpack/vitest configs, a direct @swc/plugin-* or @swc-contrib/* dependency, or Jest workerThreads: true'},
 'summary': {
   'next16_strict_cases': len(strict), 'next16_strict_repo_machine_pairs': len({pair(x, x) for x in strict}), 'next16_strict_repos': len({x['repo'] for x in strict}),
   'next16_broad_cases': len(broad), 'next16_broad_repo_machine_pairs': len({pair(x, x) for x in broad}), 'next16_broad_repos': len({x['repo'] for x in broad}),
   'next15_with_swc_binding_cases': len(n15),
   'round1_stated': '39 cases on 30 repo-machine pairs',
   'b6_flagged_repos': [r['repo'] for r in flagged if r['b6_flagged']],
   'b6_transitive_only_repos': [r['repo'] for r in flagged if not r['b6_flagged']],
   'swc_wasm_plugin_loaded_in_round1': sorted({f"{x['machine']}:{x['repo']}:{x['case']}" for x in broad + n15 if x['swc_wasm_plugins_loaded']}),
   'jest_workerThreads_true': [], 'next_jest_in_source': [],
   'a5_case_list_size': len(a5)},
 'a5_cases': sorted([{'repo': a, 'machine': b, 'case': c} for a, b, c in a5], key=lambda x: (x['repo'], x['machine'], x['case'])),
 'next16_strict': strict, 'next16_broad_only': [x for x in broad if not x['next_swc_binding_loaded']], 'next15_with_swc_binding': n15,
 'flagged_repos': [{'repo': r['repo'], 'commit': r['commit'], 'b6_flagged': r['b6_flagged'], 'flags': r['flags'], 'next_lock_versions': r['next_lock_versions'], 'next_direct': r['next_direct']} for r in flagged],
 'flagged_cases': b6_cases,
 'repos_with_next': [{'repo': r['repo'], 'commit': r['commit'], 'scan_status': r['scan_status'], 'next_lock_versions': r['next_lock_versions'], 'next_direct': r['next_direct'],
                      'next_majors': sorted({v.split('.')[0] for v in r['next_lock_versions']}),
                      'cases': [{'machine': c['machine'], 'case': c['case'], 'command': c['command'], 'ran_next': c['ran_next'], 'next_versions': c['next_versions'], 'next_swc_binding_loaded': c['next_swc_binding_loaded']} for c in r['cases']]} for r in next_repos],
}
for r in B:
    for k in ('jest_workerThreads_true',):
        if k in r['flags']: b6['summary']['jest_workerThreads_true'].append(r['repo'])
    if 'next_jest' in r['flags']: b6['summary']['next_jest_in_source'].append(r['repo'])
json.dump(b6, open(f'{OUT}/b6-scan.json', 'w'), indent=1)

def cmd(s): return (s or '').replace('|', '\\|')[:70]
L = []
s = b6['summary']
L += ['# B6 scan: SWC wasm plugins, Jest worker threads, Next.js 16 cases', '',
      f'Static scan of the {len(B)} round-1 repos at their pinned commits (Actions run {RUN}, `scan/scan.py`, nothing executed), plus the round-1 traces in `results/{{vm,cs,gha}}`. '
      f'{st.get("ok",0)} scanned; {len(failed)} failed: {", ".join(failed)} (all return 404 on GitHub now; their round-1 traces were still checked). Superseded `*.attemptN` result dirs are excluded.', '',
      '## Result', '',
      f'- **B6-flagged repos: 1, boardsesh/boardsesh.** `packages/web/next.config.mjs:488` has `swcPlugins`, and `packages/web/package.json` depends on `@swc-contrib/plugin-graphql-codegen-client-preset` 0.34.0. Its round-1 case c1-typecheck (vm, cs) loaded the plugin\'s `.wasm`. No other round-1 case loaded an SWC wasm plugin.',
      '- Transitive only, not loaded in round 1: SegaraRai/stillwind (`@swc/plugin-prefresh` 13.0.0) and zintljs/zintl (12.19.0), both in `pnpm-lock.yaml` and neither under Next.js. None of their round-1 cases read the plugin. These two are listed but not added to A5.',
      '- No `experimental.plugins` in any `.swcrc` or in swc options for `@swc/jest`, `swc-loader` or `unplugin-swc`. No Jest config has `workerThreads: true`. ubugeeei-prod/vize mentions `workerThreads`, but it is a benchmark field, not Jest. `next/jest` appears only in docs and agent skill files (cloudflare/vinext, Koutaro-Hanabusa/myslides).',
      f'- **Next.js 16 cases (strict): {s["next16_strict_cases"]} cases on {s["next16_strict_repo_machine_pairs"]} repo-machine pairs ({s["next16_strict_repos"]} repos).** In each, the Next CLI ran and loaded `@next/swc`. This is the A5 list.',
      f'- Next.js 16 (broad): {s["next16_broad_cases"]} cases on {s["next16_broad_repo_machine_pairs"]} pairs ({s["next16_broad_repos"]} repos). This adds {len(b6["next16_broad_only"])} cases that loaded Next 16 JS in-process without `@next/swc` (knip, eslint-config-next, typecheck plugins, vitest).',
      f'- Next.js 15 cases that loaded `@next/swc`: {len(n15)}. B6 also applies to Next 15, via Wasmer, but only with a plugin, and these have none. They are listed for completeness.',
      f'- **A5 list: {s["a5_case_list_size"]} cases.** This is the strict Next 16 list. boardsesh c1-typecheck (vm, cs) is in it and is the only flagged case.', '',
      '### Reconciling with round 1 (39 cases on 30 pairs)', '',
      f'I can\'t reproduce round 1\'s count exactly. The strict definition gives {s["next16_strict_cases"]}/{s["next16_strict_repo_machine_pairs"]}. Adding the two Next 15 `@next/swc` cases gives {s["next16_strict_cases"]+len(n15)}/{len({pair(x,x) for x in strict+n15})}. Counting any Next 16 JS gives {s["next16_broad_cases"]}/{s["next16_broad_repo_machine_pairs"]}. '
      'Round 1\'s figure falls between the strict and broad counts. Every case in which the Next CLI started also loaded `@next/swc` (the two sets are identical), so the strict list is the complete set of cases in which Wasmtime could run.', '',
      '## A5 case list (Next 16, Next CLI + @next/swc loaded)', '',
      '| repo | machine | case | Next | command | round-1 classes |', '|---|---|---|---|---|---|']
for x in sorted(strict, key=lambda x: (x['repo'], x['machine'], x['case'])):
    L.append(f"| {x['repo']} | {x['machine']} | {x['case']} | {','.join(x['next_versions'])} | `{cmd(x['command'])}` | {' '.join(x['round1_classes'] or [])} |")
L += ['', '## Next 16 loaded without @next/swc (broad only; not in A5)', '', '| repo | machine | case | Next | command |', '|---|---|---|---|---|']
for x in sorted(b6['next16_broad_only'], key=lambda x: (x['repo'], x['machine'], x['case'])):
    L.append(f"| {x['repo']} | {x['machine']} | {x['case']} | {','.join(x['next_versions'])} ({x['version_source']}) | `{cmd(x['command'])}` |")
L += ['', '## Next 15 with @next/swc loaded (no plugin; for completeness)', '', '| repo | machine | case | Next | command |', '|---|---|---|---|---|']
for x in n15:
    v = ','.join(x['next_versions']) or 'lockfile: ' + ','.join(next((r['next_lock_versions'] for r in B if r['repo'] == x['repo']), []))
    L.append(f"| {x['repo']} | {x['machine']} | {x['case']} | {v} | `{cmd(x['command'])}` |")
L += ['', '## Flagged repos and their round-1 cases', '']
for r in flagged:
    L.append(f"### {r['repo']} ({'B6-flagged' if r['b6_flagged'] else 'transitive only'})")
    for k, v in r['flags'].items(): L.append(f"- {k}: " + '; '.join(v))
    L.append(f"- Next.js (lockfile): {', '.join(r['next_lock_versions']) or 'none'}")
    for c in r['cases']:
        L.append(f"- case {c['machine']}:{c['case']} `{cmd(c['command'])}`: wasm plugins loaded: {', '.join(c['swc_wasm_plugins_loaded']) or 'none'}; round 1 {' '.join(c['round1_classes'] or [])}")
    L.append('')
L += ['## Repos depending on next (lockfile versions; package.json range when there is no lockfile)', '', '| repo | Next (lockfile) | direct ranges | round-1 cases that ran Next |', '|---|---|---|---|']
for r in b6['repos_with_next']:
    ran = [f"{c['machine']}:{c['case']}" + ('*' if c['next_swc_binding_loaded'] else '') for c in r['cases'] if c['ran_next']]
    dr = '; '.join(sorted({d.split(': ', 1)[1] for d in r['next_direct']}))[:60]
    L.append(f"| {r['repo']} | {', '.join(r['next_lock_versions']) or '-'} | {dr or '-'} | {', '.join(ran) or '-'} |")
L += ['', '`*` = `@next/swc` loaded.', '', 'Files: `b6-scan.json` (all data), `raw/shard-*/<owner>__<repo>.json` (scanner output), scripts in `round2/scans-work/`.']
open(f'{OUT}/b6-scan.md', 'w').write('\n'.join(L) + '\n')

# ---------- proc ----------
cls = collections.Counter(h['class'] for r in P for h in r['hits'])
rcls = collections.defaultdict(set)
for r in P:
    for h in r['hits']: rcls[h['class']].add(r['repo'])
trace_cases = {}
for k, v in PT.items():
    if 'attempt' in k: continue
    v2 = sorted(x for x in v if not x.split(':')[-1].startswith('/proc/self'))
    if v2: trace_cases[k] = v2
proc = {'generated': '2026-12-13', 'scan_run': RUN, 'corpus_repos': len(corpus), 'scan_status': dict(st), 'failed_clones': failed,
  'classes': {
    'inside_tree': 'looks up processes the code itself started (own children, process group, own temp paths), so inside the task tree when run as a task; fixed by #1113 if it reads exe',
    'outside_tree': 'looks up processes started outside (already running servers, daemons, installed apps, leftovers of earlier runs). D1 matters only if such a lookup reads /proc/<pid>/exe (or ps-list, pidof/killall by path) from an untraced observer while the target runs inside a traced vp run task',
    'unclear': 'cannot tell', 'self': '/proc/self/* (own identity; not a lookup of another process)', 'remote': 'runs on another host, device or container (adb shell, ssh, in_box)',
    'not_a_lookup': 'string, comment, mock, fixture, or config list', 'doc_mention': 'documentation text'},
  'mechanisms_note': 'Only exe-based lookups are affected by D1. pgrep -f/pkill -f use cmdline (kept by the launcher), pgrep -x/pidof NAME/killall NAME use comm (fixed by #1111 for every observer), pgrep -P/-g use ppid/pgid, and cwd/fd/maps are unaffected',
  'summary': {'hits_by_class': dict(cls), 'repos_by_class': {k: len(v) for k, v in rcls.items()}, 'repos_with_hits': sum(1 for r in P if r['hits']),
              'exe_based_outside_tree_files': sorted({f"{r['repo']}:{h['file']}" for r in P for h in r['hits'] if h['class'] == 'outside_tree' and 'exe' in h['mechanism']}),
              'depends_on_d1_residual_in_round1_cases': [],
              'packages_direct': sorted({f"{r['repo']}: {p['name']}" for r in P for p in r['pkgs_direct']}),
              'packages_transitive': sorted({f"{r['repo']}: {p['name']}@{','.join(p['versions'])}" for r in P for p in r['pkgs_transitive']})},
  'round1_trace_process_enumeration': trace_cases, 'repos': P}
json.dump(proc, open(f'{OUT}/proc-scan.json', 'w'), indent=1)

L = ['# Process-lookup scan (D1 check)', '',
     f'Static scan of the {len(corpus)} round-1 repos at their pinned commits (Actions run {RUN}; nothing executed). {st.get("ok",0)} scanned; failed clones: {", ".join(failed)} (404 now; their round-1 traces were still checked). '
     'Excluded: node_modules, .git, dist, .next, .nuxt, .svelte-kit, .turbo, .yarn, *.min.*, files > 2 MB, and files with lines > 3000 chars. Hits in `.repos/`/`vendor/` copies are kept and marked. Lockfiles were used only to detect packages.', '',
     'Patterns: `/proc` with `exe` or `readlink` within ±3 lines; `pgrep`, `pidof`, `killall`, `pkill`, `ps -C`; imports of `ps-list`, `find-process`, `process-exists`, `fkill`; `process.title =`.', '',
     '## Result', '',
     f'- {sum(1 for r in P if r["hits"])} repos have hits, {sum(cls.values())} hits in total. By class (hits / repos): ' + ', '.join(f"{k} {cls[k]}/{len(rcls[k])}" for k in ('inside_tree', 'outside_tree', 'unclear', 'self', 'remote', 'not_a_lookup', 'doc_mention')) + '.',
     '- **No hit depends on D1\'s residual in a round-1 case.** Every exe-based lookup that a round-1 case could execute targets processes the code itself started, so the observer is traced (#1113): palot c2-test, and AReaL-Harness GUI test cleanup. Every round-1 case runs entirely under `vp run`, so its own lookups are traced observers, and D1 (an untraced observer) cannot arise inside a case. The exe-based outside_tree files that cases read are only bundled or imported (ScoreSaber/encore steam-client.ts by builds; d4research and houston pinnedRuntime.ts by builds/tests), or run against the test\'s own child with a mocked readlink (palot linux-install-lifecycle.ts in c2-test).',
     '- Only exe-based lookups are affected by D1. `pgrep -f`/`pkill -f` match cmdline, which the launcher keeps. `pgrep -x`, `pidof NAME` and `killall NAME` match comm, which #1111 fixed for every observer. `pgrep -P`/`-g`, cwd, fd and maps are unaffected. Most outside_tree hits are by cmdline or comm, or are macOS-only, CI-only, or remote.',
     '- Packages: `find-process` is a direct dependency of tyler-mitchell/type-atlas (`scripts/commands/stop-dev-servers.ts`, a manual `dev-stop` command; round-1 c1-lint only loads it). Transitive: ' + '; '.join(proc['summary']['packages_transitive']) + '. No repo imports ps-list, process-exists or fkill in source.',
     '- `process.title =`: boburning/portcove (markers its own lock holders look up; cmdline works under the launcher) and nkzw-tech/fate (terminal title). Inside the tree, unaffected.', '',
     '### Hits shaped like D1 (exe lookup of processes started elsewhere); none run by a round-1 case', '',
     '- **freecorps/freecorpsNFE `scripts/lib/worktree/exec.mjs:203`**: `if (readlinkSync(`/proc/${pid}/exe`)... === target)`. Worktree cleanup kills Convex\'s detached Node executors (reparented to init) by exe == the worktree\'s private Node runtime. It would miss them only if `convex dev` ran inside a cached (traced) `vp run` task and the cleanup ran outside `vp run`. Dev servers aren\'t cached tasks, and no round-1 case reads the file. `orphans.mjs:90` matches exe **or** cwd, so cwd still finds traced processes.',
     '- **t3code family `apps/server/src/{cloud,service,daemon}/pinnedRuntime.ts`** (pingdotgg/t3code, AnnaSuSu/Cadro, ZelinZhu-Richard/z9code, deathemperor/infinitus, dimaggi-ai/d4research, goat-si/goat, Mr-Dark-debug/Moonfold, raylee-ai/lancer, supabitapp/supaterm, theogmiguel/houston): before pruning an old runtime, the server reads `/proc/<pid>/exe` of running pids. A runtime started inside a traced task would look unused. This is app runtime (the t3 server), not a task. Round-1 build/test cases only bundle or import the module.',
     '- **ItsWendell/palot `apps/desktop/scripts/linux-install-lifecycle.ts:13`**: scans /proc for running instances of the installed app by exe. In real use the app runs outside any task. c2-test exercises it with its own child (inside, the B4 case, A7).',
     '- Desktop-app runtime exe checks of foreign processes, not tasks: goat-si/goat cua (`ComputerUseLeaseProxyCli.ts`, `cuaDriverManifest.ts`), mubeda/BibCode `ui_process_observer/linux.rs`, theogmiguel/houston `v1_daemon.rs` (falls back to comm), ScoreSaber/encore `steam-client.ts` (Steam runs outside, so its exe is real), Phoenixmatrix/timelines `tools/agent/browsers.ts` (also cwd/maps), t3-family `LinuxProcessIdentity.ts`.', '',
     '### Notable inside-tree exe lookup', '',
     '- **areal-project/AReaL-Harness `clients/gui/scripts/support/host-cleanup.cjs:66`**: test cleanup reads `/proc/<host pid>/exe` of the detached Host its CLI started and **executes that path** (`<exe> host stop ...`), then compares exe again before SIGTERM. Both observer and target are traced, so #1113 fixes it. Under NEW1 it would exec the launcher, then fall back to SIGTERM. Round-1 cases c2/c4/c5/c6 (vm, cs) read the file, all PASS. §5 should keep these cases.', '',
     '## Round-1 traces: cases that enumerated processes at runtime', '',
     'From the traces: `ReadDir /proc`, Reads of `/usr/bin/{ps,pgrep}`, and loads of tree-kill/pidtree/find-process. The traces contain no `/proc/<pid>/*` reads at all (only `/proc/self/*`), so they can\'t show exe lookups. ps (procps) names processes by comm/cmdline. tree-kill and pidtree walk ppid. All of these are traced observers inside the task.', '',
     '| case | evidence | round-1 classes |', '|---|---|---|']
clsmap = {}
for e in corpus:
    for d in e['dirs']:
        for c in d['cases']: clsmap[(d['machine'], d['dir'], c['id'])] = c['classes']
RES = os.path.expanduser('$EXP/results')
for k, v in sorted(trace_cases.items()):
    m, dn, sub = k.split('/'); cid = json.load(open(f'{RES}/{k}/case.json'))['id']
    ev = sorted({x.split(':', 1)[1] if x.split(':')[0] in ('main', 'new1', 'new2') else x for x in v})
    L.append(f"| {m}:{dn.replace('__','/')}:{cid} | {', '.join(ev)} | {' '.join(clsmap.get((m, dn, cid)) or [])} |")
L += ['', '## Hits per repo', '', 'Grouped by file. Class, mechanism, note; then `file:line` and a snippet for each hit (doc_mention and not_a_lookup hits are summarised). "cases" = round-1 cases whose traces read the file (reading is not always executing: builds bundle and typecheckers parse).', '']
for r in sorted(P, key=lambda r: r['repo'].lower()):
    if not r['hits'] and not r['round1_trace_evidence'] and not r['pkgs_direct'] and not r['pkgs_transitive']: continue
    L.append(f"### {r['repo']} ({r['commit'][:12]})")
    if r['pkgs_direct']: L.append('- direct deps: ' + ', '.join(f"{p['name']} ({p['file']})" for p in r['pkgs_direct']))
    if r['pkgs_transitive']: L.append('- transitive (lockfile): ' + ', '.join(f"{p['name']}@{','.join(p['versions'])}" for p in r['pkgs_transitive']))
    if r['round1_trace_evidence']:
        L.append('- round-1 trace evidence: ' + '; '.join(f"{k.split('/')[0]}:{k.split('/')[-1]}: {', '.join(sorted(set(x.split(':',1)[1] if x.split(':')[0] in ('main','new1','new2') else x for x in v)))}" for k, v in r['round1_trace_evidence'].items()))
    byfile = collections.OrderedDict()
    for h in r['hits']: byfile.setdefault(h['file'], []).append(h)
    quiet = collections.Counter()
    for f, hs in byfile.items():
        h0 = hs[0]
        if h0['class'] in ('doc_mention', 'not_a_lookup'):
            quiet[h0['class']] += len(hs); continue
        rc = h0['read_by_round1_cases']
        L.append(f"- **{h0['class']}** [{h0['mechanism']}] `{f}` ({h0['area']}): {h0['note']}" + (f" — cases: {', '.join(rc[:6])}{' …' if len(rc) > 6 else ''}" if rc else ''))
        for h in hs[:6]:
            L.append(f"  - `{f}:{h['line']}` {h['kind']}: `{h['snippet'][:120].replace('`', '´')}`")
        if len(hs) > 6: L.append(f"  - … {len(hs) - 6} more")
    if quiet: L.append('- also: ' + ', '.join(f"{n} {k}" for k, n in quiet.items()) + ' (in ' + ', '.join(sorted({f for f, hs in byfile.items() if hs[0]['class'] in quiet}))[:300] + ')')
    L.append('- round-1 cases: ' + '; '.join(f"{c['machine']}:{c['case']} `{cmd(c['command'])}`" for c in r['cases']))
    L.append('')
L += ['Files: `proc-scan.json` (every hit with a 9-line context in `raw/`), `raw/shard-*/` (scanner output), classifications in `round2/scans-work/classify.tsv`.']
open(f'{OUT}/proc-scan.md', 'w').write('\n'.join(L) + '\n')
print(json.dumps(b6['summary'], indent=0)[:1500]); print(proc['summary']['hits_by_class'], proc['summary']['repos_by_class'])
