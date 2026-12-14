import gzip, json, os, re, sys, glob
root = os.path.expanduser('$EXP/results')
# versioned store paths: pnpm .pnpm/next@V, bun .bun/next@V, yarn berry cache next-npm-V
VREG = re.compile(r'(?:\.pnpm|\.bun)/next@(\d+\.\d+\.\d+[\w.+-]*?)(?:_|\(|/)|/next-npm-(\d+\.\d+\.\d+[\w.+-]*?)-[0-9a-f]{6,}')
FLAT = re.compile(r'/node_modules/next/(dist/|package\.json)')
SWCNODE = re.compile(r'@next/swc-[\w-]+|next-swc\.[\w-]+\.node|swc[-_]wasm|/@swc/plugin-[\w.-]+|/@swc-contrib/[\w.-]+|\.wasm"')
out = {}
for m in ('vm','cs','gha'):
    for cd in sorted(glob.glob(f'{root}/{m}/*/*/')):
        cj = os.path.join(cd, 'case.json')
        if not os.path.exists(cj): continue
        key = f"{m}/{os.path.relpath(cd, f'{root}/{m}').rstrip('/')}"
        vers, flat, swc = set(), False, set()
        traces = []
        for t in ('main', 'new1', 'new2'):
            p = os.path.join(cd, f'{t}.raw.gz')
            if not os.path.exists(p): continue
            traces.append(t)
            try:
                with gzip.open(p, 'rt', errors='replace') as f:
                    for line in f:
                        if 'next' not in line and 'swc' not in line and '.wasm' not in line: continue
                        for mm in VREG.finditer(line):
                            vers.add(mm.group(1) or mm.group(2))
                        if FLAT.search(line): flat = True
                        for mm in SWCNODE.finditer(line):
                            s = mm.group(0)
                            if s.endswith('.wasm"'):
                                # keep only wasm under swc plugin-ish paths
                                if 'swc' in line or 'plugin' in line:
                                    swc.add(re.search(r'[^/"]+\.wasm', line).group(0))
                            else: swc.add(s)
            except Exception as e:
                print('err', p, e, file=sys.stderr)
        if vers or flat or swc:
            out[key] = {'versions': sorted(vers), 'flat_next': flat, 'swc': sorted(swc), 'traces': traces}
json.dump(out, open(sys.argv[1], 'w'), indent=1)
print(len(out))
