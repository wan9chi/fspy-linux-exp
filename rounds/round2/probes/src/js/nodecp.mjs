// Node process creation for the mechanism matrix. usage: node nodecp.mjs FILEOPS
// spawn, exec (through sh), execFile, fork (IPC child doing fs ops), worker_threads doing fs ops.
import { spawnSync, exec, execFile, fork } from "node:child_process";
import fs from "node:fs";
import { Worker, isMainThread, parentPort } from "node:worker_threads";
import { fileURLToPath } from "node:url";
const self = fileURLToPath(import.meta.url);
if (!isMainThread) {
  fs.mkdirSync("nw", { recursive: true }); fs.writeFileSync("nw/w.txt", "w"); parentPort.postMessage(fs.readdirSync("nw").length);
} else if (process.argv[2] === "--forked") {
  fs.mkdirSync("nf", { recursive: true }); fs.writeFileSync("nf/f.txt", "f"); process.send(fs.readFileSync("nf/f.txt", "utf8")); process.exit(0);
} else {
  const fo = process.argv[2];
  const r = [];
  r.push("spawn:" + spawnSync(fo, ["spawned"], { encoding: "utf8" }).stdout.trim());
  r.push("exec:" + (await new Promise((res) => exec(`${fo} execd`, (e, o) => res(o.trim())))));
  r.push("execFile:" + (await new Promise((res) => execFile("/bin/sh", ["-c", "ls -d fo"], (e, o) => res(o.trim())))));
  r.push("fork:" + (await new Promise((res) => { const c = fork(self, ["--forked"]); c.on("message", res); })));
  r.push("worker:" + (await new Promise((res) => new Worker(self).on("message", res))));
  console.log(r.join(" | "));
}
