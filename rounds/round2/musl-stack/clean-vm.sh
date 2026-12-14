#!/bin/sh
nerdctl rm -f musl-stack-ctr >/dev/null 2>&1
rm -rf ~/exp/r2/musl-stack/work ~/exp/r2/musl-stack/tmp ~/exp/r2/tmp/musl-stack
