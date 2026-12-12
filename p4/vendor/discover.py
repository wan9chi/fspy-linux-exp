"""Repo inspection: Node version, package manager, and `vp run` cases.

usage: python3 -I discover.py REPO_DIR   -> prints JSON {node, pm, cases, notes}
All repo files are untrusted data: parsed, never executed here.
"""
import glob
import json
import os
import re
import shlex
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import nearest_node  # noqa: E402

try:
    import yaml  # type: ignore
except ImportError:  # pragma: no cover
    yaml = None

SKIP_WORDS = {"dev", "watch", "serve", "preview", "start", "deploy", "publish", "release",
              # need a database / network service, mutate the checkout, or are installs
              "db", "migrate", "migration", "migrations", "seed", "clean", "reset", "install", "uninstall",
              "upload", "sync", "push"}
SKIP_SCRIPTS = {"preinstall", "install", "postinstall", "prepare", "prepublish", "prepublishonly", "prepack", "postpack"}
BAD_RE = re.compile(
    r"docker|compose|postgres|mysql|redis|mongo|supabase|wrangler|secrets\.|\$\{\{|ssh |aws |gcloud|vercel|netlify|--watch",
    re.I,
)
INSTALL_RE = re.compile(
    r"^(pnpm|yarn|bun|npm|vp)\s+(i|install|ci|add)\b|^corepack\b|npm i -g|npm install -g|^vp env\b|^vp install\b"
)
PRE_RE = re.compile(r"\b(build|generate|codegen|gen|prepare|compile|bootstrap)\b|playwright install|prisma generate")
TOOL_RE = re.compile(r"^(vp|vpr|pnpm|npm|npx|pnpx|yarn|bun|bunx|node)\b")
VALUE_FLAGS = {"-F", "--filter", "--remote-cache", "--concurrency", "--concurrency-limit", "--log", "--cache-dir"}
PREFIX_OK = {"pnpm", "npx", "pnpx", "yarn", "bunx", "bun", "npm", "exec", "x", "--", "cross-env", "-y", "--yes", "time", "dlx"}
ENV_ASSIGN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
KINDS = [
    ("typecheck", re.compile(r"typecheck|type-check|check-types|types|tsc", re.I)),
    ("build", re.compile(r"build|compile|bundle|pack\b|dist", re.I)),
    ("test", re.compile(r"test|spec|vitest|coverage|e2e|jest", re.I)),
    ("lint", re.compile(r"lint|check|fmt|format|eslint|oxlint|prettier|biome|knip|publint|attw", re.I)),
    ("docs", re.compile(r"docs?\b|storybook|typedoc|api-extractor", re.I)),
]
KIND_ORDER = ["build", "test", "lint", "typecheck", "docs", "other"]


def read(path, limit=2_000_000):
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            return f.read(limit)
    except OSError:
        return None


def load_pkg(repo):
    t = read(os.path.join(repo, "package.json"))
    if not t:
        return {}
    try:
        d = json.loads(t)
        return d if isinstance(d, dict) else {}
    except json.JSONDecodeError:
        return {}


# ---------------------------------------------------------------- node version
NODE_ALIASES = {
    "lts/hydrogen": 18, "lts/iron": 20, "lts/jod": 22, "lts/krypton": 24,
    "node": 24, "latest": 24, "current": 24, "lts/*": 24, "lts": 24, "stable": 24,
}


def parse_node_spec(spec):
    if spec is None:
        return None
    s = str(spec).strip().lower().lstrip("v")
    if not s:
        return None
    if s in NODE_ALIASES:
        return NODE_ALIASES[s]
    if "||" in s:
        majors = [parse_node_spec(x) for x in s.split("||")]
        majors = [m for m in majors if m]
        return max(majors) if majors else None
    if s.startswith(">"):
        return 24
    m = re.search(r"(\d+)", s)
    return int(m.group(1)) if m else None


