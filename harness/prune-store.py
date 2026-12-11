"""Free disk: block new installs, wait for running installs, prune the pnpm store and package-manager caches.

  python3 -I prune-store.py      (started by lanes-ctl.sh when free disk is low)
"""
import glob
import os
import shutil
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import EXP, TOOLS, base_env, disk_free_gb, now  # noqa: E402

LOCK = os.path.join(EXP, "STORE_PRUNE.lock")
INSTALL_WORDS = {"install", "i", "add", "dlx", "ci"}


def installs_running():
    me = os.getpid()
    for pid in os.listdir("/proc"):
        if not pid.isdigit() or int(pid) == me:
            continue
        try:
            argv = open(f"/proc/{pid}/cmdline", "rb").read().split(b"\0")
        except OSError:
            continue
        names = [os.path.basename(a.decode(errors="replace")) for a in argv[:3]]
        words = {a.decode(errors="replace") for a in argv[1:6]}
        if any(n.startswith(("pnpm", "npm", "yarn", "bun", "corepack", "pnpm.cjs", "npm-cli.js", "yarn.js")) for n in names) and words & INSTALL_WORDS:
            return True
    return False


def main():
    log = open(os.path.join(EXP, "logs", "prune-store.log"), "a")
    try:
        fd = os.open(LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.write(fd, str(os.getpid()).encode())
        os.close(fd)
    except FileExistsError:
        if time.time() - os.path.getmtime(LOCK) < 3600:
            return
        os.unlink(LOCK)
        return main()
    try:
        log.write(f"{now()} start disk={disk_free_gb():.1f}G\n")
        t0 = time.time()
        while installs_running() and time.time() - t0 < 1200:
            time.sleep(10)
        if installs_running():
            log.write(f"{now()} installs still running after 20 min, skipping prune\n")
            return
        env = base_env("prune", 24)
        r = subprocess.run(["pnpm", "store", "prune"], env=env, capture_output=True, text=True, cwd=EXP, timeout=1800)
        log.write(f"{now()} pnpm store prune rc={r.returncode} {(r.stdout + r.stderr)[-300:]!r}\n")
        # pnpm 9/10 keep their own v10 store next to v11; only a pnpm 10 prunes it
        pnpm10 = sorted(glob.glob(f"{TOOLS}/corepack/v1/pnpm/10.*/bin/pnpm.cjs"))
        if pnpm10 and os.path.isdir(f"{TOOLS}/pnpm-store/v10"):
            r = subprocess.run(["node", pnpm10[-1], "store", "prune", "--store-dir", f"{TOOLS}/pnpm-store"], env=env, capture_output=True, text=True, cwd=EXP, timeout=1800)
            log.write(f"{now()} v10 store prune rc={r.returncode} {(r.stdout + r.stderr)[-200:]!r}\n")
        # pnpm's default store also takes writes from repos whose own config overrides the store dir
        default_store = os.path.expanduser("~/.local/share/pnpm/store")
        if os.path.isdir(default_store):
            r = subprocess.run(["pnpm", "store", "prune", "--store-dir", default_store], env=env, capture_output=True, text=True, cwd=EXP, timeout=1800)
            log.write(f"{now()} default store prune rc={r.returncode} {(r.stdout + r.stderr)[-200:]!r}\n")
        # deleting caches can change what a running case does (a re-download), so only when the prune was not enough
        if disk_free_gb() >= 10:
            log.write(f"{now()} done disk={disk_free_gb():.1f}G (caches kept)\n")
            return
        for d in (os.path.expanduser("~/.cache/pnpm"), os.path.expanduser("~/.cache/yarn"), f"{TOOLS}/bun-cache", f"{TOOLS}/npm-cache",
                  os.path.expanduser("~/.yarn/berry/cache")):
            shutil.rmtree(d, ignore_errors=True)
        log.write(f"{now()} done disk={disk_free_gb():.1f}G\n")
    finally:
        os.unlink(LOCK)
        log.close()


if __name__ == "__main__":
    main()
