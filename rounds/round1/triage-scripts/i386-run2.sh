#!/bin/bash
# (1) node spawn of the i386 binary under new: does libuv's execvp fall back to /bin/sh?
# (2) a 64-bit binary making i386 syscalls with int 0x80: tracked, killed, or untracked?
cd ~/i386t
python3 -I ~/mk-i386.py a32 && ELF64=1 python3 -I ~/mk-i386.py a64int80 int80-out.txt && chmod +x a32 a64int80
NODE=$(ls -d ~/exp/tools/node-v24/bin/node 2>/dev/null || command -v node)
rm -f new-spawn.csv; ~/exp/bin/fspy-cli-new -o new-spawn.csv $NODE -e 'const r=require("child_process").spawnSync("./a32");console.log("spawn status",r.status,"error",r.error&&r.error.code,"stderr",String(r.stderr).slice(0,120))' > spawn.log 2>&1
echo "===== node spawn under new"; cat spawn.log; echo "execs:"; grep -E '/bin/sh|a32' new-spawn.csv | sort -u
for m in untracked new main; do
  rm -f int80-out.txt $m-int80.csv
  if [ $m = untracked ]; then ./a64int80 > $m-int80.log 2>&1; echo rc=$? >> $m-int80.log
  else ~/exp/bin/fspy-cli-$m -o $m-int80.csv ./a64int80 > $m-int80.log 2>&1; echo cli_rc=$? >> $m-int80.log; fi
  echo "===== a64int80 $m"; cat $m-int80.log; [ -f int80-out.txt ] && echo "int80-out.txt created: $(cat int80-out.txt)" || echo "int80-out.txt NOT created"
  [ -f $m-int80.csv ] && { echo "csv rows:"; sort -u $m-int80.csv; }
done
