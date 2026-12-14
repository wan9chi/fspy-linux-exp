// palot-style scan: find processes whose /proc/<pid>/exe equals the target path.
import fs from "node:fs";
const [target, wantPid] = [fs.realpathSync(process.argv[2]), process.argv[3]];
const hits = [];
for (const d of fs.readdirSync("/proc")) {
  if (!/^\d+$/.test(d)) continue;
  try { if (fs.readlinkSync(`/proc/${d}/exe`) === target) hits.push(d); } catch {}
}
console.log(hits.includes(wantPid) ? "found" : `not found (hits: ${hits.join(",") || "none"})`);
