// usage: node title-child.mjs READY RELEASE TITLE — sets process.title, writes READY (pid), waits for RELEASE.
import fs from "node:fs";
const [ready, release, title] = process.argv.slice(2);
process.title = title;
fs.writeFileSync(ready + ".tmp", `${process.pid}\n`); fs.renameSync(ready + ".tmp", ready);
const t = setInterval(() => { if (fs.existsSync(release)) { clearInterval(t); process.exit(0); } }, 10);
setTimeout(() => process.exit(3), 60000).unref();
