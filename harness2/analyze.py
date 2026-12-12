"""Access-set analysis.

Library: normalize(), load_raw(), classify_case() used by lane.py.
CLI:     python3 -I analyze.py aggregate OUT_DIR RESULTS_DIR...  -> cases.csv, groups.json
         python3 -I analyze.py case CASE_DIR                     -> re-run classification
"""
import collections
import csv
import gzip
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import read_json, write_json  # noqa: E402

ROW_RE = re.compile(r'^(\w+)\("(.*)"\)$', re.S)
CRASH_RE = re.compile(
    r"Bad system call|SIGSYS|Segmentation fault|SIGSEGV|core dumped|Illegal instruction|Aborted|panicked at|stack smashing|double free|malloc\(\)|corrupted|fspy"
)
SUMMARY_LINE_RE = re.compile(r"^\s*fspy: \d+ accesses\. status: .*$", re.M)
RAND_SEG = re.compile(r"(?<=[-._])(?=[0-9a-zA-Z]*[0-9])[0-9a-zA-Z]{8,}")
WHOLE_RAND = re.compile(r"^(?=[0-9a-zA-Z]*[0-9])(?=[0-9a-zA-Z]*[a-zA-Z])[0-9a-zA-Z]{8,}$|^[0-9a-f]{8,}$")
NANOID = re.compile(r"^(?=[A-Za-z0-9_-]*(?:[0-9]|[A-Z][a-z]|[a-z][A-Z]))[A-Za-z0-9_-]{16,}$")
GENERIC_SEG = re.compile(r"(?<=[-._])(?=[0-9a-zA-Z]*(?:[0-9]|[A-Z][a-z]|[a-z][A-Z]))[0-9a-zA-Z]{6,}")
PSEUDO = ("/dev/", "/proc/", "/sys/")
PROC_RE = [
    (re.compile(r"^/proc/self/task/\d+(?=/|$)"), "/proc/N"),
    (re.compile(r"^/proc/self(?=/|$)"), "/proc/N"),
    (re.compile(r"^/proc/thread-self(?=/|$)"), "/proc/N"),
    (re.compile(r"^/proc/\d+/task/\d+(?=/|$)"), "/proc/N"),
    (re.compile(r"^/proc/\d+(?=/|$)"), "/proc/N"),
]


def unescape(s):
    if "\\" not in s:
        return s
    out, i, n = [], 0, len(s)
    while i < n:
        c = s[i]
        if c == "\\" and i + 1 < n:
            d = s[i + 1]
            if d == "u" and s[i + 2:i + 3] == "{":
                j = s.find("}", i)
                try:
                    out.append(chr(int(s[i + 3:j], 16)))
                except ValueError:
                    out.append(s[i:j + 1])
                i = j + 1
                continue
            if d == "x":
                try:
                    out.append(chr(int(s[i + 2:i + 4], 16)))
                except ValueError:
                    out.append(s[i:i + 4])
                i += 4
                continue
            out.append({"n": "\n", "t": "\t", "r": "\r", "0": "\0", "\\": "\\", '"': '"', "'": "'"}.get(d, d))
            i += 2
            continue
        out.append(c)
        i += 1
    return "".join(out)


def parse_row(row):
    m = ROW_RE.match(row)
    if not m:
        return None
    return m.group(1), unescape(m.group(2))


def dedupe_csv(csv_path, out_gz):
    """Reduce a raw fspy-cli CSV to its unique rows (gzipped). Returns (rows, unique)."""
    seen = set()
    rows = 0
    with open(csv_path, newline="", encoding="utf-8", errors="replace") as f:
        for rec in csv.reader(f):
            if not rec:
                continue
            rows += 1
            seen.add(rec[0])
    with gzip.open(out_gz, "wt", encoding="utf-8") as g:
        w = csv.writer(g)
        for r in sorted(seen):
            w.writerow([r])
    return rows, len(seen)


def load_raw(gz):
    out = []
    try:
        with gzip.open(gz, "rt", encoding="utf-8", errors="replace") as g:
            for rec in csv.reader(g):
                if rec:
                    p = parse_row(rec[0])
                    if p:
                        out.append(p)
    except FileNotFoundError:
        return None
    return out


