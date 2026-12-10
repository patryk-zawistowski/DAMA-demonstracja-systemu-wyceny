// Budowanie frontendu: esbuild (TypeScript + JSX) -> dist/
import * as esbuild from "esbuild";
import { createHash } from "node:crypto";
import { mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";

const watch = process.argv.includes("--watch");
rmSync("dist", { recursive: true, force: true });
mkdirSync("dist/assets", { recursive: true });

const options = {
  entryPoints: { app: "src/main.tsx" },
  bundle: true,
  outdir: "dist/assets",
  format: "esm",
  target: ["es2020", "chrome100", "edge100", "firefox100"],
  jsx: "automatic",
  minify: !watch,
  sourcemap: watch ? "inline" : false,
  loader: { ".svg": "dataurl" },
  define: { "process.env.NODE_ENV": JSON.stringify(watch ? "development" : "production") },
  logLevel: "info",
};

/**
 * Wersjonowanie zasobów: index.html odwołuje się do app.js?v=<skrót zawartości>.
 * Bez tego przeglądarka po aktualizacji potrafi dalej pokazywać stary interfejs z pamięci podręcznej.
 */
function writeIndex() {
  const hash = createHash("sha256");
  for (const f of ["dist/assets/app.js", "dist/assets/app.css"]) {
    try { hash.update(readFileSync(f)); } catch { hash.update(String(Date.now())); }
  }
  const v = hash.digest("hex").slice(0, 10);
  const html = readFileSync("index.html", "utf8")
    .replace("/assets/app.css", `/assets/app.css?v=${v}`)
    .replace("/assets/app.js", `/assets/app.js?v=${v}`);
  writeFileSync("dist/index.html", html);
}

if (watch) {
  const ctx = await esbuild.context({ ...options, plugins: [{ name: "index", setup: (b) => b.onEnd(writeIndex) }] });
  await ctx.watch();
} else {
  await esbuild.build(options);
  writeIndex();
}