def ci_node_version(repo):
    for wf in sorted(glob.glob(os.path.join(repo, ".github/workflows/*.y*ml"))):
        t = read(wf) or ""
        m = re.search(r"node-version:\s*['\"]?([^'\"\s#]+)", t)
        if m and "${{" not in m.group(1) and "[" not in m.group(1):
            return m.group(1), os.path.basename(wf)
        m = re.search(r"node-version:\s*\[\s*['\"]?([0-9][^,'\"\]]*)", t)
        if m:
            return m.group(1), os.path.basename(wf)
        m = re.search(r"node-version-file:\s*['\"]?([^'\"\s#]+)", t)
        if m:
            f = read(os.path.join(repo, m.group(1)))
            if f is not None:
                if m.group(1).endswith("package.json"):
                    try:
                        d = json.loads(f)
                        v = (d.get("engines") or {}).get("node") or (d.get("volta") or {}).get("node")
                        if v:
                            return v, m.group(1)
                    except json.JSONDecodeError:
                        pass
                else:
                    return f.strip().splitlines()[0] if f.strip() else None, m.group(1)
    return None, None


def pick_node(repo, pkg):
    for name in (".node-version", ".nvmrc"):
        t = read(os.path.join(repo, name))
        if t and t.strip():
            line = t.strip().splitlines()[0].strip()
            maj = parse_node_spec(line)
            if maj:
                return nearest_node(maj), f"{name}={line}"
    eng = (pkg.get("engines") or {}).get("node") if isinstance(pkg.get("engines"), dict) else None
    if eng:
        maj = parse_node_spec(eng)
        if maj:
            return nearest_node(maj), f"engines.node={eng}"
    vol = (pkg.get("volta") or {}).get("node") if isinstance(pkg.get("volta"), dict) else None
    if vol:
        maj = parse_node_spec(vol)
        if maj:
            return nearest_node(maj), f"volta.node={vol}"
    v, src = ci_node_version(repo)
    if v:
        maj = parse_node_spec(v)
        if maj:
            return nearest_node(maj), f"ci:{src}={v}"
    return 24, "default"


# ------------------------------------------------------------- package manager
def pick_pm(repo, pkg):
    pmf = pkg.get("packageManager") if isinstance(pkg.get("packageManager"), str) else None
    locks = {
        "pnpm": os.path.exists(os.path.join(repo, "pnpm-lock.yaml")),
        "bun": os.path.exists(os.path.join(repo, "bun.lock")) or os.path.exists(os.path.join(repo, "bun.lockb")),
        "yarn": os.path.exists(os.path.join(repo, "yarn.lock")),
        "npm": os.path.exists(os.path.join(repo, "package-lock.json"))
        or os.path.exists(os.path.join(repo, "npm-shrinkwrap.json")),
    }
    name, ver = None, None
    if pmf:
        name, _, ver = pmf.partition("@")
        ver = ver.split("+")[0]
    if name not in ("pnpm", "yarn", "npm", "bun"):
        name = None
        for n in ("pnpm", "bun", "yarn", "npm"):
            if locks[n]:
                name = n
                break
        if name is None:
            name = "pnpm" if os.path.exists(os.path.join(repo, "pnpm-workspace.yaml")) else "npm"
    frozen = locks.get(name, False)
    if name == "pnpm":
        cmd = ["pnpm", "install", "--frozen-lockfile" if frozen else "--no-frozen-lockfile"]
    elif name == "npm":
        cmd = ["npm", "ci"] if frozen else ["npm", "install"]
    elif name == "bun":
        cmd = ["bun", "install"] + (["--frozen-lockfile"] if frozen else [])
    else:
        berry = (ver and not ver.startswith("1.")) or os.path.exists(os.path.join(repo, ".yarnrc.yml"))
        if berry:
            cmd = ["yarn", "install"] + (["--immutable"] if frozen else [])
            name = "yarn-berry"
        else:
            cmd = ["yarn", "install"] + (["--frozen-lockfile"] if frozen else [])
            name = "yarn1"
    return {"name": name, "field": pmf, "frozen": frozen, "install": cmd}


