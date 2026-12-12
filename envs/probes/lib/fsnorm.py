"""Access sets: fspy-cli CSVs and strace logs, normalised for comparison.

CSV rows look like `Read("/path")` (bstr Debug escaping). strace logs come from
`strace -f -qq -y -s 4096 -e trace=%file,%process,chdir,fchdir`.
"""
import csv
import os
import re

# Syscalls fspy reports as accesses (crates/fspy_preload_linux/src/main.rs interceptor list), with the (dirfd, path)
# argument positions that name paths. dirfd None means relative to the cwd. readlink/readlinkat are trapped only to
# virtualize /proc/self/exe and are not reported, so they are not compared.
TRACKED = {
    "open": [(None, 0)], "creat": [(None, 0)], "stat": [(None, 0)], "lstat": [(None, 0)], "access": [(None, 0)],
    "execve": [(None, 0)], "mkdir": [(None, 0)], "rename": [(None, 0), (None, 1)],
    "link": [(None, 0), (None, 1)], "symlink": [(None, 1)], "stat64": [(None, 0)], "lstat64": [(None, 0)],
    "openat": [(0, 1)], "openat2": [(0, 1)], "newfstatat": [(0, 1)], "fstatat64": [(0, 1)], "statx": [(0, 1)],
    "faccessat": [(0, 1)], "faccessat2": [(0, 1)], "execveat": [(0, 1)],
    "mkdirat": [(0, 1)], "renameat": [(0, 1), (2, 3)], "renameat2": [(0, 1), (2, 3)], "linkat": [(0, 1), (2, 3)],
    "symlinkat": [(1, 2)],
}
DIRENTS = ("getdents", "getdents64")
PSEUDO = (b"/proc/", b"/sys/", b"/dev/")
PSEUDO_EXACT = (b"/proc", b"/sys", b"/dev")
LINE = re.compile(r"^(\d+)\s+(.*)$")
CALL = re.compile(r"^([a-z0-9_]+)\((.*)$", re.S)
FD_TOKEN = re.compile(r"^(AT_FDCWD|-?\d+)(?:<(.*)>)?$", re.S)
RAND = re.compile(rb"(?:[0-9]{6,}|[0-9a-f]{12,}|[0-9A-Za-z_-]{20,})")


def unescape_bstr(s):
    """Rust bstr/str Debug escaping -> bytes."""
    out = bytearray()
    i, n = 0, len(s)
    while i < n:
        c = s[i]
        if c == "\\" and i + 1 < n:
            d = s[i + 1]
            if d == "x":
                out.append(int(s[i + 2:i + 4], 16))
                i += 4
                continue
            if d == "u" and s[i + 2:i + 3] == "{":
                j = s.index("}", i)
                out += chr(int(s[i + 3:j], 16)).encode("utf-8")
                i = j + 1
                continue
            out += {"n": b"\n", "t": b"\t", "r": b"\r", "0": b"\0", "\\": b"\\", '"': b'"', "'": b"'"}.get(d, d.encode())
            i += 2
            continue
        out += c.encode("utf-8", "surrogateescape")
        i += 1
    return bytes(out)


ROW = re.compile(r'^(\w+)\("(.*)"\)$', re.S)


def load_csv(path):
    """-> set of (kind, path bytes)."""
    s = set()
    with open(path, newline="", encoding="utf-8", errors="surrogateescape") as f:
        for rec in csv.reader(f):
            if not rec:
                continue
            m = ROW.match(rec[0])
            if m:
                s.add((m.group(1), unescape_bstr(m.group(2))))
    return s


def unescape_c(s):
    """strace's C-style string escaping (octal, \\x, \\n ...) -> bytes."""
    out = bytearray()
    i, n = 0, len(s)
    while i < n:
        c = s[i]
        if c == "\\" and i + 1 < n:
            d = s[i + 1]
            if d == "x":
                out.append(int(s[i + 2:i + 4], 16))
                i += 4
                continue
            if d in "01234567":
                j = i + 1
                while j < n and j < i + 4 and s[j] in "01234567":
                    j += 1
                out.append(int(s[i + 1:j], 8) & 0xFF)
                i = j
                continue
            out += {"n": b"\n", "t": b"\t", "r": b"\r", "v": b"\v", "f": b"\f", "\\": b"\\", '"': b'"'}.get(d, d.encode())
            i += 2
            continue
        out += c.encode("utf-8", "surrogateescape")
        i += 1
    return bytes(out)