class Normalizer:
    def __init__(self, tmp, repo, tools, home, real=None):
        subs = []
        for x, name in ((tmp, "$TMP"), (repo, "$REPO"), (tools, "$TOOLS"), (home, "$HOME")):
            if not x:
                continue
            x = x.rstrip("/")
            subs.append((x, name))
            # the codespace keeps lanes, TMPDIR and the pnpm store on /tmp behind symlinks; programs report either spelling
            r = (real or {}).get(name) or os.path.realpath(x)
            if r and r != x:
                subs.append((r, name))
            if name == "$TOOLS" and os.path.isdir(x):
                for c in os.listdir(x):
                    cp = os.path.join(x, c)
                    if os.path.islink(cp):
                        subs.append((os.path.realpath(cp), f"{name}/{c}"))
            for k, v in (real or {}).items():
                if k.startswith(name + "/"):
                    subs.append((v, k))
        self.subs = sorted(set(subs), key=lambda t: -len(t[0]))

    def __call__(self, path):
        if "//" in path:
            path = re.sub(r"/{2,}", "/", path)
        if len(path) > 1 and path.endswith("/"):
            path = path.rstrip("/") or "/"
        for rx, rep in PROC_RE:
            if rx.match(path):
                path = rx.sub(rep, path, count=1)
                break
        for prefix, name in self.subs:
            if path == prefix or path.startswith(prefix + "/"):
                path = name + path[len(prefix):]
                break
        if path.startswith("$TMP/") or "/node_modules/.vite/" in path or "/node_modules/.cache/" in path:
            head, sep, rest = path.partition("$TMP/") if path.startswith("$TMP/") else ("", "", path)
            if not sep:
                k = path.find("/node_modules/.vite/")
                if k < 0:
                    k = path.find("/node_modules/.cache/")
                head, rest = path[:k], path[k:]
            # nanoid-style names (21 chars of [A-Za-z0-9_-]) first, before RAND_SEG cuts them at '-' or '_'
            rest = "/".join("*" if NANOID.match(seg) else seg for seg in rest.split("/"))
            # Rust tempfile names (.tmpXXXXXX) before RAND_SEG, which would turn only the digit-containing ones into ".*"
            rest = RUST_TEMPFILE.sub(".tmp*", rest)
            rest = RAND_SEG.sub("*", rest)
            rest = "/".join("*" if WHOLE_RAND.match(seg) else seg for seg in rest.split("/"))
            path = head + sep + rest
        return path


TMP_MKTEMP = re.compile(r"(?<=[-._])[A-Za-z0-9]{6}(?=/|$)")


DIGITS = re.compile(r"\d{5,}")


LONG_ID = re.compile(r"(?<=/)(?=[A-Za-z0-9_-]*(?:[0-9]|[A-Z][a-z]|[a-z][A-Z]))[A-Za-z0-9_-]{16,}(?=(?:\.[A-Za-z0-9*-]+)*(?:/|$))")


# bundler content hashes: the 8 chars before the extension (`Header_VMHx-syv.mjs`, `page--zX3vNaU.js`)
BUNDLE_HASH = re.compile(r"(?<=[-_.])(?=[A-Za-z0-9_-]{0,7}[0-9A-Z])[A-Za-z0-9_-]{8}(?=\.(?:m?js|cjs|css|map|wasm|svg|png|jpe?g|woff2?|json|html)(?:\.map)?$)")


# inside bundler chunk/asset dirs a hash may be all lowercase (`chunks/dialog-…_txctkpcd.mjs`)
BUNDLE_HASH_LC = re.compile(r"(?<=/(?:chunks|assets|_astro)/)([^/]*[-_])[a-z_-]{8}(?=\.(?:m?js|cjs|css)(?:\.map)?$)")


# timestamps in file names (npm debug logs `2026-12-11T19_01_16_804Z-debug-0.log`)
TIMESTAMP = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}[-_:]\d{2}[-_:]\d{2}(?:[-_.]\d{1,6})?Z?")


# turbopack chunk names end in a 13-char content hash: `[root-of-the-server]__00peoe_39m9u_._.js`
TURBOPACK_CHUNK = re.compile(r"[0-9a-z_-]{13}(?=\._\.(?:js|css)(?:\.map)?$)")


ATOMIC_TMP = re.compile(r"\.(tmp|temp)[-._](?:\*|[A-Za-z0-9*_-]{3,})$|\.[A-Za-z0-9]{6,}\.(tmp|temp)$")
# random file names before an extension (`conflicts/LpfrnUgNBX.json`), only under the per-run temp dirs: in source dirs
# the same shape matches real camelCase names
TMP_RAND_BASENAME = re.compile(r"(?<=/)(?=[0-9a-zA-Z]*(?:[0-9]|[a-z][A-Z]))[0-9a-zA-Z]{8,15}(?=\.[A-Za-z])")


