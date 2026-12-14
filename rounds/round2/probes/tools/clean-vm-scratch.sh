#!/bin/sh
# Removes gateB's scratch dirs on the VM (test outputs and stale work dirs), keeping work-full and browsers.
T="$HOME/exp/r2/tmp/gateB"
du -sh "$T"/* 2>/dev/null | sort -h | tail -5
rm -rf "$T"/test[0-9]* "$T"/work "$T"/work-run1 "$T"/t "$T"/dbg* "$T"/c2 "$T"/c3* "$T"/r "$T"/rel
du -sh "$T" 2>/dev/null
