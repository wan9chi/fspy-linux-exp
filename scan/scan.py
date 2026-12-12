#!/usr/bin/env python3
"""Static scan of one checkout (untrusted data; nothing is executed).

Usage: python3 -I scan/scan.py <checkout-dir> <repo> <commit> > result.json

B6: SWC wasm plugins (Next.js swcPlugins, .swcrc / swc-loader / @swc/jest / unplugin-swc
experimental.plugins, @swc/plugin-* and @swc-contrib/* packages), Jest workerThreads,
next/jest, Next.js versions.
D1: process lookups (/proc/<pid>/exe, pgrep, pidof, killall, pkill, ps -C, ps-list,
find-process, process-exists, fkill, process.title).
"""
import json, os, re, sys

ROOT, REPO, COMMIT = sys.argv[1], sys.argv[2], sys.argv[3]
EXCL_DIRS = {'node_modules', '.git', 'dist', '.next', '.nuxt', '.svelte-kit', '.turbo', '.yarn', 'bower_components'}
LOCKS = {'pnpm-lock.yaml', 'package-lock.json', 'npm-shrinkwrap.json', 'yarn.lock', 'bun.lock', 'bun.lockb', 'deno.lock'}
BIN_EXT = {'.png', '.jpg', '.jpeg', '.gif', '.webp', '.ico', '.icns', '.svg', '.woff', '.woff2', '.ttf', '.otf', '.eot',
           '.pdf', '.zip', '.gz', '.tgz', '.xz', '.bz2', '.zst', '.wasm', '.node', '.so', '.dylib', '.dll', '.exe',
           '.mp3', '.mp4', '.webm', '.mov', '.avi', '.wav', '.ogg', '.flac', '.psd', '.bin', '.dat', '.db', '.sqlite',
           '.jar', '.class', '.pyc', '.o', '.a', '.lockb', '.map', '.snap', '.glb', '.gltf', '.hdr', '.ktx2', '.avif'}
MAX_SIZE = 2_000_000
MINIFIED_LINE = 3000
SNIP = 200

def snip(s):
    s = s.strip()
    return s if len(s) <= SNIP else s[:SNIP] + '...'

def ctx(lines, i, n=4):
    lo, hi = max(0, i - n), min(len(lines), i + n + 1)
    return [f'{j + 1}: {snip(lines[j])}' for j in range(lo, hi)]

def area(rel):
    p = rel.lower()
    parts = p.split('/')
    if p.startswith('.github/') or p.startswith('.circleci/') or p.startswith('.gitlab') or 'azure-pipelines' in p:
        return 'ci'
    if any(x in ('test', 'tests', '__tests__', 'spec', 'e2e', 'fixtures', '__mocks__') for x in parts) or re.search(r'\.(test|spec)\.', p):
        return 'test'
    if any(x in ('scripts', 'script', 'bin', 'tools', 'tooling') for x in parts) or p.endswith(('.sh', '.bash', '.ps1', 'makefile', 'justfile')):
        return 'script'
    if any(x in ('vendor', 'vendored', 'third_party', 'third-party', 'external') for x in parts):
        return 'vendored'
    if p.endswith(('.md', '.mdx', '.rst', '.txt', '.adoc')):
        return 'doc'
    if os.path.basename(p) == 'package.json':
        return 'package.json'
    return 'source'

PROC_PKGS = ['ps-list', 'find-process', 'process-exists', 'fkill']
SWC_PKG_RE = re.compile(r'^(@swc/plugin-[\w.-]+|@swc-contrib/[\w.-]+)$')
CONFIG_RE = re.compile(r'(^|/)(jest|vite|vitest|webpack|rspack|rsbuild|rollup|rolldown|tsup|next|craco|storybook[^/]*|main)\.config\.[cm]?[jt]s$|(^|/)\.storybook/main\.[cm]?[jt]s$|(^|/)\.swcrc$|(^|/)jest\.[\w.-]*config[\w.-]*\.[cm]?[jt]s(on)?$')

res = {'repo': REPO, 'commit': COMMIT, 'files_scanned': 0, 'skipped': {'large': [], 'minified': [], 'binary': 0},
       'b6': {'swcPlugins': [], 'swcrc_plugins': [], 'swc_options_plugins': [], 'swc_plugin_deps_direct': [],
              'swc_plugin_pkgs_lock': [], 'workerThreads': [], 'next_jest': [], 'next_direct': [], 'next_lock': [],
              'swc_tooling': []},
       'proc': {'hits': [], 'pkgs_direct': [], 'pkgs_lock': []},
       'lockfiles': [], 'errors': []}
b6, pr = res['b6'], res['proc']

def add_hit(kind, rel, lines, i):
    pr['hits'].append({'kind': kind, 'file': rel, 'line': i + 1, 'area': area(rel), 'snippet': snip(lines[i]), 'context': ctx(lines, i)})

