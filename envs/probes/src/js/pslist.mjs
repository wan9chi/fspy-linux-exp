// pm2-style process list from inside the task: start a child that sets process.title, find it with ps-list and
// with pidusage-style /proc reads. usage: node pslist.mjs PSLIST_DIR (a dir with node_modules/ps-list)
import { spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";
const psList = (await import(pathToFileURL(path.join(process.argv[2], "node_modules/ps-list/index.js")).href)).default;
const child = spawn(process.execPath, ["-e", "process.title='gateb-pm2-child'; console.log('ready'); setInterval(()=>{},1000)"], { stdio: ["ignore", "pipe", "inherit"] });
await new Promise((r) => child.stdout.once("data", r));
const pid = child.pid;
const list = await psList();
const e = list.find((p) => p.pid === pid);
const stat = fs.readFileSync(`/proc/${pid}/stat`, "utf8");
const rest = stat.slice(stat.lastIndexOf(")") + 2).split(" ");
const comm = stat.slice(stat.indexOf("(") + 1, stat.lastIndexOf(")"));
const cmdline = fs.readFileSync(`/proc/${pid}/cmdline`, "utf8").replace(/\0+$/, "").split("\0").join(" ");
const out = {
  pslist_found: !!e, pslist_name: e && e.name, pslist_cmd: e && e.cmd, pslist_ppid_is_me: e && e.ppid === process.pid,
  stat_comm: comm, stat_state_ok: /[RSD]/.test(rest[0]), stat_ppid_is_me: Number(rest[1]) === process.pid,
  cpu_fields_numeric: [rest[11], rest[12]].every((x) => /^\d+$/.test(x)), cmdline,
};
for (const [k, v] of Object.entries(out)) console.log(`${k}=${v}`);
child.kill();
