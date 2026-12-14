import gzip, json, os, re, sys, glob
root = os.path.expanduser('$EXP/results')
# Next's own JS: .../next@V.../node_modules/next/dist/... or flat .../node_modules/next/dist/...
DIST = re.compile(r'^"Read\(""([^"]*?)/node_modules/next/dist/[^"]+\.(?:js|cjs|mjs)""\)"')
VER = re.compile(r'(?:\.pnpm|\.bun)/next@(\d+\.\d+\.\d+[\w.-]*?)(?:[_+(/]|$)|/next-npm-(\d+\.\d+\.\d+[\w.-]*?)-[0-9a-f]{6,}')
SWCN = re.compile(r'^"Read\(""[^"]*/next-swc\.[\w-]+\.node""\)"')
SWCV = re.compile(r'@next/swc-[\w-]+@(\d+\.\d+\.\d+[\w.-]*?)(?:[_+(/]|$)')
WASMPLUG = re.compile(r'^"Read\(""[^"]*/(@swc/plugin-[\w.-]+|@swc-contrib/[\w.-]+|swc[\w-]*plugin[\w-]*)/[^"]*\.wasm""\)"')
BIN = re.compile(r'^"Read\(""[^"]*/node_modules/next/dist/bin/next""\)"')
out = {}
for m in ('vm','cs','gha'):
    for cd in sorted(glob.glob(f'{root}/{m}/*/*/')):
        if not os.path.exists(os.path.join(cd, 'case.json')): continue
        key = f"{m}/{os.path.relpath(cd, f'{root}/{m}').rstrip('/')}"
        r = {'dist_versions': set(), 'dist_flat': False, 'swc_node': False, 'swc_versions': set(), 'wasm_plugins': set(), 'next_bin': False}
        for t in ('main', 'new1', 'new2'):
            p = os.path.join(cd, f'{t}.raw.gz')
            if not os.path.exists(p): continue
            with gzip.open(p, 'rt', errors='replace') as f:
                for line in f:
                    if 'next' not in line and 'swc' not in line: continue
                    mm = DIST.match(line)
                    if mm:
                        v = VER.search(mm.group(1))
                        if v: r['dist_versions'].add(v.group(1) or v.group(2))
                        else: r['dist_flat'] = True
                    if BIN.match(line): r['next_bin'] = True
                    if SWCN.match(line):
                        r['swc_node'] = True
                        v = SWCV.search(line)
                        if v: r['swc_versions'].add(v.group(1))
                    mm = WASMPLUG.match(line)
                    if mm: r['wasm_plugins'].add(mm.group(1))
        if r['dist_versions'] or r['dist_flat'] or r['swc_node'] or r['wasm_plugins']:
            out[key] = {k: (sorted(v) if isinstance(v, set) else v) for k, v in r.items()}
json.dump(out, open(sys.argv[1], 'w'), indent=1)
print(len(out))
