import gzip, json, os, re, sys, glob, collections
root = os.path.expanduser('$EXP/results')
PROC = re.compile(r'^"(\w+)\(""/proc/(\d+|self|thread-self)(/task/\d+)?/(exe|cmdline|comm|stat|status|cwd|environ)""\)"')
PROCDIR = re.compile(r'^"ReadDir\(""/proc""\)"')
PKG = re.compile(r'/node_modules/(ps-list|find-process|process-exists|fkill|pidtree|pidusage|ps-tree|tree-kill)/')
BINS = re.compile(r'^"Read\(""(?:/usr)?/s?bin/(pgrep|pidof|killall|pkill|ps)""\)"')
out = {}
for m in ('vm','cs','gha'):
    for cd in sorted(glob.glob(f'{root}/{m}/*/*/')):
        if not os.path.exists(os.path.join(cd, 'case.json')): continue
        key = f"{m}/{os.path.relpath(cd, f'{root}/{m}').rstrip('/')}"
        r = collections.defaultdict(set)
        for t in ('main', 'new1', 'new2'):
            p = os.path.join(cd, f'{t}.raw.gz')
            if not os.path.exists(p): continue
            with gzip.open(p, 'rt', errors='replace') as f:
                for line in f:
                    if '/proc' in line:
                        mm = PROC.match(line)
                        if mm:
                            who = 'self' if mm.group(2) in ('self', 'thread-self') else 'pid'
                            r[f'{t}:/proc/{who}/{mm.group(4)}'].add(mm.group(2))
                        if PROCDIR.match(line): r[f'{t}:ReadDir /proc'].add('1')
                    mm = PKG.search(line)
                    if mm: r[f'pkg:{mm.group(1)}'].add(t)
                    mm = BINS.match(line)
                    if mm: r[f'bin:{mm.group(1)}'].add(t)
        if r:
            out[key] = {k: (len(v) if ':/proc/pid/' in k else sorted(v)) for k, v in r.items()}
json.dump(out, open(sys.argv[1], 'w'), indent=1)
c = collections.Counter(k.split(':',1)[1] if k.split(':')[0] in ('main','new1','new2') else k for v in out.values() for k in v)
print(len(out)); [print(k, n) for k, n in c.most_common()]
