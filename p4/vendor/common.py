"""Shared helpers for the fspy Linux experiment harness.

All harness scripts run with `python3 -I` and import this module by inserting
their own directory into sys.path explicitly.
"""
import json
import os
import re
import signal
import time

HARNESS = os.path.dirname(os.path.abspath(__file__))
# round 2: the experiment root is the harness's parent dir (VM ~/exp/r2, Actions ~/exp), so round 1's ~/exp stays untouched
EXP = os.environ.get("EXP") or os.path.dirname(HARNESS)
RESULTS = os.environ.get("EXP_RESULTS") or os.path.join(EXP, "results")
OFFICIAL_RESULTS = os.path.join(EXP, "results")
BIN = os.path.join(EXP, "bin")
QUEUE = os.path.join(EXP, "queue.jsonl")
MACHINE_ENV = os.path.join(EXP, "machine.json")

RUN_TIMEOUT = int(os.environ.get("EXP_RUN_TIMEOUT", "1200"))

# per-run fspy-cli binaries: mode name (before any `_r` rerun suffix) -> file in BIN; untracked has none
MODE_BIN = {"new1": "fspy-cli-new1", "new2": "fspy-cli-new2", "main": "fspy-cli-main"}


def machine():
    try:
        with open(MACHINE_ENV) as f:
            return json.load(f)
    except FileNotFoundError:
        return {}


# tools can be shared with round 1 (VM: ~/exp/tools) via machine.json "tools"
TOOLS = machine().get("tools") or os.path.join(EXP, "tools")
# disk thresholds (GB): prune below PRUNE_BELOW (guard.sh, after each repo); don't start a repo below MIN_FREE
MIN_FREE_GB = float(machine().get("min_free_gb", 8))
PRUNE_BELOW_GB = float(machine().get("prune_below_gb", 12))


def slug(repo):
    return repo.replace("/", "__")


def rslug(entry):
    """Results dir / claim key of a queue entry: the repo slug, plus `~<variant>` for extra passes (e.g. node26)."""
    v = entry.get("variant")
    return slug(entry["repo"]) + (f"~{v}" if v else "")


def now():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def read_json(path, default=None):
    try:
        with open(path) as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def write_json(path, obj):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(obj, f, indent=1, sort_keys=True)
    os.replace(tmp, path)


def tail(path, n=40, maxlen=6000):
    try:
        with open(path, "rb") as f:
            f.seek(0, 2)
            size = f.tell()
            f.seek(max(0, size - 200_000))
            data = f.read().decode("utf-8", "replace")
    except FileNotFoundError:
        return ""
    lines = data.splitlines()[-n:]
    return "\n".join(lines)[-maxlen:]


def mem_available_kb():
    with open("/proc/meminfo") as f:
        for line in f:
            if line.startswith("MemAvailable:"):
                return int(line.split()[1])
    return 0


def disk_free_gb(path=EXP):
    st = os.statvfs(path)
    return st.f_bavail * st.f_frsize / 1e9


def nearest_node(major):
    if major is None:
        return 24
    if major <= 20:
        return 20
    if major <= 22:
        return 22
    return 24


