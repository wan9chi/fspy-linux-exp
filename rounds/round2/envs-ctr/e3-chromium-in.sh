#!/bin/bash
# INSIDE E3: Playwright Chromium + its system libraries (for the §4.6 Chromium probe and Playwright real cases)
export PLAYWRIGHT_BROWSERS_PATH=/w/tools/ms-playwright npm_config_cache=/w/npmc
cd /w && npx -y playwright@1.63.0 install-deps chromium > /w/pw-deps.log 2>&1; echo "install-deps rc=$?"
npx -y playwright@1.63.0 install chromium > /w/pw-install.log 2>&1; echo "install chromium rc=$?"
ls /w/tools/ms-playwright; ls -d /w/tools/ms-playwright/chromium-*/chrome-linux*/chrome
