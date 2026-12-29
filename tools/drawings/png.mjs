// The two drawings of the pipeline notebook as PNG, 1920 pixels wide. A notebook stores its pictures as PNG.
//
//     (cd apps/tarifguard && npm ci && npx playwright install chromium)    # once
//     node tools/drawings/png.mjs
//
// It takes the SVG files that draw.py wrote and photographs them in Chromium. The notebook holds the same picture in the
// stored output of its cells: replace both together, a test compares them.
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { fileURLToPath, pathToFileURL } from "node:url";

const root = new URL("../../", import.meta.url);
const { chromium } = createRequire(new URL("apps/tarifguard/package.json", root))("playwright");
const browser = await chromium.launch();
for (const name of ["schritte", "datenmodell"]) {
  const svg = fileURLToPath(new URL(`notebooks/ai-pipeline/bilder/${name}.svg`, root));
  const [, width, height] = readFileSync(svg, "utf8").match(/viewBox="0 0 (\d+) (\d+)"/).map(Number);
  const page = await browser.newPage({ viewport: { width, height }, deviceScaleFactor: 1920 / width });
  await page.goto(pathToFileURL(svg).href);
  await page.screenshot({ path: svg.replace(/svg$/, "png") });
}
await browser.close();
