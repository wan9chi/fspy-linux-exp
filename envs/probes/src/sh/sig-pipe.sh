#!/bin/sh
# Shell pipeline for the signal probes. usage: sig-pipe.sh OUTDIR
# Three stages (separate sh processes) write ready.N with their pid; stage 1 waits for OUTDIR/go, then emits lines.
D=$1; S=$(dirname "$0")/sig-stage.sh
sh "$S" 1 "$D" | sh "$S" 2 "$D" | sh "$S" 3 "$D"