PAT = [
    ('pgrep', re.compile(r'(?<![\w-])pgrep(?![\w-])')),
    ('pidof', re.compile(r'(?<![\w-])pidof(?![\w-])')),
    ('killall', re.compile(r'(?<![\w-])killall(?![\w-])')),
    ('pkill', re.compile(r'(?<![\w-])pkill(?![\w-])')),
    ('ps -C', re.compile(r'(?<![\w-])ps\s+(?:-[\w]+\s+)*-[A-Za-z]*C\b')),
    ('process.title=', re.compile(r'process\.title\s*=(?!=)')),
]
PKG_IMPORT = re.compile(r'''(?:require\s*\(\s*|import\s*\(\s*|from\s+|import\s+)['"](ps-list|find-process|process-exists|fkill)(?:/[^'"]*)?['"]''')
PROC_RE = re.compile(r'/proc\b')
EXE_RE = re.compile(r'exe\b|readlink')

def scan_text(rel, text):
    lines = text.split('\n')
    if any(len(l) > MINIFIED_LINE for l in lines):
        res['skipped']['minified'].append(rel)
        # still search for packages and proc patterns would be noise in minified bundles; skip.
        return
    base = os.path.basename(rel)
    for i, l in enumerate(lines):
        for kind, rx in PAT:
            if rx.search(l):
                add_hit(kind, rel, lines, i)
        m = PKG_IMPORT.search(l)
        if m:
            add_hit('import:' + m.group(1), rel, lines, i)
        if PROC_RE.search(l):
            win = ' '.join(lines[max(0, i - 3): i + 4])
            if EXE_RE.search(l) or 'readlink' in win:
                add_hit('/proc+exe', rel, lines, i)
        if 'swcPlugins' in l:
            b6['swcPlugins'].append({'file': rel, 'line': i + 1, 'snippet': snip(l), 'context': ctx(lines, i, 6)})
        if 'workerThreads' in l:
            b6['workerThreads'].append({'file': rel, 'line': i + 1, 'snippet': snip(l), 'context': ctx(lines, i, 3),
                                        'file_has_next_jest': 'next/jest' in text})
        if 'next/jest' in l:
            b6['next_jest'].append({'file': rel, 'line': i + 1, 'snippet': snip(l)})
        if re.search(r'@swc/jest|swc-loader|unplugin-swc|@swc/core|@rollup/plugin-swc|rollup-plugin-swc|vite-plugin-swc|@vitejs/plugin-react-swc', l):
            b6['swc_tooling'].append({'file': rel, 'line': i + 1, 'snippet': snip(l)})
    # experimental.plugins in .swcrc and swc options inside configs
    if base == '.swcrc' or CONFIG_RE.search(rel) or base == 'package.json':
        for m in re.finditer(r'experimental["\']?\s*:\s*\{', text):
            seg = text[m.end(): m.end() + 1500]
            depth, end = 1, len(seg)
            for k, ch in enumerate(seg):
                if ch == '{': depth += 1
                elif ch == '}':
                    depth -= 1
                    if depth == 0: end = k; break
            body = seg[:end]
            pm = re.search(r'plugins["\']?\s*:', body)
            if pm:
                ln = text[:m.end() + pm.start()].count('\n')
                entry = {'file': rel, 'line': ln + 1, 'snippet': snip(lines[ln]), 'context': ctx(lines, ln, 6)}
                (b6['swcrc_plugins'] if base == '.swcrc' else b6['swc_options_plugins']).append(entry)
    if base == 'package.json':
        try:
            pj = json.loads(text)
        except Exception as e:
            res['errors'].append(f'{rel}: bad json: {e}'[:200]); return
        if not isinstance(pj, dict): return
        for sec in ('dependencies', 'devDependencies', 'peerDependencies', 'optionalDependencies'):
            deps = pj.get(sec)
            if not isinstance(deps, dict): continue
            for name, rng in deps.items():
                rng = str(rng)[:80]
                if name == 'next':
                    b6['next_direct'].append({'file': rel, 'section': sec, 'range': rng})
                if SWC_PKG_RE.match(name):
                    b6['swc_plugin_deps_direct'].append({'file': rel, 'section': sec, 'name': name, 'range': rng})
                if name in PROC_PKGS:
                    pr['pkgs_direct'].append({'file': rel, 'section': sec, 'name': name, 'range': rng})
        if 'jest' in pj and isinstance(pj['jest'], dict) and pj['jest'].get('workerThreads'):
            b6['workerThreads'].append({'file': rel, 'line': 0, 'snippet': 'package.json jest.workerThreads', 'context': [], 'file_has_next_jest': False})

