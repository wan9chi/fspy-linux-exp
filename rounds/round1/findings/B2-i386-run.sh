#!/bin/bash
# i386 repro: run ./a32 nested under sh with each backend; print child output, file created, CSV rows
cd ~/i386t
for m in untracked new main; do
  rm -f i386-out.txt $m.csv
  if [ $m = untracked ]; then /bin/sh -c './a32; echo child_rc=$?' > $m.log 2>&1; echo cli_rc=$? >> $m.log
  else ~/exp/bin/fspy-cli-$m -o $m.csv /bin/sh -c './a32; echo child_rc=$?' > $m.log 2>&1; echo cli_rc=$? >> $m.log; fi
  echo "===== $m"; cat $m.log; echo "files: $(ls -b | tr '\n' ' ')"; [ -f i386-out.txt ] && echo "i386-out.txt: $(cat i386-out.txt)"
  [ -f $m.csv ] && grep -c . $m.csv | sed 's/^/csv rows: /' && grep -E "i386|a32" $m.csv | sort -u
done
