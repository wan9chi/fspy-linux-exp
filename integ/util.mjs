// Helpers for checks.sh. usage:
//   node util.mjs status REPO          -> one token per task from the last vp run summary
//   node util.mjs inputs LOG           -> inputs listed under "Unchanged:" in a `vp run -vv` cache-hit log
//   node util.mjs csv CSV ROOTHEX [all] -> normalized accesses from an fspy-cli CSV; paths under ROOT become
//                                         relative ("." for ROOT); without `all`, only paths under ROOT
import { readFileSync, readdirSync, existsSync } from 'node:fs';
import { join } from 'node:path';
const [cmd, a, b, c] = process.argv.slice(2);
const k = (v) => (v && typeof v === 'object' ? Object.keys(v)[0] : String(v));
if (cmd === 'status') {
  const base = join(a, 'node_modules/.vite/task-cache');
  const dirs = existsSync(base) ? readdirSync(base).filter((d) => existsSync(join(base, d, 'last-summary.json'))) : [];
  if (!dirs.length) { console.log('no-summary'); process.exit(0); }
  const s = JSON.parse(readFileSync(join(base, dirs[0], 'last-summary.json'), 'utf8'));
  const out = s.tasks.map((t) => {
    const r = t.result; const kind = k(r); let tok;
    if (kind === 'Spawned') {
      const cs = r.Spawned.cache_status; const o = r.Spawned.outcome;
      let cache = k(cs); if (cache === 'Miss') cache += '(' + k(cs.Miss) + ')';
      let oc = k(o);
      if (oc === 'Success') { const su = o.Success; oc = k(su); if (oc === 'NotUpdated') oc += '(' + k(su.NotUpdated) + ')'; }
      else if (oc === 'Failed') oc += '(' + JSON.stringify(o.Failed).replace(/\s/g, '') + ')';
      else oc += '(' + JSON.stringify(o[oc] ?? '').slice(0, 200).replace(/\s/g, '_') + ')';
      tok = `${cache}->${oc}`;
    } else tok = kind === 'CacheHit' ? 'hit' : kind;
    return `${t.task_name}:${tok}`;
  });
  console.log(out.join(' ') + ` exit=${s.exit_code}`);
} else if (cmd === 'inputs') {
  const lines = readFileSync(a, 'utf8').split('\n'); const set = new Set(); let on = false;
  for (const l of lines) {
    const m = l.match(/^\s+(Unchanged:|Outputs:|→|\[\d+\]|━)?\s*(.*)$/);
    if (/^\s+Unchanged:/.test(l)) on = true; else if (/^\s+(Outputs:|→|\[)/.test(l) || /━/.test(l)) on = false;
    if (on && m) { const v = m[2].trim(); if (v) set.add(v.startsWith('workspace root') ? '.' + v.slice(14) : v.replace(/^'(.*)'( \(\w+\))?$/, '$1$2')); }
  }
  console.log([...set].sort().join('\n'));
} else if (cmd === 'csv') {
  const root = Buffer.from(b || '', 'hex');
  const esc = (buf) => { // Rust's Debug escaping of an OsStr (utf8 chunks escaped, invalid bytes as \xNN)
    let s = ''; let i = 0; const td = new TextDecoder('utf-8', { fatal: true });
    while (i < buf.length) {
      let n = buf[i] < 0x80 ? 1 : buf[i] >= 0xf0 ? 4 : buf[i] >= 0xe0 ? 3 : buf[i] >= 0xc0 ? 2 : 0; let ch = null;
      if (n) { try { ch = td.decode(buf.subarray(i, i + n)); } catch { ch = null; } }
      if (ch === null || ch.length === 0) { s += '\\x' + buf[i].toString(16).padStart(2, '0'); i += 1; continue; }
      s += ch === '"' ? '\\"' : ch === '\\' ? '\\\\' : ch === '\n' ? '\\n' : ch === '\t' ? '\\t' : ch === '\r' ? '\\r' : ch; i += n;
    }
    return s;
  };
  const r = esc(root); const all = c === 'all'; const set = new Set();
  for (let l of readFileSync(a, 'utf8').split('\n')) {
    l = l.trim(); if (!l) continue;
    if (l.startsWith('"') && l.endsWith('"')) l = l.slice(1, -1).replace(/""/g, '"');
    const m = l.match(/^(\w+)\("(.*)"\)$/); if (!m) { set.add('?? ' + l); continue; }
    let [, mode, p] = m;
    if (r && (p === r || p.startsWith(r + '/'))) p = p === r ? '.' : p.slice(r.length + 1);
    else if (!all) continue;
    p = p.replace(/\/proc\/\d+\//, '/proc/PID/').replace(/vp_run-\d+\/[^/]*_[0-9a-f]{16,}[^/]*/, 'vp_run-UID/ARTIFACT');
    set.add(`${mode} ${p}`);
  }
  console.log([...set].sort().join('\n'));
} else { console.error('unknown command'); process.exit(2); }
