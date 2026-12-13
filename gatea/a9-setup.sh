#!/bin/bash
# A9 inputs on x86-64: C repros, Playwright Firefox + Chromium (+ headless shell), dotnet runtime, PyInstaller app, appimagetool
. "$(dirname "$0")/common.sh"; item a9
mkdir -p c && cd c
gcc -O2 -DSYS_SECCOMP=1 -o owntrap $S/owntrap.c && gcc -O2 -o spawnloop-glibc $S/spawnloop.c -pthread && gcc -O2 -o selfexe $S/selfexe.c && gcc -O2 -o reexec $S/reexec.c && gcc -O2 -o eloop $S/eloop.c && gcc -O2 -o tsync $S/tsync.c && ln -sf /usr/bin/true link-true && echo "C built"
cd ..; mkdir -p js www; cp $S/ff.mjs $S/pw.mjs js/; cp $S/page.html www/
export PLAYWRIGHT_BROWSERS_PATH=$W/a9/pw-browsers
(cd js; [ -d node_modules/playwright-core ] || { echo '{"name":"a9js","private":true,"type":"module"}' > package.json; npm install -q --no-audit --no-fund playwright-core playwright 2>&1 | tail -1; }
 echo "playwright $(node -p 'require("playwright-core/package.json").version')"
 npx playwright install --with-deps firefox chromium chromium-headless-shell > ../pw-install.log 2>&1; echo "pw install rc=$?")
ls pw-browsers
mkdir -p dl
[ -x dl/dotnet/dotnet ] || { curl -fsSL https://dot.net/v1/dotnet-install.sh -o dl/dotnet-install.sh && bash dl/dotnet-install.sh --runtime dotnet --channel 8.0 --install-dir dl/dotnet > dl/dotnet.log 2>&1; echo "dotnet rc=$?"; }
[ -x dl/appimagetool-x86_64.AppImage ] || { curl -fsSL -o dl/appimagetool-x86_64.AppImage https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage && chmod +x dl/appimagetool-x86_64.AppImage; echo "appimage rc=$?"; }
if [ ! -x pyi/dist/pyiapp ]; then
  dpkg -s python3-venv >/dev/null 2>&1 || sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq python3-venv >/dev/null 2>&1
  mkdir -p pyi; cp $S/app.py $S/pyiapp.spec pyi/
  python3 -m venv pyi/venv && pyi/venv/bin/pip install -q pyinstaller > pyi/pip.log 2>&1 && (cd pyi && venv/bin/pyinstaller -y pyiapp.spec > build.log 2>&1); echo "pyinstaller rc=$?"
fi
ls -la dl pyi/dist 2>&1 | grep -v total
echo "A9-SETUP-DONE"
