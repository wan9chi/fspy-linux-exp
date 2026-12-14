#!/bin/bash
# After cs-post-soak.sh: run boardsesh c1-typecheck under new with lldb attached to `node next build`.
true
R=~/exp/triage/boardsesh/runs
for i in 2 3; do
  ~/exp/triage/cs-lldb.sh $R/lldb.$i &
  L=$!
  python3 -I ~/exp/triage/cs-signals.py boardsesh__boardsesh c1-typecheck new $R/lldb.$i
  wait $L
  echo "round $i: $(grep -c . $R/lldb.$i.lldb) lldb lines; stop: $(grep -m1 -E 'stop reason|exited with status' $R/lldb.$i.lldb)"
  grep -q "stop reason = signal SIGSEGV" $R/lldb.$i.lldb && break
done
echo LLDB-DONE
