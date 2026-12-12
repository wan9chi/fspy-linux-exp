// Bun for the mechanism matrix. usage: bun bun-ops.js FILEOPS
import fs from "node:fs";
const fo = process.argv[2];
fs.mkdirSync("bn/sub", { recursive: true }); fs.writeFileSync("bn/x.txt", "bun"); const s = fs.readFileSync("bn/x.txt", "utf8");
const n = fs.readdirSync("bn").length; const st = fs.statSync("bn/x.txt").size;
const a = Bun.spawnSync([fo, "bunspawn"]).stdout.toString().trim();
const p = Bun.spawn(["/bin/sh", "-c", "cat bn/x.txt"], { stdout: "pipe" }); const b = (await new Response(p.stdout).text()).trim(); await p.exited;
const f = await Bun.file("bn/x.txt").text();
console.log(`bun read=${s} entries=${n} size=${st} spawnSync=${a} spawn=${b} file=${f}`);
