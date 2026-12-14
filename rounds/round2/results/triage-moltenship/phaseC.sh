#!/bin/bash
# the shared ms-playwright dir lost chromium_headless_shell-1248 at 06:29 (another session): use a private copy
T=$HOME/exp/r2/triage/moltenship; R=$T/run.py; W=$T/lane/work/Moltenship__time
export MOLTEN_PW=$T/ms-playwright
cd $HOME/exp/r2/harness
python3 -I - <<'PY'
import os, subprocess, sys
sys.path.insert(0, os.getcwd())
from common import base_env
T = os.path.expanduser("~/exp/r2/triage/moltenship"); W = f"{T}/lane/work/Moltenship__time"
env = base_env("molten", 24); env["PLAYWRIGHT_BROWSERS_PATH"] = f"{T}/ms-playwright"
env["PATH"] = f"{W}/tools/a11y/node_modules/.bin:{W}/node_modules/.bin:" + env["PATH"]
rc = subprocess.run("vp exec --filter a11y playwright install --only-shell chromium", shell=True, cwd=W, env=env,
                    stdin=subprocess.DEVNULL).returncode
print("install rc", rc, flush=True)
PY
ls $MOLTEN_PW
python3 -I $R full-new1-F2 new1 full $T/cacheF
python3 -I $R full-untracked-F2 untracked full $T/cacheF
echo PHASE_C_DONE
