import json, os, re, sys, glob, collections
W = os.path.expanduser('$EXP/round2/scans-work')
RAW = os.path.expanduser('$EXP/round2/results/scans/raw')
corpus = json.load(open(f'{W}/corpus.json'))
traces = json.load(open(f'{W}/next_traces2.json'))
scans, status = {}, {}
for p in glob.glob(f'{RAW}/**/*.status.json', recursive=True):
    s = json.load(open(p)); status[s['repo']] = s
    j = p[:-len('.status.json')] + '.json'
    if os.path.exists(j) and os.path.getsize(j) > 0:
        try: scans[s['repo']] = json.load(open(j))
        except Exception as e: s['status'] += '+bad_json'
RES = os.path.expanduser('$EXP/results')
CASEDIR = {}
for cj in glob.glob(f'{RES}/*/*/*/case.json'):
    cd = os.path.dirname(cj); m, d, sub = cd.split('/')[-3:]
    CASEDIR[(m, d, json.load(open(cj))['id'])] = f'{m}/{d}/{sub}'
def cases_of(e):
    out = []
    for d in e['dirs']:
        if re.search(r'\.attempt\d+$', d['dir']): continue
        for c in d['cases']:
            key = CASEDIR.get((d['machine'], d['dir'], c['id']), f"{d['machine']}/{d['dir']}/{c['id']}")
            out.append({'machine': d['machine'], 'arch': d['arch'], 'case': c['id'], 'line': c['line'], 'classes': c['classes'], 'key': key, 'has_dir': (d['machine'], d['dir'], c['id']) in CASEDIR, 'trace': traces.get(key)})
    return out
def major(v): return v.split('.')[0]
json.dump({'corpus': len(corpus), 'status': collections.Counter(s['status'] for s in status.values())}, sys.stdout, default=str); print()
missing = [e['repo'] for e in corpus if e['repo'] not in status]
print('no status', missing)

# ---------------- B6 ----------------
SRC_AREAS = lambda f: not re.search(r'(^|/)(docs?|\.agents)/|\.(md|mdx|log|txt)$|(^|/)\.github/', f)
b6_repos = []
for e in corpus:
    name = e['repo']; s = scans.get(name); st = status.get(name, {}).get('status')
    cs = cases_of(e)
    lock_next = sorted({v for h in (s['b6']['next_lock'] if s else []) for v in h['versions']})
    direct_next = [f"{h['file']}: {h['range']}" for h in (s['b6']['next_direct'] if s else [])]
    lock_majors = {major(v) for v in lock_next}
    flags = {}
    if s:
        b = s['b6']
        sp = [h for h in b['swcPlugins'] if SRC_AREAS(h['file'])]
        if sp: flags['swcPlugins'] = [f"{h['file']}:{h['line']}" for h in sp]
        if b['swcrc_plugins']: flags['swcrc_plugins'] = [f"{h['file']}:{h['line']}" for h in b['swcrc_plugins']]
        if b['swc_options_plugins']: flags['swc_options_plugins'] = [f"{h['file']}:{h['line']}" for h in b['swc_options_plugins']]
        if b['swc_plugin_deps_direct']: flags['swc_plugin_deps_direct'] = [f"{h['file']}: {h['name']}@{h['range']}" for h in b['swc_plugin_deps_direct']]
        lockonly = [f"{h['file']}: {h['name']}@{','.join(h['versions'])}" for h in b['swc_plugin_pkgs_lock']
                    if not any(d['name'] == h['name'] for d in b['swc_plugin_deps_direct'])]
        if lockonly: flags['swc_plugin_pkgs_transitive'] = lockonly
        wt = [h for h in b['workerThreads'] if re.search(r'workerThreads["\']?\s*:\s*true', h['snippet'])]
        if wt: flags['jest_workerThreads_true'] = [f"{h['file']}:{h['line']}" + (' (with next/jest)' if h['file_has_next_jest'] else '') for h in wt]
        nj = [h for h in b['next_jest'] if SRC_AREAS(h['file'])]
        if nj: flags['next_jest'] = [f"{h['file']}:{h['line']}" for h in nj]
    case_rows = []
    for c in cs:
        t = c['trace'] or {}
        vers = set(t.get('dist_versions', [])) | set(t.get('swc_versions', []))
        src = 'store path'
        if not vers and t.get('dist_flat'):
            if len(lock_majors) == 1: vers = set(lock_next); src = 'lockfile'
            elif lock_next: vers = set(lock_next); src = 'lockfile (several majors)'
            else: src = 'unknown'
        ran_next = bool(t.get('dist_versions') or t.get('dist_flat'))
        c2 = {'dir': c['key'], 'machine': c['machine'], 'arch': c['arch'], 'case': c['case'], 'command': c['line'], 'round1_classes': c['classes'],
              'ran_next': ran_next, 'next_versions': sorted(vers), 'version_source': src if ran_next else None,
              'next_swc_binding_loaded': bool(t.get('swc_node')), 'swc_wasm_plugins_loaded': t.get('wasm_plugins', [])}
        c2['next16'] = ran_next and any(major(v) == '16' for v in vers)
        case_rows.append(c2)
    real_flags = {k: v for k, v in flags.items() if k not in ('next_jest',)}
    b6_repos.append({'repo': name, 'commit': e['commit'], 'scan_status': st, 'flags': flags,
                     'b6_flagged': bool({'swcPlugins', 'swcrc_plugins', 'swc_options_plugins', 'swc_plugin_deps_direct', 'jest_workerThreads_true'} & set(flags)),
                     'next_lock_versions': lock_next, 'next_direct': direct_next, 'cases': case_rows})