# -------------------------------------------------------------- command parse
def segments(line):
    line = re.sub(r"(^|\s)#.*$", "", line)
    try:
        lex = shlex.shlex(line, posix=True, punctuation_chars=";&|")
        lex.whitespace_split = True
        lex.commenters = ""
        toks = list(lex)
    except ValueError:
        return []
    segs, cur = [], []
    for t in toks:
        if t and set(t) <= set(";&|"):
            segs.append(cur)
            cur = []
        else:
            cur.append(t)
    segs.append(cur)
    return [s for s in segs if s]


def raw_has_shell_expansion(tokens):
    return any(("$" in t or "`" in t) for t in tokens)


def parse_vp(tokens):
    """Return dict(args, env, task) for a `vp run`/`vpr` segment, else None.

    Raises ValueError(reason) for vp run segments that must be skipped.
    """
    idx = None
    for i, t in enumerate(tokens):
        base = t.rsplit("/", 1)[-1]
        if base == "vpr" or (base == "vp" and i + 1 < len(tokens) and tokens[i + 1] == "run"):
            idx = i
            break
    if idx is None:
        return None
    env = {}
    prefix = tokens[:idx]
    in_cross_env = False
    for t in prefix:
        if ENV_ASSIGN.match(t):
            k, _, v = t.partition("=")
            env[k] = v
            continue
        if t == "cross-env":
            in_cross_env = True
        if t in PREFIX_OK:
            continue
        raise ValueError(f"prefix:{t}")
    base = tokens[idx].rsplit("/", 1)[-1]
    args = tokens[idx + 2:] if base == "vp" else tokens[idx + 1:]
    if raw_has_shell_expansion(args) or raw_has_shell_expansion(list(env.values())):
        raise ValueError("shell-expansion")
    if "--watch" in args or any(a.startswith("--watch=") for a in args):
        raise ValueError("watch")
    task = None
    task_i = None
    skip_next = False
    for i, a in enumerate(args):
        if skip_next:
            skip_next = False
            continue
        if a == "--":
            break
        if a.startswith("-"):
            if a in VALUE_FLAGS:
                skip_next = True
            continue
        task, task_i = a, i
        break
    if task is None:
        raise ValueError("no-task")
    parts = set(re.split(r"[:#\-_./]", task.lower()))
    if parts & SKIP_WORDS:
        raise ValueError(f"skip-task:{task}")
    flags = [a for a in args[:task_i] if a not in ("--cache", "--no-cache")]
    new_args = ["run", "--no-cache"] + flags + args[task_i:]
    return {"args": new_args, "env": env, "task": task}


def kind_of(task, args):
    s = task + " " + " ".join(args)
    for k, rx in KINDS:
        if rx.search(task):
            return k
    for k, rx in KINDS:
        if rx.search(s):
            return k
    return "other"


def pre_from_segment(tokens, cwd):
    s = " ".join(shlex.quote(t) for t in tokens)
    plain = " ".join(tokens)
    stripped = re.sub(r"^([A-Za-z_][A-Za-z0-9_]*=\S*\s+)+", "", plain)
    if not TOOL_RE.match(stripped):
        return None
    if INSTALL_RE.search(stripped) or BAD_RE.search(plain):
        return None
    if re.search(r"\b(dev|serve|preview|start|deploy|publish|release)\b", stripped):
        return None
    if not PRE_RE.search(stripped):
        return None
    if "playwright install" in stripped:
        s = s.replace(" --with-deps", "")
    try:
        c = parse_vp(tokens)
        if c:
            s = " ".join(shlex.quote(t) for t in (list(f"{k}={v}" for k, v in c["env"].items()) + ["vp"] + c["args"]))
    except ValueError:
        return None
    return {"cmd": s, "cwd": cwd}


def norm_cwd(cwd):
    if not cwd:
        return "."
    c = os.path.normpath(cwd.strip())
    if c.startswith("..") or os.path.isabs(c):
        raise ValueError("cwd-outside")
    return c


