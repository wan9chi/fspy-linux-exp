#!/bin/bash
# A task finds the node process it started with ps-list; untracked, round 1, and each B4 PR.
export PATH=$HOME/node-v24.21.0-linux-arm64/bin:$PATH NODE_EXTRA_CA_CERTS=/etc/ssl/certs/ca-certificates.crt TMPDIR=/var/tmp/x
D=/var/tmp/x/b4pslist
if [ ! -d $D/node_modules ]; then rm -rf $D; mkdir -p $D; cd $D; echo '{ "name": "b4pslist", "private": true, "type": "module" }' > package.json; npm install -q --no-audit --no-fund ps-list@9 2>&1 | tail -1; fi
cd $D
cat > find.mjs <<'J'
import { spawn } from "node:child_process";
import { once } from "node:events";
import path from "node:path";
import psList from "ps-list";

const child = spawn(process.execPath, ["-e", 'process.stdout.write("ready\\n"); process.stdin.resume()'], { stdio: ["pipe", "pipe", "inherit"] });
await once(child.stdout, "data");
const entry = (await psList()).find((p) => p.pid === child.pid);
const expected = path.basename(process.execPath);
console.log(entry?.name === expected ? "found the started process by name" : `not found by name: ${entry?.name} path=${entry?.path}`);
child.stdin.end();
await once(child, "exit");
J
echo "untracked: $(node find.mjs 2>&1)"
for v in new 14-proc-comm 15-proc-mm-map 16-other-exe-links; do
  echo "$v: $(~/exp/bin/fspy-cli-$v -o /dev/null node find.mjs 2>&1 | grep -v '^fspy' | tr '\n' ' ')"
done