# git object fan-out dirs, loose-object temp files and git's mkstemp names (`objects/5e`, `tmp_obj_flEbLA`, `.git/t4Xb3W0`):
# content hashes of commits that carry timestamps, so they differ on every run
GIT_OBJ_DIR = re.compile(r"(?<=/objects/)(?:\*/)?[0-9a-f]{2}(?=/|$)")
GIT_TMP = re.compile(r"(?<=/)tmp_obj_[A-Za-z0-9]{6}$|(?<=\.git/)t[A-Za-z0-9]{6}$")
# rustc's per-invocation temp dirs inside the output dir (`out/rustciIbBbW`, `out/rmetadgKnk8`)
RUSTC_TMP = re.compile(r"(?<=/)(rustc|rmeta)[A-Za-z0-9]{6}(?=/|$)")
# bundle-require's temp config (`tsup.config.bundled_iroolwvemhd.mjs`), Rust tempfile's default `.tmpXXXXXX`
BUNDLE_REQUIRE = re.compile(r"(?<=\.bundled_)[A-Za-z0-9]+(?=\.(?:m?js|cjs)$)")
RUST_TEMPFILE = re.compile(r"(?<=/)\.tmp[A-Za-z0-9]{6}(?=/|$)")
# content-addressed names of objects created at test time (`<sha1>:data.bin`) and ULIDs (`…%3A01M9KGB1S74B5XE37Q25K74CJG%3A…`)
SHA_PREFIX = re.compile(r"(?<=/)[0-9a-f]{40}(?=:)")
ULID = re.compile(r"0[0-7][0-9A-HJKMNP-TV-Z]{24}(?![0-9A-Za-z])")
# jiti cache names flatten the source path with `-`, so a mkdtemp dir shows up as `-XXXXXX-`
JITI_MKTEMP = re.compile(r"(?<=/jiti/)([^/]*?-)[A-Za-z0-9]{6}(?=-)")
# mkdtemp-style hidden dirs anywhere (`.registry-757zcs`) and hex temp files (`f0299cdc3344.tmp`)
HIDDEN_MKTEMP = re.compile(r"(?<=/\.)([A-Za-z0-9_]+-)[A-Za-z0-9]{6}(?=/|$)")
HEX_TMP = re.compile(r"(?<=/)[0-9a-f]{8,}(?=\.tmp$)")
# pacquet's staging files: `<file>_pacquet-stage_<pid>_<nanos>_<counter>`
# twoslash virtual project dirs are numbered in code-block processing order (concurrent): .twoslash/<n>/
TWOSLASH_DIR = re.compile(r"(?<=/\.twoslash/)\d+(?=/|$)")
# Playwright screencast frames: page@<32-hex page guid>-<frame>.jpeg, a new guid per run
PW_SCREENCAST = re.compile(r"(?<=/page@)[0-9a-f]{32}(?=-)")
# git revision arguments that git first checks as paths (cwd-relative): <sha>^, <sha>~n, <sha>..HEAD
GIT_REV_ARG = re.compile(r"(?<=/)[0-9a-f]{40}(?=\^|~|\.\.)")
PACQUET_STAGE = re.compile(r"_pacquet-stage_[0-9*]+_[0-9*]+_[0-9*]+$")
# a file name that encodes a path under the per-lane TMPDIR (`--home-…-exp-tmp-l2-zeno-run-B0hFpx-project--`)
ENCODED_TMP = re.compile(r"(?<=/)[^/]*-exp-tmp-[a-z0-9]+-[^/]*")


UUID = re.compile(r"(?:[0-9a-f]{8}|\*)-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-(?:[0-9a-f]{12}|\*)", re.I)