def literal_env(d):
    out = {}
    if isinstance(d, dict):
        for k, v in d.items():
            if isinstance(v, (str, int, float, bool)) and "${{" not in str(v) and "$" not in str(v):
                out[str(k)] = str(v).lower() if isinstance(v, bool) else str(v)
    return out


def logical_lines(run):
    out, cur = [], ""
    for line in str(run).splitlines():
        if line.rstrip().endswith("\\"):
            cur += line.rstrip()[:-1] + " "
            continue
        cur += line
        out.append(cur)
        cur = ""
    if cur:
        out.append(cur)
    return out


def ci_cases(repo, notes):
    cases = []
    if yaml is None:
        notes.append("no-yaml-module")
        return cases
    for wf in sorted(glob.glob(os.path.join(repo, ".github/workflows/*.y*ml"))):
        text = read(wf) or ""
        if "vp run" not in text and not re.search(r"\bvpr\b", text):
            continue
        try:
            y = yaml.safe_load(text)
        except Exception as e:  # noqa: BLE001
            notes.append(f"yaml-error:{os.path.basename(wf)}:{type(e).__name__}")
            continue
        if not isinstance(y, dict):
            continue
        wenv = literal_env(y.get("env"))
        wdef = ((y.get("defaults") or {}).get("run") or {}).get("working-directory") if isinstance(y.get("defaults"), dict) else None
        for jname, job in (y.get("jobs") or {}).items():
            if not isinstance(job, dict):
                continue
            runs_on = json.dumps(job.get("runs-on", ""))
            if re.search(r"windows|macos", runs_on, re.I) and not re.search(r"ubuntu|linux|\$\{\{", runs_on, re.I):
                continue
            has_services = bool(job.get("services")) or bool(job.get("container"))
            jenv = dict(wenv, **literal_env(job.get("env")))
            jdef = wdef
            if isinstance(job.get("defaults"), dict):
                jdef = ((job["defaults"].get("run") or {}).get("working-directory")) or jdef
            prior = []
            for st in job.get("steps") or []:
                if not isinstance(st, dict) or not st.get("run"):
                    continue
                run = str(st["run"])
                wd = st.get("working-directory") or jdef
                if wd and "${{" in str(wd):
                    continue
                senv = dict(jenv, **literal_env(st.get("env")))
                step_pre = []
                for line in logical_lines(run):
                    try:
                        cwd = norm_cwd(wd)
                    except ValueError:
                        break
                    line_pre = []
                    for seg in segments(line):
                        if seg[0] == "cd" and len(seg) == 2:
                            try:
                                cwd = norm_cwd(os.path.join(cwd, seg[1]))
                            except ValueError:
                                cwd = None
                                break
                            continue
                        try:
                            c = parse_vp(seg)
                        except ValueError as e:
                            notes.append(f"skip:{os.path.basename(wf)}:{jname}:{e}")
                            c = None
                            continue
                        if c:
                            if BAD_RE.search(line):
                                notes.append(f"skip:{os.path.basename(wf)}:{jname}:bad-line")
                                continue
                            if has_services:
                                notes.append(f"skip:{os.path.basename(wf)}:{jname}:services")
                                continue
                            env = dict(senv, **c["env"])
                            cases.append(
                                {
                                    "source": f"ci:{os.path.basename(wf)}:{jname}",
                                    "line": line.strip()[:300],
                                    "cwd": cwd,
                                    "args": c["args"],
                                    "env": env,
                                    "task": c["task"],
                                    "pre": [p for p in prior + step_pre + line_pre][-4:],
                                }
                            )
                            line_pre.append(pre_from_segment(seg, cwd) or None)
                            line_pre = [p for p in line_pre if p]
                        else:
                            p = pre_from_segment(seg, cwd)
                            if p:
                                line_pre.append(p)
                    if cwd is None:
                        continue
                    step_pre.extend(line_pre)
                prior.extend(step_pre)
    return cases


