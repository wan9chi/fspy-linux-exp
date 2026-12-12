// Headless Chromium with its sandbox on; report page content and whether renderers run in their own user namespace.
import { chromium } from "playwright-core";
import fs from "node:fs";
const [exe, url] = process.argv.slice(2);
const t0 = Date.now();
const browser = await chromium.launch({ executablePath: exe, chromiumSandbox: true, timeout: 30000 });
try {
  const page = await browser.newPage();
  page.on("crash", () => console.log("EVENT page crash"));
  await page.goto(url, { timeout: 20000 });
  console.log("CONTENT", (await page.content()).replace(/\s+/g, " ").slice(0, 100));
  const ppid = (p) => { try { return fs.readFileSync(`/proc/${p}/stat`, "utf8").split(") ")[1].split(" ")[1]; } catch { return null; } };
  const mine = fs.readlinkSync("/proc/self/ns/user");
  const desc = (p) => { let q = p; for (let i = 0; i < 20 && q && q !== "1"; i++) { if (q === String(process.pid)) return true; q = ppid(q); } return false; };
  const r = [];
  for (const d of fs.readdirSync("/proc")) {
    if (!/^\d+$/.test(d) || d === String(process.pid) || !desc(d)) continue;
    try {
      const cmd = fs.readFileSync(`/proc/${d}/cmdline`, "utf8");
      const type = (cmd.match(/--type=([a-z-]+)/) || [, "browser"])[1];
      const ns = fs.readlinkSync(`/proc/${d}/ns/user`) !== mine ? "own-userns" : "same-userns";
      const filters = (fs.readFileSync(`/proc/${d}/status`, "utf8").match(/Seccomp_filters:\s*(\d+)/) || [, "?"])[1];
      r.push(`${type}:${ns}:filters=${filters}`);
    } catch {}
  }
  console.log("PROCS", [...new Set(r)].sort().join(" "));
} catch (e) {
  console.log("ERROR", String(e).split("\n")[0]); process.exitCode = 2;
} finally { await browser.close(); console.log("elapsed_ms", Date.now() - t0); }