def generic(path):
    path = ENCODED_TMP.sub("*", path)
    path = GIT_OBJ_DIR.sub("*", path)
    path = GIT_TMP.sub("*", path)
    path = RUSTC_TMP.sub(r"\1*", path)
    path = RUST_TEMPFILE.sub(".tmp*", path)
    path = BUNDLE_REQUIRE.sub("*", path)
    path = SHA_PREFIX.sub("*", path)
    path = ULID.sub("*", path)
    path = JITI_MKTEMP.sub(lambda m: m.group(1) + "*", path)
    path = HIDDEN_MKTEMP.sub(lambda m: m.group(1) + "*", path)
    path = HEX_TMP.sub("*", path)
    path = TWOSLASH_DIR.sub("*", path)
    path = GIT_REV_ARG.sub("*", path)
    path = PW_SCREENCAST.sub("*", path)
    path = PACQUET_STAGE.sub("_pacquet-stage_*", path)
    path = UUID.sub("*", path)
    path = ATOMIC_TMP.sub(".tmp*", path)
    path = TURBOPACK_CHUNK.sub("*", path)
    path = TIMESTAMP.sub("*", path)
    path = BUNDLE_HASH.sub("*", path)
    path = BUNDLE_HASH_LC.sub(lambda m: m.group(1) + "*", path)
    path = LONG_ID.sub("*", path)
    path = GENERIC_SEG.sub("*", path)
    path = DIGITS.sub("*", path)
    if path.startswith("/tmp/"):
        # programs that hardcode /tmp instead of honouring TMPDIR
        path = TMP_MKTEMP.sub("*", path)
        path = TMP_RAND_BASENAME.sub("*", path)
    if path.startswith("$TMP/"):
        path = TMP_MKTEMP.sub("*", path)
        path = TMP_RAND_BASENAME.sub("*", path)
        # every top-level entry of the per-lane TMPDIR is created by the run itself
        path = re.sub(r"^\$TMP/[^/]+", "$TMP/*", path)
    if "/TMP/" in path:
        # case-folding tests stat an upper-cased copy of their temp dir path
        path = TMP_MKTEMP.sub("*", path)
    return path


def generic_tmp_first(path):
    """generic() with mkdtemp suffixes cut first: LONG_ID swallows `name-OsKoQK` whole but not `name-ETYLAQ`."""
    if path.startswith(("/tmp/", "$TMP/")):
        path = TMP_MKTEMP.sub("*", path)
    return generic(path)


def group_key(path):
    m = re.search(r"node_modules/(?:\.pnpm/[^/]+/node_modules/)?(@[^/]+/[^/]+|[^/]+)", path)
    root = path.split("/", 1)[0] if path.startswith("$") else ""
    if m:
        return f"{root or '/'}…/node_modules/{m.group(1)}"
    parts = path.split("/")
    if path.startswith("$"):
        base = "/".join(parts[:3])
    elif path.startswith("/proc/"):
        base = "/".join(parts[:4])
    else:
        base = "/".join(parts[:4])
    ext = os.path.splitext(parts[-1])[1]
    return base + (f" (*{ext})" if ext and len(parts) > 3 else "")


def crash_hits(text):
    text = SUMMARY_LINE_RE.sub("", text)
    return sorted(set(m.group(0) for m in CRASH_RE.finditer(text)))


def read_text(path, limit=4_000_000):
    try:
        with open(path, "rb") as f:
            f.seek(0, 2)
            size = f.tell()
            f.seek(max(0, size - limit))
            return f.read().decode("utf-8", "replace")
    except FileNotFoundError:
        return ""


def access_sets(case_dir, norm):
    sets = {}
    links = set()
    for mode in ("new1", "new2", "main"):
        raw = load_raw(os.path.join(case_dir, f"{mode}.raw.gz"))
        if raw is None:
            return None
        sets[mode] = {(norm(p), k) for k, p in raw}
        if mode != "main":
            # targets of symlinks that new recorded (computed while the checkout still exists)
            for k, p in raw:
                try:
                    hops = 0
                    while hops < 8 and os.path.islink(p):
                        p = os.path.normpath(os.path.join(os.path.dirname(p), os.readlink(p)))
                        links.add(norm(p))
                        hops += 1
                    if hops:
                        links.add(norm(os.path.realpath(p)))
                    else:
                        # a path under a symlinked directory (/bin/bash → /usr/bin/bash): its resolved spelling
                        r = os.path.realpath(p)
                        if r != p:
                            links.add(norm(r))
                except (OSError, ValueError):
                    pass
    # main paths new didn't record: their resolved path, for files main reached through a symlinked directory
    aliases = {}
    new_paths = {p for p, _ in sets["new1"] | sets["new2"]}
    for k, p in load_raw(os.path.join(case_dir, "main.raw.gz")) or []:
        n = norm(p)
        if n in new_paths or n in aliases:
            continue
        try:
            r = os.path.realpath(p)
        except (OSError, ValueError):
            continue
        if r != p and os.path.exists(r):
            aliases[n] = norm(r)
    # stored sets were computed while the checkout existed: an offline re-analysis only adds to them
    ap = os.path.join(case_dir, "aliases.txt.gz")
    if os.path.exists(ap):
        with gzip.open(ap, "rt", encoding="utf-8") as g:
            stored = dict(l.split("\t", 1) for l in g.read().splitlines() if "\t" in l)
        aliases = dict(stored, **aliases)
    if aliases:
        with gzip.open(ap, "wt", encoding="utf-8") as g:
            g.write("\n".join(f"{a}\t{b}" for a, b in sorted(aliases.items())))
    sets["aliases"] = aliases
    lp = os.path.join(case_dir, "links.txt.gz")
    if os.path.exists(lp):
        with gzip.open(lp, "rt", encoding="utf-8") as g:
            links |= set(g.read().splitlines())
    if links:
        with gzip.open(lp, "wt", encoding="utf-8") as g:
            g.write("\n".join(sorted(links)))
    sets["link_targets"] = links
    return sets


