// Takes the pictures of the demo path for the appendix from a running console. No model is asked: the answer comes
// from the simple search, the other two are stored runs. From the repository root, with API and console started:
//   node praesentation/bilder/aufnahmen.mjs http://127.0.0.1:3216
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

const require = createRequire(new URL("../../apps/tarifguard/package.json", import.meta.url));
const { chromium } = require("@playwright/test");
const base = process.argv[2] ?? "http://127.0.0.1:3000";
const out = (name) => fileURLToPath(new URL(name, import.meta.url));

const browser = await chromium.launch();
const context = await browser.newContext({ viewport: { width: 900, height: 900 }, deviceScaleFactor: 2, locale: "de-CH" });
const page = await context.newPage();

/** The part of the page from the top of the first element to the bottom of the last, `side` px around it and `foot` below. */
async function shot(name, first, last, side = 8, foot = side) {
  const [a, b] = [await first.boundingBox(), await last.boundingBox()];
  const y = await page.evaluate(() => scrollY);
  const box = { x: Math.max(0, Math.min(a.x, b.x) - side), y: a.y + y - side };
  const right = Math.max(a.x + a.width, b.x + b.width) + side;
  await page.screenshot({
    path: out(name), fullPage: true,
    clip: { ...box, width: right - box.x, height: b.y + b.height + y + foot - box.y },
  });
  console.log(name);
}
const exact = (text) => page.getByText(text, { exact: true }).first();

await page.goto(`${base}/change-analyst`);
await page.waitForFunction(() => document.querySelector("[data-testid=ask]")?.disabled === false);
await page.getByTestId("ask").click();
await page.waitForFunction(() => document.querySelector("[data-testid=answer-phase]")?.dataset.phase === "done");
await page.waitForTimeout(500);
await shot("antwort.png", exact("Auf einen Blick"), page.getByText("Verrechnet das Labor pro Auftrag").first(), 14, 36);

await page.setViewportSize({ width: 680, height: 900 });
const state = page.getByText("Stand des Freigabebogens", { exact: true }).first();
await shot("freigabebogen.png", state, state.locator("xpath=.."), 0);

await page.setViewportSize({ width: 900, height: 900 });
const link = page.getByTestId("evidence-answer").locator("summary", { hasText: /^Beleg$/ }).first();
await link.click();
await link.locator("xpath=..").getByTestId("source").first().click();
await page.getByTestId("viewer-mark").first().waitFor();
await page.waitForTimeout(1500);
await page.mouse.move(600, 500);
await page.mouse.wheel(0, 2000);
await page.waitForTimeout(500);
const marks = await page.getByTestId("viewer-mark").evaluateAll((all) => all.map((m) => m.getBoundingClientRect().toJSON()));
const top = Math.min(...marks.map((m) => m.top));
const bottom = Math.max(...marks.map((m) => m.bottom));
const left = Math.min(...marks.map((m) => m.left));
const width = Math.max(...marks.map((m) => m.right)) - left;
await page.screenshot({ path: out("original.png"), clip: { x: left - 14, y: top - 70, width: width + 28, height: bottom - top + 104 } });
console.log("original.png");

await page.setViewportSize({ width: 680, height: 900 });
await page.goto(`${base}/change-analyst/gespeichert/P04`);
await page.waitForTimeout(2500);
await shot("suchentscheid-p04.png", exact("Suchentscheid des Agenten"), page.getByText("9.4 s", { exact: true }).first(), 10, 3);

await page.goto(`${base}/change-analyst/vergleichsarm/gespeichert/V02`);
await page.waitForTimeout(2500);
await shot("modellantwort-v02.png", page.getByText("12 von 15 Aussagen", { exact: false }).first(), page.getByText("tritt per 1. Juli 2026 in Kraft").first(), 14, 32);
await browser.close();