def pkg_cases(repo, pkg, notes, cwd=".", src="pkg"):
    cases = []
    scripts = pkg.get("scripts") if isinstance(pkg.get("scripts"), dict) else {}
    for name, val in scripts.items():
        if not isinstance(val, str) or name.lower() in SKIP_SCRIPTS:
            continue
        if "vp run" not in val and not re.search(r"\bvpr\b", val):
            continue
        if set(re.split(r"[:#\-_./]", name.lower())) & SKIP_WORDS:
            continue
        for seg in segments(val):
            try:
                c = parse_vp(seg)
            except ValueError as e:
                notes.append(f"skip:pkg:{name}:{e}")
                continue
            if c:
                if BAD_RE.search(val):
                    notes.append(f"skip:pkg:{name}:bad")
                    continue
                cases.append(
                    {"source": f"{src}:{name}", "line": val[:300], "cwd": cwd, "args": c["args"], "env": c["env"], "task": c["task"], "pre": []}
                )
    return cases


def subpkg_cases(repo, notes):
    """`vp run` scripts in package.json files below the root (depth <= 3)."""
    cases = []
    files = []
    for pat in ("*/package.json", "*/*/package.json", "*/*/*/package.json"):
        files += [f for f in glob.glob(os.path.join(repo, pat)) if "node_modules" not in f]
    for f in sorted(files)[:200]:
        t = read(f)
        if not t or ("vp run" not in t and not re.search(r"\bvpr\b", t)):
            continue
        try:
            pkg = json.loads(t)
        except json.JSONDecodeError:
            continue
        if isinstance(pkg, dict):
            rel = os.path.relpath(os.path.dirname(f), repo)
            cases += pkg_cases(repo, pkg, notes, cwd=rel, src=f"subpkg:{rel}")
    return cases


def script_cases(repo, pkg, notes):
    """Fallback: root package.json scripts of a checkable kind, run as `vp run <script>`."""
    cases = []
    scripts = pkg.get("scripts") if isinstance(pkg.get("scripts"), dict) else {}
    for name, val in scripts.items():
        if not isinstance(val, str) or name.lower() in SKIP_SCRIPTS:
            continue
        if set(re.split(r"[:#\-_./]", name.lower())) & SKIP_WORDS or BAD_RE.search(val):
            continue
        k = kind_of(name, [])
        if k == "other":
            continue
        cases.append({"source": f"script:{name}", "line": val[:300], "cwd": ".", "args": ["run", "--no-cache", name], "env": {}, "task": name, "pre": []})
    return cases


def _object_keys(text, start):
    """Top-level keys of the JS object literal whose '{' is at text[start]."""
    keys, depth, i, n = [], 0, start, len(text)
    expect_key = True
    while i < n:
        ch = text[i]
        if ch in "\"'`":
            q = ch
            j = i + 1
            while j < n and text[j] != q:
                j += 2 if text[j] == "\\" else 1
            lit = text[i + 1:j]
            i = j + 1
            if depth == 1 and expect_key:
                k = re.match(r"\s*:", text[i:])
                if k:
                    keys.append(lit)
                    expect_key = False
            continue
        if text.startswith("//", i):
            j = text.find("\n", i)
            i = n if j < 0 else j
            continue
        if text.startswith("/*", i):
            j = text.find("*/", i)
            i = n if j < 0 else j + 2
            continue
        if ch in "{[(":
            depth += 1
            i += 1
            if depth == 1:
                expect_key = True
            continue
        if ch in "}])":
            depth -= 1
            i += 1
            if depth == 0:
                return keys
            continue
        if depth == 1:
            if ch == ",":
                expect_key = True
                i += 1
                continue
            if expect_key:
                m = re.match(r"([A-Za-z_$][\w$:\-]*)\s*:", text[i:])
                if m and not text[i:].startswith("..."):
                    keys.append(m.group(1))
                    expect_key = False
                    i += m.end()
                    continue
        i += 1
    return keys