def split_args(s):
    """Top-level comma split of an strace argument list (quotes, brackets and fd <...> aware)."""
    args, cur, depth, i, n = [], [], 0, 0, len(s)
    while i < n:
        c = s[i]
        if c == '"':
            j = i + 1
            while j < n and s[j] != '"':
                j += 2 if s[j] == "\\" else 1
            cur.append(s[i:j + 1])
            i = j + 1
            if s[i:i + 3] == "...":
                cur.append("...")
                i += 3
            continue
        if c == "<" and cur and re.search(r"(AT_FDCWD|\d)$", "".join(cur)):
            j = s.find(">", i)
            # paths may contain '>' rarely; take up to the next '>' followed by ',' or ')' or end
            while j != -1 and j + 1 < n and s[j + 1] not in ",)":
                j = s.find(">", j + 1)
            if j == -1:
                j = n - 1
            cur.append(s[i:j + 1])
            i = j + 1
            continue
        if c in "[{(":
            depth += 1
        elif c in "]})":
            if depth == 0:  # end of the argument list
                args.append("".join(cur).strip())
                return args, s[i + 1:]
            depth -= 1
        if c == "," and depth == 0:
            args.append("".join(cur).strip())
            cur = []
            i += 1
            continue
        cur.append(c)
        i += 1
    args.append("".join(cur).strip())
    return args, ""


def parse_strace(log, cwd0):
    """-> (set of (syscall, path bytes), unresolved count). Paths absolute, not canonicalised."""
    import collections
    pending, cwd, unresolved = {}, {}, 0
    out = collections.Counter()
    last = {}  # pid -> (syscall name, entries added by its last call)
    denied = 0
    with open(log, encoding="utf-8", errors="surrogateescape") as f:
        for raw in f:
            m = LINE.match(raw.rstrip("\n"))
            if not m:
                continue
            pid, rest = m.group(1), m.group(2)
            if rest.startswith("--- SIGSYS") and "SYS_SECCOMP" in rest:
                # the program's own seccomp filter trapped its last call: it never reached the kernel
                sm = re.search(r"si_syscall=__NR_([a-z0-9_]+)", rest)
                lc = last.pop(pid, None)
                if lc and sm and sm.group(1) == lc[0]:
                    for e in lc[1]:
                        out[e] -= 1
                    denied += 1
                continue
            if rest.startswith("+++") or rest.startswith("---"):
                continue
            if rest.endswith("<unfinished ...>"):
                pending[pid] = rest[: -len("<unfinished ...>")].rstrip()
                continue
            if rest.startswith("<..."):
                mm = re.match(r"<\.\.\. ([a-z0-9_]+) resumed>(.*)$", rest)
                if not mm or pid not in pending:
                    continue
                rest = pending.pop(pid) + mm.group(2)
            cm = CALL.match(rest)
            if not cm:
                continue
            name, argstr = cm.group(1), cm.group(2)
            added = []
            last[pid] = (name, added)
            args, after = split_args(argstr)
            ret = after.split("=", 1)[1].strip() if "=" in after else ""
            here = cwd.get(pid, cwd0)
            # learn the cwd from AT_FDCWD</path>
            for a in args:
                fm = FD_TOKEN.match(a)
                if fm and fm.group(1) == "AT_FDCWD" and fm.group(2):
                    here = cwd[pid] = unescape_c(fm.group(2))
                    break
            if name in ("clone", "clone3", "fork", "vfork"):
                cm2 = re.match(r"(\d+)", ret)
                if cm2:
                    cwd[cm2.group(1)] = here
                continue
            if name == "chdir" and ret.startswith("0") and args and args[0].startswith('"'):
                p = unescape_c(args[0][1:-1])
                cwd[pid] = os.path.normpath(os.path.join(here, p))
                continue
            if name == "fchdir" and ret.startswith("0"):
                fm = FD_TOKEN.match(args[0]) if args else None
                if fm and fm.group(2) and fm.group(2).startswith("/"):
                    cwd[pid] = unescape_c(fm.group(2))
                continue
            if name in DIRENTS:
                fm = FD_TOKEN.match(args[0]) if args else None
                if fm and fm.group(2) and fm.group(2).startswith("/"):
                    added.append((name, unescape_c(fm.group(2))))
                    out[added[-1]] += 1
                else:
                    unresolved += 1
                continue
            if name not in TRACKED:
                continue
            for dfi, pi in TRACKED[name]:
                if pi >= len(args) or not args[pi].startswith('"'):
                    unresolved += 1
                    continue
                p = unescape_c(args[pi][1:args[pi].rindex('"')])
                if p == b"":
                    continue  # AT_EMPTY_PATH: an fd, not a path
                if p.startswith(b"/"):
                    added.append((name, p))
                    out[added[-1]] += 1
                    continue
                if dfi is None:
                    base = here
                else:
                    fm = FD_TOKEN.match(args[dfi]) if dfi < len(args) else None
                    if not fm:
                        unresolved += 1
                        continue
                    if fm.group(1) == "AT_FDCWD":
                        base = unescape_c(fm.group(2)) if fm.group(2) else here
                    elif fm.group(2) and fm.group(2).startswith("/"):
                        base = unescape_c(fm.group(2))
                    else:
                        unresolved += 1
                        continue
                added.append((name, os.path.join(base, p)))
                out[added[-1]] += 1
    return {e for e, n in out.items() if n > 0}, unresolved, denied


