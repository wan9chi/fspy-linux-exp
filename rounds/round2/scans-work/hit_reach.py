import json, glob, os, gzip, re, collections
RAW=os.path.expanduser('$EXP/round2/results/scans/raw')
RES=os.path.expanduser('$EXP/results')
files=collections.defaultdict(set)
for p in glob.glob(f'{RAW}/shard-*/*.json'):
    if p.endswith('.status.json'): continue
    d=json.load(open(p))
    for h in d['proc']['hits']: files[d['repo']].add(h['file'])
reach={}
for repo, fs in files.items():
    dn=repo.replace('/','__')
    for cj in glob.glob(f'{RES}/*/{dn}/*/case.json'):
        cd=os.path.dirname(cj); key='/'.join(cd.split('/')[-3:])
        got=set()
        for t in ('main','new1','new2'):
            p=os.path.join(cd,f'{t}.raw.gz')
            if not os.path.exists(p): continue
            with gzip.open(p,'rt',errors='replace') as f:
                for line in f:
                    i=line.find('/'+dn+'/')
                    if i<0 or not line.startswith('"Read'): continue
                    rel=line[i+len(dn)+2:].split('""')[0]
                    if rel in fs: got.add(rel)
        for rel in got: reach.setdefault(f'{repo}|{rel}',[]).append(key)
json.dump(reach,open(os.path.expanduser('$EXP/round2/scans-work/hit_reach.json'),'w'),indent=1)
print(len(reach)); [print(k,v) for k,v in sorted(reach.items())]
