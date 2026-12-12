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
