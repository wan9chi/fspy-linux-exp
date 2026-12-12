// A traced parent reads a child's /proc/<pid>/cmdline after the child sets process.title.
import { spawn } from "node:child_process";
import { once } from "node:events";
import fs from "node:fs";
const child = spawn(process.execPath, ["-e", 'process.title = "my-title"; process.stdout.write("ready\\n"); process.stdin.resume()'], { stdio: ["pipe", "pipe", "inherit"] });
await once(child.stdout, "data");
const cmdline = fs.readFileSync(`/proc/${child.pid}/cmdline`, "utf8").split("\0").join(" ").trim();
const exe = fs.readlinkSync(`/proc/${child.pid}/exe`);
const comm = fs.readFileSync(`/proc/${child.pid}/comm`, "utf8").trim();
console.log(`title_cmdline=${JSON.stringify(cmdline)} exe=${exe} comm=${comm}`);
child.stdin.end();
await once(child, "exit");