def config_cases(repo, notes):
    cases = []
    for name in ("vite.config.ts", "vite.config.mts", "vite.config.js", "vite.config.mjs", "vite.config.cts", "vite.config.cjs"):
        t = read(os.path.join(repo, name))
        if not t:
            continue
        m = re.search(r"\brun\s*:\s*\{", t)
        if not m:
            continue
        sub = t[m.end() - 1:]
        mt = re.search(r"\btasks\s*:\s*\{", sub)
        if not mt:
            continue
        keys = _object_keys(sub, mt.end() - 1)
        for k in keys:
            if set(re.split(r"[:#\-_./]", k.lower())) & SKIP_WORDS:
                continue
            cases.append({"source": f"config:{name}", "line": k, "cwd": ".", "args": ["run", "--no-cache", k], "env": {}, "task": k, "pre": []})
        break
    return cases


def select(cases, limit=6):
    seen, uniq = set(), []
    for c in cases:
        key = (c["cwd"], tuple(c["args"]))
        if key in seen:
            continue
        seen.add(key)
        c["kind"] = kind_of(c["task"], c["args"])
        uniq.append(c)
    chosen = []
    for k in KIND_ORDER:
        for c in uniq:
            if c["kind"] == k and c not in chosen:
                chosen.append(c)
                break
    for c in uniq:
        if len(chosen) >= limit:
            break
        if c not in chosen:
            chosen.append(c)
    chosen = chosen[:limit]
    chosen.sort(key=lambda c: uniq.index(c))
    for i, c in enumerate(chosen):
        tag = re.sub(r"[^A-Za-z0-9]+", "-", c["task"])[:30].strip("-") or "task"
        c["id"] = f"c{i + 1}-{tag}"
    return chosen, len(uniq)


def nearest_pkg_dir(repo, rel):
    d = os.path.normpath(rel)
    while True:
        if os.path.exists(os.path.join(repo, d, "package.json")):
            return d
        if d in (".", ""):
            return None
        d = os.path.dirname(d) or "."


def find_js_root(repo, ci):
    if os.path.exists(os.path.join(repo, "package.json")):
        return "."
    roots = {}
    for c in ci:
        r = nearest_pkg_dir(repo, c["cwd"])
        if r:
            roots[r] = roots.get(r, 0) + 1
    if roots:
        return sorted(roots.items(), key=lambda kv: (-kv[1], len(kv[0])))[0][0]
    for pat in ("*/package.json", "*/*/package.json"):
        for f in sorted(glob.glob(os.path.join(repo, pat))):
            if "node_modules" in f:
                continue
            t = read(f) or ""
            if "vite-plus" in t:
                return os.path.relpath(os.path.dirname(f), repo)
    return "."


def _rebase(cases, js_root):
    if js_root == ".":
        return cases
    for c in cases:
        c["cwd"] = os.path.normpath(os.path.join(js_root, c["cwd"]))
    return cases


def discover(repo):
    notes = []
    ci = ci_cases(repo, notes)
    js_root = find_js_root(repo, ci)
    jr = os.path.join(repo, js_root)
    pkg = load_pkg(jr)
    node, node_src = pick_node(jr, pkg)
    if node_src == "default" and js_root != ".":
        node, node_src = pick_node(repo, {})
    pm = pick_pm(jr, pkg)
    cands = ci + _rebase(pkg_cases(jr, pkg, notes), js_root)
    src = "ci+pkg"
    if not cands:
        cands, src = _rebase(config_cases(jr, notes), js_root), "config"
    if not cands:
        cands, src = _rebase(subpkg_cases(jr, notes), js_root), "subpkg"
    if not cands:
        cands, src = _rebase(script_cases(jr, pkg, notes), js_root), "scripts"
    cases, n_uniq = select(cands)
    return {
        "node": node,
        "node_src": node_src,
        "js_root": js_root,
        "pm": pm,
        "cases": cases,
        "n_candidates": n_uniq,
        "case_source": src,
        "notes": notes[:50],
    }


if __name__ == "__main__":
    print(json.dumps(discover(sys.argv[1]), indent=1))
