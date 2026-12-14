// Multi-process Node task for the signal probes. usage: node sig-node.mjs OUTDIR
// Parent: 2 worker_threads (busy, reading files), 2 child processes with stdin pipes; writes OUTDIR/ready
// (child pids) once all are up, polls for OUTDIR/go, then waits for the children, stops the workers, writes
// OUTDIR/result.json and exits 0. Child (--child I): writes child-I.ready, polls for go, writes child-I.out,
// exits 0; exits 3 on stdin EOF.
import { spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { Worker, isMainThread, parentPort, workerData } from "node:worker_threads";
import { fileURLToPath } from "node:url";

const self = fileURLToPath(import.meta.url);
const poll = (p, cb) => { const t = setInterval(() => { if (fs.existsSync(p)) { clearInterval(t); cb(); } }, 20); };

if (!isMainThread) {
  let stop = false, n = 0;
  parentPort.on("message", (m) => { if (m === "stop") stop = true; });
  parentPort.postMessage("ready");
  const tick = () => {
    if (stop) { parentPort.postMessage({ n: n > 0 }); return; }
    for (let i = 0; i < 50; i++) { fs.readFileSync(self); n++; }
    setImmediate(tick);
  };
  tick();
} else if (process.argv[2] === "--child") {
  const [, , , i, dir] = process.argv;
  fs.writeFileSync(path.join(dir, `child-${i}.ready`), String(process.pid));
  process.stdin.on("end", () => process.exit(3));
  process.stdin.resume();
  poll(path.join(dir, "go"), () => { fs.writeFileSync(path.join(dir, `child-${i}.out`), `child ${i} done\n`); process.exit(0); });
} else {
  const dir = process.argv[2];
  const workers = [0, 1].map((i) => new Worker(self, { workerData: i }));
  const wready = workers.map((w) => new Promise((r) => w.once("message", r)));
  const children = [0, 1].map((i) => spawn(process.execPath, [self, "--child", String(i), dir], { stdio: ["pipe", "inherit", "inherit"] }));
  const exits = children.map((c) => new Promise((r) => c.on("exit", (code, sig) => r(sig ? `signal:${sig}` : `exit:${code}`))));
  await Promise.all(wready);
  await Promise.all([0, 1].map((i) => new Promise((r) => poll(path.join(dir, `child-${i}.ready`), r))));
  fs.writeFileSync(path.join(dir, "ready.tmp"), children.map((c) => c.pid).join(" ") + "\n");
  fs.renameSync(path.join(dir, "ready.tmp"), path.join(dir, "ready"));
  await new Promise((r) => poll(path.join(dir, "go"), r));
  const statuses = await Promise.all(exits);
  const wres = await Promise.all(workers.map((w) => { const p = new Promise((r) => w.once("message", r)); w.postMessage("stop"); return p; }));
  await Promise.all(workers.map((w) => w.terminate()));
  fs.writeFileSync(path.join(dir, "result.json"), JSON.stringify({ children: statuses, workers: wres }) + "\n");
}