json.dump(b6_repos, open(f'{W}/b6_full.json', 'w'), indent=1)
n16 = [(r['repo'], c) for r in b6_repos for c in r['cases'] if c['next16']]
print('next16 cases', len(n16), 'pairs', len({(r, c['machine']) for r, c in n16}))
print('with swc binding', sum(c['next_swc_binding_loaded'] for _, c in n16), len({(r, c['machine']) for r, c in n16 if c['next_swc_binding_loaded']}))
amb = [(r['repo'], c['machine'], c['case'], c['next_versions'], c['version_source']) for r in b6_repos for c in r['cases'] if c['ran_next'] and c['version_source'] != 'store path']
for a in amb: print('  flat', a)
print('flagged', [(r['repo'], list(r['flags'])) for r in b6_repos if r['flags']])

# ---------------- process lookups ----------------
rules = []
for l in open(f'{W}/classify.tsv'):
    if l.startswith('#') or not l.strip(): continue
    f = l.rstrip('\n').split('\t')
    rules.append(f)
def classify(repo, file, area):
    best = None
    for r, pat, cls, mech, note in rules:
        if r != repo: continue
        if pat == file or (pat.endswith('*') and file.startswith(pat[:-1])):
            if best is None or len(pat) > len(best[0]): best = (pat, cls, mech, note)
    if best: return best[1:]
    if area == 'doc': return ('doc_mention', '-', 'documentation text')
    return None
reach = json.load(open(f'{W}/hit_reach.json'))
ptr = json.load(open(f'{W}/proc_traces.json'))
kindmap = {}
for cj in glob.glob(f'{RES}/*/*/*/case.json'):
    c = json.load(open(cj)); kindmap['/'.join(os.path.dirname(cj).split('/')[-3:])] = c.get('kind')
proc_repos, unclassified = [], set()
for e in corpus:
    name = e['repo']; s = scans.get(name)
    cs = cases_of(e)
    hits = []
    for h in (s['proc']['hits'] if s else []):
        c = classify(name, h['file'], h['area'])
        if c is None: unclassified.add((name, h['file'])); c = ('unclear', '?', 'not reviewed')
        rk = [k for k in reach.get(f"{name}|{h['file']}", []) if 'attempt' not in k]
        hits.append({'file': h['file'], 'line': h['line'], 'kind': h['kind'], 'area': h['area'], 'snippet': h['snippet'][:160],
                     'class': c[0], 'mechanism': c[1], 'note': c[2],
                     'read_by_round1_cases': [f"{k.split('/')[0]}:{k.split('/')[-1]} ({kindmap.get(k)})" for k in rk]})
    tr = {c['key']: ptr[c['key']] for c in cs if c['key'] in ptr}
    tr = {k: {kk: vv for kk, vv in v.items() if 'self' not in kk} for k, v in tr.items()}
    tr = {k: v for k, v in tr.items() if v}
    pd = s['proc']['pkgs_direct'] if s else []
    pl = s['proc']['pkgs_lock'] if s else []
    if hits or tr or pd or pl:
        proc_repos.append({'repo': name, 'commit': e['commit'], 'scan_status': status.get(name, {}).get('status'),
                           'pkgs_direct': pd, 'pkgs_transitive': [x for x in pl if not any(d['name'] == x['name'] for d in pd)],
                           'hits': hits, 'round1_trace_evidence': tr,
                           'cases': [{'dir': c['key'], 'machine': c['machine'], 'case': c['case'], 'command': c['line'], 'round1_classes': c['classes']} for c in cs]})
json.dump(proc_repos, open(f'{W}/proc_full.json', 'w'), indent=1)
print('unclassified non-doc groups', len(unclassified))
for u in sorted(unclassified): print('  ', u)
cnt = collections.Counter(h['class'] for r in proc_repos for h in r['hits'])
print('hits by class', cnt, 'repos with hits', sum(1 for r in proc_repos if r['hits']))
