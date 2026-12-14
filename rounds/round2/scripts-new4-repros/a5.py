# a5.py SCAN_MD R6_DIR: A5 rows (b6-scan.md table) against R6 (new4-diff) results; vm -> arm, gha/cs -> x86.
import json, os, re, sys, glob
scan, root = sys.argv[1], sys.argv[2]
rows = []
for l in open(scan):
    m = re.match(r'\| ([^|]+/[^|]+) \| (gha|vm|cs) \| (c[^ |]+) \| ([0-9.]+) \|', l)
    if m: rows.append((m.group(1).strip(), m.group(2), m.group(3)))
    if l.startswith('## Next 16 loaded without'): break
idx = {}
for p in glob.glob(os.path.join(root, '*/s*/results/*/*/runs.json')):
    parts = p.split(os.sep); arch = parts[-6]; slug = parts[-3]; case = parts[-2]
    idx[(arch, slug, case)] = os.path.dirname(p)
def segv(d, m):
    try: e = open(os.path.join(d, m + '.err'), errors='replace').read()
    except OSError: return False
    return 'Segmentation fault' in e or 'SIGSEGV' in e or 'signal: 11' in e
for repo, mach, case in rows:
    arch = 'arm' if mach == 'vm' else 'x86'
    d = idx.get((arch, repo.replace('/', '__'), case))
    if not d:
        print(f'{repo} | {mach}->{arch} | {case} | NOT_IN_R6_YET'); continue
    r = json.load(open(os.path.join(d, 'runs.json')))
    try: cls = json.load(open(os.path.join(d, 'result.json'))).get('classes')
    except Exception: cls = None
    out = []
    for m in ('untracked', 'main', 'new1', 'new2'):
        keys = [k for k in r if k == m or k.startswith(m + '_')]
        out.append(m + '=' + ','.join(f"{r[k].get('rc')}{'S' if segv(d, k) else ''}" for k in keys if isinstance(r[k], dict)))
    print(f'{repo} | {mach}->{arch} | {case} | ' + ' '.join(out) + f' | {cls}')