def base_env(lane, node_major, extra=None):
    """Environment for every repo command: minimal, reproducible, no tokens."""
    m = machine()
    env = {}
    for k in ("HOME", "USER", "LOGNAME", "SHELL", "TERM"):
        if k in os.environ:
            env[k] = os.environ[k]
    env["LANG"] = "C.UTF-8"
    env.setdefault("TERM", "dumb")
    tmp = os.path.join(EXP, "tmp", lane)
    os.makedirs(tmp, exist_ok=True)
    path = [
        f"{TOOLS}/node-v{node_major}/bin",
        f"{TOOLS}/shims-v{node_major}",
        f"{TOOLS}/bun/bin",
        "/usr/local/sbin",
        "/usr/local/bin",
        "/usr/sbin",
        "/usr/bin",
        "/sbin",
        "/bin",
    ]
    cargo = os.path.expanduser("~/.cargo/bin")
    if os.path.isdir(cargo):
        path.append(cargo)
    env["PATH"] = ":".join(path)
    env.update(
        CI="1",
        NO_COLOR="1",
        FORCE_COLOR="0",
        TURBO_FORCE="true",
        NX_SKIP_NX_CACHE="true",
        NX_DAEMON="false",
        TMPDIR=tmp,
        npm_config_store_dir=f"{TOOLS}/pnpm-store",
        pnpm_config_store_dir=f"{TOOLS}/pnpm-store",
        npm_config_cache=f"{TOOLS}/npm-cache",
        npm_config_fund="false",
        npm_config_audit="false",
        npm_config_update_notifier="false",
        PLAYWRIGHT_BROWSERS_PATH=f"{TOOLS}/ms-playwright",
        COREPACK_ENABLE_DOWNLOAD_PROMPT="0",
        COREPACK_ENABLE_AUTO_PIN="0",
        COREPACK_ENABLE_STRICT="0",
        COREPACK_HOME=f"{TOOLS}/corepack",
        BUN_INSTALL_CACHE_DIR=f"{TOOLS}/bun-cache",
        DO_NOT_TRACK="1",
        HUSKY="0",
        NEXT_TELEMETRY_DISABLED="1",
        ASTRO_TELEMETRY_DISABLED="1",
        NUXT_TELEMETRY_DISABLED="1",
        STORYBOOK_DISABLE_TELEMETRY="1",
        GIT_TERMINAL_PROMPT="0",
        # metadata/download caches per lane, deleted after each repo (they filled the VM disk when shared)
        npm_config_cache_dir=os.path.join(EXP, "lanes", lane, "pmcache", "pnpm"),
        pnpm_config_cache_dir=os.path.join(EXP, "lanes", lane, "pmcache", "pnpm"),
        YARN_CACHE_FOLDER=os.path.join(EXP, "lanes", lane, "pmcache", "yarn"),
        XDG_CACHE_HOME=os.path.join(EXP, "lanes", lane, "pmcache", "xdg"),  # Cypress, puppeteer, node-gyp downloads
    )
    if m.get("extra_ca"):
        env["NODE_EXTRA_CA_CERTS"] = m["extra_ca"]
    if extra:
        # override files are shared by machines: `$TOOLS` and `$PATH` expand per machine
        for k, v in extra.items():
            env[k] = str(v).replace("$TOOLS", TOOLS).replace("$PATH", env["PATH"])
    return env


def _proc_uid(pid):
    try:
        return os.stat(f"/proc/{pid}").st_uid
    except OSError:
        return -1


def tagged_pids(tag):
    """PIDs of our own processes whose environment contains EXP_RUN_TAG=<tag>."""
    needle = f"EXP_RUN_TAG={tag}\0".encode()
    uid = os.getuid()
    out = []
    for d in os.listdir("/proc"):
        if not d.isdigit():
            continue
        pid = int(d)
        if pid == os.getpid() or _proc_uid(pid) != uid:
            continue
        try:
            with open(f"/proc/{pid}/environ", "rb") as f:
                data = f.read()
        except OSError:
            continue
        if needle in data or data.endswith(needle[:-1]):
            out.append(pid)
    return out


def reap(tag):
    """SIGKILL every leftover process of a run. Returns how many were alive."""
    pids = tagged_pids(tag)
    for pid in pids:
        try:
            os.kill(pid, signal.SIGKILL)
        except OSError:
            pass
    if pids:
        time.sleep(0.5)
    return len(pids)


SUMMARY_RE = re.compile(r"^\s*fspy: (\d+) accesses\. status: (.*)$", re.M)


def parse_cli_summary(text):
    """(accesses, child_rc) from fspy-cli's last stderr line, or (None, None)."""
    ms = list(SUMMARY_RE.finditer(text))
    if not ms:
        return None, None
    m = ms[-1]
    acc = int(m.group(1))
    st = m.group(2)
    mm = re.search(r"exit status: (-?\d+)", st)
    if mm:
        return acc, int(mm.group(1))
    mm = re.search(r"signal: (\d+)", st)
    if mm:
        return acc, 128 + int(mm.group(1))
    return acc, None
