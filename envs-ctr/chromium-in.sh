#!/bin/bash
# INSIDE the Debian container: Playwright Chromium + its system libraries (Chromium probe, browser real cases).
export PATH=/w/tools/node-v24/bin:$PATH PLAYWRIGHT_BROWSERS_PATH=/w/tools/ms-playwright npm_config_cache=/w/npmc
mkdir -p /w/logs; cd /w && npx -y playwright@1.63.0 install-deps chromium > /w/logs/pw-deps.log 2>&1; echo "install-deps rc=$?"
npx -y playwright@1.63.0 install chromium > /w/logs/pw-install.log 2>&1; echo "install chromium rc=$?"
ls -d /w/tools/ms-playwright/chromium-*/chrome-linux*/chrome
