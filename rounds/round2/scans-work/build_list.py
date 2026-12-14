import json, os, sys, re, glob
root = os.path.expanduser('$EXP/results')
repos = {}
cases = []  # per repo dir
for m in ('vm','cs','gha'):
    for d in sorted(glob.glob(f'{root}/{m}/*/')):
        rj = os.path.join(d,'repo.json')
        if not os.path.exists(rj): continue
        r = json.load(open(rj))
        name = r['repo']; base = os.path.basename(d.rstrip('/'))
        e = repos.setdefault(name, {'repo': name, 'commits': set(), 'dirs': []})
        e['commits'].add((r.get('commit'), r.get('commit_used'), r.get('commit_fallback')))
        done = {}
        dp = os.path.join(d,'done')
        if os.path.exists(dp):
            try: done = json.load(open(dp)).get('classes', {})
            except Exception: pass
        e['dirs'].append({'machine': m, 'dir': base, 'arch': r.get('arch'), 'js_root': r.get('js_root'),
            'cases': [{'id': c['id'], 'line': c.get('line'), 'cwd': c.get('cwd'), 'args': c.get('args'),
                       'classes': done.get(c['id'])} for c in r.get('cases', [])]})
# report table
tab = {}
for line in open(os.path.expanduser('$EXP/REPORT.md')):
    mm = re.match(r'\| ([^|/ ]+/[^| ]+) \| ([0-9a-f]{40}) \|', line)
    if mm: tab[mm.group(1)] = mm.group(2)
print('report rows', len(tab), 'result repos', len(repos), file=sys.stderr)
out = []
for name in sorted(set(tab) | set(repos)):
    e = repos.get(name, {'commits': set(), 'dirs': []})
    cs = e['commits']
    used = {c[1] for c in cs if c[1]}
    if len(used) > 1: print('multi commit', name, cs, file=sys.stderr)
    sha = tab.get(name) or (sorted(used)[0] if used else None)
    if name in tab and used and tab[name] not in used: print('mismatch', name, tab[name], used, file=sys.stderr)
    if name not in tab: print('not in report', name, file=sys.stderr)
    if name not in repos: print('no results', name, file=sys.stderr)
    out.append({'repo': name, 'commit': sha, 'fallback': any(c[2] for c in cs), 'dirs': e['dirs']})
json.dump(out, open(sys.argv[1],'w'), indent=1)
with open(sys.argv[2],'w') as f:
    for o in out: f.write(f"{o['repo']} {o['commit']}\n")