CACHE_DIR_RE = re.compile(
    r"/(\.next/cache|node_modules/\.cache|node_modules/\.vite|node_modules/\.vite-temp|\.turbo|\.nx|\.cache|"
    r"_cacache|node-compile-cache|mesa_shader_cache|\.parcel-cache|\.svelte-kit|\.nuxt|\.astro|\.angular/cache|\.wrangler|\.eslintcache|\.tsbuildinfo)(/|$)"
)


def cache_root(path):
    m = CACHE_DIR_RE.search(path)
    return generic(path[: m.end(1) + 1]) if m else None


def coarse_root(path):
    if path.startswith("$REPO"):
        return "$REPO node_modules" if "/node_modules/" in path else "$REPO (outside node_modules)"
    for r in ("$TOOLS", "$HOME", "$TMP"):
        if path.startswith(r):
            return r
    return "/" + path.split("/")[1] if path.startswith("/") else path.split("/")[0]


def compare(sets):
    n1, n2, m = sets["new1"], sets["new2"], sets["main"]
    link_targets = sets.get("link_targets", set())
    # new drops /dev, /proc and /sys paths by design (fspy_preload_linux report.rs `send`)
    pseudo = {x for x in m if x[0].startswith(PSEUDO)}
    m = m - pseudo
    n1 = {x for x in n1 if not x[0].startswith(PSEUDO)}
    n2 = {x for x in n2 if not x[0].startswith(PSEUDO)}
    noise = n1 ^ n2
    noise_paths = {p for p, _ in noise}
    union = n1 | n2
    union_paths = {p for p, _ in union}
    union_generic = {generic(p) for p in union_paths}
    union_generic_tf = {generic_tmp_first(p) for p in union_paths if p.startswith(("/tmp/", "$TMP/"))}
    miss_strict = {x for x in m - union if x[0] not in noise_paths}
    miss_kind_only = {x for x in miss_strict if x[0] in union_paths}
    # the same file reached through `.` or `..` components: new reports the path as the program spelled it
    union_lexical = {os.path.normpath(p) for p in union_paths if "/.." in p or "/./" in p}
    miss_spelling = {x for x in miss_strict - miss_kind_only if x[0] in union_lexical}
    miss_pattern = {x for x in miss_strict - miss_kind_only - miss_spelling
                    if generic(x[0]) in union_generic or generic_tmp_first(x[0]) in union_generic_tf}
    miss_link = {x for x in miss_strict - miss_kind_only - miss_spelling - miss_pattern if x[0] in link_targets}
    union_cache_roots = {r for r in (cache_root(p) for p in union_paths) if r}
    miss_cache = {x for x in miss_strict - miss_kind_only - miss_spelling - miss_pattern - miss_link if cache_root(x[0]) in union_cache_roots}
    aliases = sets.get("aliases", {})
    miss_alias = {x for x in miss_strict - miss_kind_only - miss_spelling - miss_pattern - miss_link - miss_cache
                  if aliases.get(x[0]) in union_paths}
    miss = miss_strict - miss_kind_only - miss_spelling - miss_pattern - miss_link - miss_cache - miss_alias
    kinds_by_path = {}
    for p, k in union:
        kinds_by_path.setdefault(p, set()).add(k)
    kind_groups = {}
    for p, k in miss_kind_only:
        g = f"{k}>{'+'.join(sorted(kinds_by_path.get(p, ())))}"
        kind_groups[g] = kind_groups.get(g, 0) + 1
    extra = (n1 & n2) - m
    main_paths = {p for p, _ in m}
    extra_kind_only = {x for x in extra if x[0] in main_paths}
    extra_paths = extra - extra_kind_only
    groups_miss, groups_extra = {}, {}
    for p, k in miss:
        g = group_key(p)
        groups_miss[g] = groups_miss.get(g, 0) + 1
    for p, k in extra_paths:
        g = group_key(p)
        groups_extra[g] = groups_extra.get(g, 0) + 1
    return {
        "n_new1": len(n1),
        "n_new2": len(n2),
        "n_main": len(m),
        "noise": len(noise),
        "miss_strict": len(miss_strict),
        "miss_kind_only": len(miss_kind_only),
        "miss_pattern_noise": len(miss_pattern),
        "miss_spelling": len(miss_spelling),
        "miss_symlink_alias": len(miss_alias),
        "miss_alias_sample": sorted(f"{k} {p}" for p, k in miss_alias)[:10],
        "miss_spelling_sample": sorted(f"{k} {p}" for p, k in miss_spelling)[:10],
        "miss_pseudo_fs": len(pseudo - n1 - n2),
        "miss_symlink_target": len(miss_link),
        "miss_cache_state": len(miss_cache),
        "miss_cache_sample": sorted(f"{k} {p}" for p, k in miss_cache)[:20],
        "miss_kind_groups": kind_groups,
        "miss_link_sample": sorted(f"{k} {p}" for p, k in miss_link)[:30],
        "miss": len(miss),
        "extra": len(extra),
        "extra_kind_only": len(extra_kind_only),
        "extra_by_kind": dict(collections.Counter(k for _, k in extra_paths)),
        "extra_by_root": dict(collections.Counter(coarse_root(p) for p, _ in extra_paths)),
        "miss_groups": groups_miss,
        "extra_groups": groups_extra,
        "miss_sample": sorted(f"{k} {p}" for p, k in miss)[:200],
        "miss_kind_sample": sorted(f"{k} {p}" for p, k in miss_kind_only)[:50],
        "extra_sample": sorted(f"{k} {p}" for p, k in extra_paths)[:100],
    }


