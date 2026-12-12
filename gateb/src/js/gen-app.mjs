// Writes a generated TS/TSX app of N modules into DIR (deterministic). usage: node gen-app.mjs DIR N
import fs from "node:fs";
import path from "node:path";
const [dir, nStr] = process.argv.slice(2); const n = Number(nStr);
fs.mkdirSync(path.join(dir, "src/lib"), { recursive: true });
for (let i = 0; i < n; i++) {
  const deps = [1, 7, 31].map((d) => i - d).filter((d) => d >= 0);
  const imports = deps.map((d) => `import { f${d}, T${d} } from "./m${d}";`).join("\n");
  const body = deps.map((d) => `f${d}(x + ${i % 13})`).join(" + ") || "x";
  fs.writeFileSync(path.join(dir, `src/lib/m${i}.ts`),
    `${imports}\nexport interface T${i} { id: number; name: string; tags: string[] }\n` +
    `export const k${i}: T${i} = { id: ${i}, name: "m${i}", tags: ["a${i % 5}", "b${i % 3}"] };\n` +
    `export function f${i}(x: number): number { return (${body}) % 1000003; }\n` +
    `export class C${i} { constructor(public v: T${i}) {} get label(): string { return this.v.name + ":" + f${i}(${i}); } }\n`);
}
const comp = [];
for (let i = 0; i < n; i += 10) comp.push(`import { C${i}, k${i} } from "./lib/m${i}";`);
fs.writeFileSync(path.join(dir, "src/app.tsx"),
  comp.join("\n") + `\nconst h = (t: string, p: any, ...c: any[]) => ({ t, p, c });\n` +
  `export const App = () => <div>{[${Array.from({ length: Math.ceil(n / 10) }, (_, j) => `new C${j * 10}(k${j * 10}).label`).join(", ")}].map((s) => <span>{s}</span>)}</div>;\n` +
  `console.log(JSON.stringify(App()).length);\n`);
fs.writeFileSync(path.join(dir, "tsconfig.json"), JSON.stringify({ compilerOptions: { jsx: "react", jsxFactory: "h", strict: true, target: "es2022", module: "esnext", moduleResolution: "bundler", noEmit: true }, include: ["src"] }));