LOCK_NAMES = ['next'] + PROC_PKGS
def scan_lock(rel, text):
    base = os.path.basename(rel)
    found = {}  # name -> set(versions)
    def add(n, v):
        found.setdefault(n, set()).add(v)
    if base in ('package-lock.json', 'npm-shrinkwrap.json'):
        try:
            lj = json.loads(text)
            for path, meta in (lj.get('packages') or {}).items():
                if not isinstance(meta, dict): continue
                n = meta.get('name') or path.rsplit('node_modules/', 1)[-1]
                if n in LOCK_NAMES or SWC_PKG_RE.match(n or ''):
                    add(n, str(meta.get('version')))
            def walk(deps):
                for n, meta in (deps or {}).items():
                    if not isinstance(meta, dict): continue
                    if n in LOCK_NAMES or SWC_PKG_RE.match(n):
                        add(n, str(meta.get('version')))
                    walk(meta.get('dependencies'))
            walk(lj.get('dependencies'))
        except Exception as e:
            res['errors'].append(f'{rel}: {e}'[:200])
    elif base == 'yarn.lock' and not text.lstrip().startswith('# This file is generated by running "yarn install"') and '__metadata:' not in text:
        # yarn v1: header line(s) then '  version "x"'
        cur = []
        for l in text.split('\n'):
            if l and not l.startswith(' ') and l.rstrip().endswith(':'):
                cur = []
                for spec in l.rstrip(':').split(','):
                    spec = spec.strip().strip('"')
                    n = spec.rsplit('@', 1)[0] if spec.count('@') > (1 if spec.startswith('@') else 0) else spec
                    if n in LOCK_NAMES or SWC_PKG_RE.match(n): cur.append(n)
            elif cur and l.strip().startswith('version '):
                for n in cur: add(n, l.split()[1].strip('"'))
                cur = []
    else:
        # pnpm / yarn berry / bun / deno / yarn v1 fallthrough: name@version tokens
        rx = re.compile(r'(?<![\w/@.-])(next|ps-list|find-process|process-exists|fkill|@swc/plugin-[\w.-]+|@swc-contrib/[\w.-]+)@(?:npm:)?(\d+\.\d+\.\d+[\w.+-]*)')
        for m in rx.finditer(text):
            add(m.group(1), m.group(2))
        # pnpm v5/6 style '/next/16.0.1:'
        for m in re.finditer(r'(?m)^\s+/(next|ps-list|find-process|process-exists|fkill|@swc/plugin-[\w.-]+|@swc-contrib/[\w.-]+)/(\d+\.\d+\.\d+[\w.+-]*)', text):
            add(m.group(1), m.group(2))
        if base == 'yarn.lock':
            cur = []
            for l in text.split('\n'):
                if l and not l.startswith(' ') and l.rstrip().endswith(':'):
                    cur = [n for n in LOCK_NAMES if re.search(r'(^|[\s",])' + re.escape(n) + r'@', l)]
                elif cur and re.match(r'\s+version:?\s', l):
                    for n in cur: add(n, l.split()[-1].strip('"'))
                    cur = []
    out = {n: sorted(v) for n, v in found.items()}
    res['lockfiles'].append({'file': rel, 'packages': out})
    for n, vs in out.items():
        e = {'file': rel, 'name': n, 'versions': vs}
        if n == 'next': b6['next_lock'].append(e)
        elif n in PROC_PKGS: pr['pkgs_lock'].append(e)
        else: b6['swc_plugin_pkgs_lock'].append(e)

for dp, dns, fns in os.walk(ROOT):
    dns[:] = [d for d in dns if d not in EXCL_DIRS and not os.path.islink(os.path.join(dp, d))]
    for fn in fns:
        full = os.path.join(dp, fn)
        rel = os.path.relpath(full, ROOT)
        if os.path.islink(full) or not os.path.isfile(full): continue
        ext = os.path.splitext(fn)[1].lower()
        if fn.endswith(('.min.js', '.min.mjs', '.min.cjs', '.min.css')) or ext in BIN_EXT:
            res['skipped']['binary'] += 1; continue
        try:
            size = os.path.getsize(full)
        except OSError:
            continue
        is_lock = fn in LOCKS
        if is_lock and fn == 'bun.lockb':
            continue
        if size > (60_000_000 if is_lock else MAX_SIZE):
            res['skipped']['large'].append(rel); continue
        try:
            with open(full, 'rb') as f:
                data = f.read()
        except OSError:
            continue
        if b'\0' in data[:8192]:
            res['skipped']['binary'] += 1; continue
        text = data.decode('utf-8', 'replace')
        res['files_scanned'] += 1
        if is_lock:
            scan_lock(rel, text)
        else:
            scan_text(rel, text)

json.dump(res, sys.stdout, indent=1)