def classify(case_dir, ctx):
    """ctx: dict(tmp, repo, tools, home). Reads runs.json, writes result.json.

    Round 2 mode mapping: round 1's rules judged "new" (both new runs were the same build). Here new2 is the build
    under test (NEW2) and new1 is NEW1, so BREAK/FLAKY, CRASH_SIG, MAPS and SLOW are judged on new2 alone, and the
    classes new1 alone would get go to result["new1"]["classes"] for attribution. MISS (main rows in neither new run),
    EXTRA (in both, not main) and NOISE (new1 xor new2) keep round 1's definitions.
    """
    runs = read_json(os.path.join(case_dir, "runs.json"), {})
    res = {"classes": [], "case_dir": case_dir}
    u = runs.get("untracked")
    if not u:
        res["classes"] = ["NO_RUN"]
        write_json(os.path.join(case_dir, "result.json"), res)
        return res
    if u["rc"] != 0:
        res["classes"] = ["ENV_FAIL"]
        res["env_fail"] = "timeout" if u.get("timed_out") else f"rc={u['rc']}"
        write_json(os.path.join(case_dir, "result.json"), res)
        return res
    cls = []
    n1_cls = []
    n1, n2, mn = runs.get("new1"), runs.get("new2"), runs.get("main")
    if runs.get("break_verdict"):
        cls.append(runs["break_verdict"])  # NEW2: BREAK or FLAKY
    if runs.get("new1_verdict"):
        n1_cls.append(runs["new1_verdict"])
    utext = read_text(os.path.join(case_dir, "untracked.out")) + read_text(os.path.join(case_dir, "untracked.err"))
    u_hits = set(crash_hits(utext))
    crash = {}
    for mode in ("new1", "new2"):
        r = runs.get(mode)
        if not r:
            continue
        t = read_text(os.path.join(case_dir, f"{mode}.out")) + read_text(os.path.join(case_dir, f"{mode}.err"))
        hits = [h for h in crash_hits(t) if h not in u_hits]
        if hits:
            crash[mode] = hits
    if crash.get("new2"):
        cls.append("CRASH_SIG")
    if crash.get("new1"):
        n1_cls.append("CRASH_SIG")
    if crash:
        res["crash"] = crash
    if mn and mn["rc"] != u["rc"]:
        cls.append("MAIN_FAIL")
    ok = all(r and r["rc"] == u["rc"] and not r.get("timed_out") for r in (n1, n2, mn))
    if ok:
        norm = Normalizer(ctx.get("tmp"), ctx.get("repo"), ctx.get("tools"), ctx.get("home"), ctx.get("real"))
        sets = access_sets(case_dir, norm)
        if sets is not None:
            cmp = compare(sets)
            res["cmp"] = cmp
            if cmp["miss"]:
                cls.append("MISS")
            if cmp["miss_kind_only"]:
                cls.append("MISS_KIND")
            if cmp["extra"]:
                cls.append("EXTRA")
    else:
        res["sets_skipped"] = True
    u_maps = u.get("peak_maps", 0)
    for r, out in ((n2, cls), (n1, n1_cls)):
        if r and r.get("peak_maps", 0) > u_maps * 1.5 + 200:
            out.append("MAPS")
        if r and mn:
            nw, uw = r["wall"], u["wall"]
            if nw > max(uw * 1.5, uw + 10) and nw > mn["wall"] * 1.25:
                out.append("SLOW")
    for out in (cls, n1_cls):
        if not any(c in ("BREAK", "FLAKY", "CRASH_SIG") for c in out):
            out.insert(0, "PASS")  # compatible: same exit code, no crash signature
    res["classes"] = cls
    if n1:
        res["new1"] = {"classes": n1_cls}
    write_json(os.path.join(case_dir, "result.json"), res)
    return res


