// Child sets process.title; parent reads the child cmdline from /proc.
import { spawn } from "node:child_process";
import { once } from "node:events";
import fs from "node:fs";
const child = spawn(process.execPath, ["-e", "process.title = \"my-title\"; process.stdout.write(\"ready\\n\"); process.stdin.resume()"], { stdio: ["pipe", "pipe", "inherit"] });
await once(child.stdout, "data");
console.log(JSON.stringify(fs.readFileSync(`/proc/${child.pid}/cmdline`, "utf8").replaceAll("\0", " ").trim()));
child.stdin.end(); await once(child, "exit");