class Normaliser(object):
    """canonical form: lexical cleanup, parent dirs realpath'd (the last component kept), run dirs replaced."""

    def __init__(self, subs):
        # subs: [(prefix str, name str)]
        pairs = []
        for prefix, name in subs:
            if not prefix:
                continue
            b = os.fsencode(prefix.rstrip("/"))
            pairs.append((b, name.encode()))
            r = os.path.realpath(b)
            if r != b:
                pairs.append((r, name.encode()))
        self.subs = sorted(set(pairs), key=lambda t: -len(t[0]))
        self.cache = {}

    def __call__(self, p):
        p = re.sub(rb"/{2,}", b"/", p)
        if len(p) > 1:
            p = p.rstrip(b"/")
        d, b = os.path.split(p)
        if d not in self.cache:
            try:
                self.cache[d] = os.path.realpath(d) if os.path.isdir(d) else os.path.normpath(d)
            except (OSError, ValueError):
                self.cache[d] = os.path.normpath(d)
        p = os.path.join(self.cache[d], b) if b not in (b".", b"..") else os.path.normpath(p)
        p = re.sub(rb"^/proc/(self|thread-self|\d+)(/task/\d+)?(?=/|$)", b"/proc/N", p)
        for prefix, name in self.subs:
            if p == prefix or p.startswith(prefix + b"/"):
                p = name + p[len(prefix):]
                break
        return p


def excluded(p):
    """Paths ignored in the strace comparison: pseudo filesystems (ignored by design) and fspy's own files."""
    if p in PSEUDO_EXACT or p.startswith(PSEUDO) or p.startswith(b"/proc/N"):
        return True
    if b"fspy_preload_" in p or b"/vp_run-" in p:
        return True
    return False


MKTEMP = re.compile(rb"(?<=[.\-_])(?=[A-Za-z0-9]*[A-Z0-9])(?=[A-Za-z0-9]*[a-z])[A-Za-z0-9]{6}(?=/|$)")


def mask(p):
    """mkstemp/mkdtemp-style 6-character random suffixes -> XXXXXX (both sides, so two runs compare)."""
    return MKTEMP.sub(b"XXXXXX", p)


def compare_with_strace(strace_sets, mode_set):
    """Paths every strace run saw (reported syscalls) that the mode's CSV lacks. -> (missing_real, missing_random)."""
    sp = None
    for st in strace_sets:
        cur = {mask(p) for _, p in st if not excluded(p)}
        sp = cur if sp is None else sp & cur
    mp = {mask(p) for _, p in mode_set}
    missing = sorted(sp - mp)
    real = [p for p in missing if not RAND.search(os.path.basename(p))]
    rand = [p for p in missing if RAND.search(os.path.basename(p))]
    return real, rand


def dump_set(path, s):
    with open(path, "wb") as f:
        for k, p in sorted(s):
            f.write(k.encode() + b"\t" + p.replace(b"\n", b"\\n") + b"\n")