# ------------------------------------------------------------------ aggregate
FIELDS = [
    "env", "lane", "repo", "commit", "tier", "category", "stars", "case", "kind", "source", "pm", "node", "vp_version",
    "classes", "env_fail",
    "u_rc", "n1_rc", "n2_rc", "m_rc",
    "u_wall", "n1_wall", "n2_wall", "m_wall",
    "u_rss", "n1_rss", "n2_rss", "m_rss",
    "u_tree_rss", "n1_tree_rss", "n2_tree_rss", "m_tree_rss",
    "u_maps", "n1_maps", "n2_maps", "m_maps", "n_maps_comm",
    "u_procs", "n1_procs", "n1_acc", "n2_acc", "m_acc",
    "n_new1", "n_main", "noise", "miss", "miss_kind_only", "miss_pattern_noise", "miss_spelling", "miss_symlink_alias", "miss_symlink_target", "miss_cache_state", "miss_pseudo_fs", "extra", "args",
    "n1_classes",
]


def aggregate(out_dir, roots):
    rows, groups = [], {"miss": {}, "extra": {}, "miss_kind": {}}
    breakdown = {}
    repos = []
    for root in roots:
        env = os.path.basename(os.path.normpath(root))
        for rdir in sorted(os.listdir(root)):
            if ".partial-" in rdir or ".attempt" in rdir:
                continue
            rpath = os.path.join(root, rdir)
            info = read_json(os.path.join(rpath, "repo.json"))
            if not info:
                continue
            done = read_json(os.path.join(rpath, "done"))
            fail = read_json(os.path.join(rpath, "fail"))
            repos.append({"env": env, "repo": info.get("repo"), "commit": info.get("commit_used") or info.get("commit"),
                          "status": "done" if done else ("fail" if fail else "incomplete"),
                          "fail": (fail or {}).get("class", "") + ":" + (fail or {}).get("stage", "") if fail else "",
                          "lane": info.get("lane"), "pm": (info.get("pm") or {}).get("name"), "node": info.get("node"),
                          "vp_version": info.get("vp_version"), "tier": info.get("tier"), "n_cases": len(info.get("cases") or [])})
            for c in info.get("cases") or []:
                cdir = os.path.join(rpath, c["id"])
                res = read_json(os.path.join(cdir, "result.json"))
                runs = read_json(os.path.join(cdir, "runs.json"), {})
                if not res:
                    continue
                g = lambda m, k: (runs.get(m) or {}).get(k, "")
                cmp = res.get("cmp") or {}
                rows.append({
                    "env": env, "lane": info.get("lane"), "repo": info.get("repo"),
                    "commit": info.get("commit_used") or info.get("commit"), "tier": info.get("tier"),
                    "category": info.get("category"), "stars": info.get("stars"), "case": c["id"], "kind": c.get("kind"),
                    "source": c.get("source"), "pm": (info.get("pm") or {}).get("name"), "node": info.get("node"),
                    "vp_version": info.get("vp_version"), "classes": "|".join(res.get("classes", [])),
                    "env_fail": res.get("env_fail", ""),
                    "u_rc": g("untracked", "rc"), "n1_rc": g("new1", "rc"), "n2_rc": g("new2", "rc"), "m_rc": g("main", "rc"),
                    "u_wall": g("untracked", "wall"), "n1_wall": g("new1", "wall"), "n2_wall": g("new2", "wall"), "m_wall": g("main", "wall"),
                    "u_rss": g("untracked", "maxrss_kb"), "n1_rss": g("new1", "maxrss_kb"), "n2_rss": g("new2", "maxrss_kb"), "m_rss": g("main", "maxrss_kb"),
                    "u_tree_rss": g("untracked", "peak_tree_rss_kb"), "n1_tree_rss": g("new1", "peak_tree_rss_kb"),
                    "n2_tree_rss": g("new2", "peak_tree_rss_kb"), "m_tree_rss": g("main", "peak_tree_rss_kb"),
                    "u_maps": g("untracked", "peak_maps"), "n1_maps": g("new1", "peak_maps"), "n2_maps": g("new2", "peak_maps"),
                    "m_maps": g("main", "peak_maps"), "n_maps_comm": g("new1", "peak_maps_comm"),
                    "u_procs": g("untracked", "peak_procs"), "n1_procs": g("new1", "peak_procs"),
                    "n1_acc": g("new1", "accesses"), "n2_acc": g("new2", "accesses"), "m_acc": g("main", "accesses"),
                    "n_new1": cmp.get("n_new1", ""), "n_main": cmp.get("n_main", ""), "noise": cmp.get("noise", ""),
                    "miss": cmp.get("miss", ""), "miss_kind_only": cmp.get("miss_kind_only", ""),
                    "miss_pattern_noise": cmp.get("miss_pattern_noise", ""), "miss_spelling": cmp.get("miss_spelling", ""), "miss_symlink_alias": cmp.get("miss_symlink_alias", ""),
                    "miss_symlink_target": cmp.get("miss_symlink_target", ""),
                    "miss_cache_state": cmp.get("miss_cache_state", ""), "miss_pseudo_fs": cmp.get("miss_pseudo_fs", ""),
                    "extra": cmp.get("extra", ""),
                    "args": " ".join(c.get("args", [])),
                    "n1_classes": "|".join((res.get("new1") or {}).get("classes", [])),
                })
                for bk in ("extra_by_kind", "extra_by_root"):
                    tgt = breakdown.setdefault(env, {}).setdefault(bk, {})
                    for k2, n2 in (cmp.get(bk) or {}).items():
                        tgt[k2] = tgt.get(k2, 0) + n2
                for kind in ("miss", "extra", "miss_kind"):
                    for gk, n in (cmp.get(f"{kind}_groups") or {}).items():
                        e = groups[kind].setdefault(gk, {"pairs": 0, "cases": 0, "examples": []})
                        e["pairs"] += n
                        e["cases"] += 1
                        if len(e["examples"]) < 5:
                            e["examples"].append(f"{env}/{rdir}/{c['id']}")
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "cases.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        for r in rows:
            w.writerow(r)
    with open(os.path.join(out_dir, "repos.csv"), "w", newline="") as f:
        fields = ["env", "repo", "commit", "status", "fail", "lane", "pm", "node", "vp_version", "tier", "n_cases"]
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in repos:
            w.writerow(r)
    for kind in groups:
        groups[kind] = dict(sorted(groups[kind].items(), key=lambda kv: -kv[1]["cases"]))
    write_json(os.path.join(out_dir, "groups.json"), groups)
    write_json(os.path.join(out_dir, "extra_breakdown.json"), breakdown)
    return rows, repos, groups


if __name__ == "__main__":
    if sys.argv[1] == "aggregate":
        rows, repos, groups = aggregate(sys.argv[2], sys.argv[3:])
        print(f"cases={len(rows)} repos={len(repos)} miss_groups={len(groups['miss'])} extra_groups={len(groups['extra'])}")
    elif sys.argv[1] == "case":
        d = sys.argv[2]
        ctx = read_json(os.path.join(d, "..", "ctx.json"), {})
        print(json.dumps(classify(d, ctx), indent=1)[:5000])
