// usage: node pw.mjs <executablePath> <sandbox: true|false|default> <url>
import { chromium } from "playwright-core";
const [exe, sb, url] = process.argv.slice(2);
const opts = { executablePath: exe, timeout: 30000 };
if (sb !== "default") opts.chromiumSandbox = sb === "true";
const t0 = Date.now();
const browser = await chromium.launch(opts);
try {
  const page = await browser.newPage();
  page.on("crash", () => console.log("EVENT page crash"));
  await page.goto(url, { timeout: 20000 });
  if (process.env.HOLD) await new Promise(r => setTimeout(r, 1000 * Number(process.env.HOLD)));
  console.log("CONTENT", (await page.content()).replace(/\s+/g, " ").slice(0, 120));
} catch (e) {
  console.log("ERROR", String(e).split("\n")[0]);
  process.exitCode = 2;
} finally {
  await browser.close();
  console.log("elapsed_ms", Date.now() - t0);
}
