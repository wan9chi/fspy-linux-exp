// usage: node ff.mjs <url> [firefoxUserPrefs-json]
import { firefox } from "playwright-core";
const [url, prefs] = process.argv.slice(2);
const t0 = Date.now();
const browser = await firefox.launch({ executablePath: process.env.FF, timeout: 30000, firefoxUserPrefs: prefs ? JSON.parse(prefs) : {} });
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
