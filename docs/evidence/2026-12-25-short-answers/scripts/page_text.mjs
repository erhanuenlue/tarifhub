/**
 * What a reader sees: the text of the answer on the built product page, for every changed position and both pairs.
 *
 *   cd apps/tarifguard && node ../../docs/evidence/2026-12-25-short-answers/scripts/page_text.mjs <url> <out.json> [positions]
 *
 * It asks each question through the page (the picker, or the list of the six), waits for the simple search, opens
 * every closed part and keeps the text the browser shows of the answer: its innerText, with the answer's ID taken out.
 * No time stands in that part of the page. The lines around the answer (the search way, the order, what is not
 * measured) are not in it. Without positions it asks all of the page's own list, then the six prepared questions.
 * It judges nothing; display.py compares two recordings.
 */
import { writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";

const { chromium } = createRequire(path.join(process.cwd(), "package.json"))("@playwright/test");
const [url, out, only] = process.argv.slice(2);
if (!url || !out) {
  console.error("usage: page_text.mjs <url> <out.json> [position,position]");
  process.exit(2);
}
const PAIRS = { "pair-a": "1368.00+4700.00", "pair-b": "1012.00+1745.00" };
const LISTED = ["4700.00", "1368.00", "1012.00", "1745.00"];

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
await page.goto(url + "/change-analyst");
await page.getByTestId("picker-list").waitFor();
const codes = await page.locator('[data-testid="picker-list"] optgroup option').evaluateAll((o) => o.map((x) => x.value));
const asked = only ? only.split(",") : [...codes.sort(), ...Object.keys(PAIRS)];
const texts = {};
for (const question of asked) {
  if (question in PAIRS || LISTED.includes(question)) {
    await page.getByLabel("Frage").selectOption(question);
  } else {
    await page.getByTestId("picker-search").fill(question);
    await page.getByTestId("picker-search").press("Enter");
  }
  const answered = page.waitForResponse((r) => r.request().method() === "POST" && /\/search$/.test(new URL(r.url()).pathname));
  await page.getByTestId("ask").click();
  await answered;
  await page.locator('[data-testid="evidence-answer"][data-revision="2"]').waitFor();
  await page.locator('[data-testid="answer-phase"][data-phase="done"]').waitFor({ state: "attached" });
  const wanted = (PAIRS[question] ?? question).split("+");
  const shown = await page.getByTestId("answer-positions").innerText();
  if (!wanted.every((p) => shown.includes(p))) throw new Error(`${question}: the page shows ${shown}`);
  texts[PAIRS[question] ?? question] = await page.getByTestId("evidence-answer").evaluate((root) => {
    for (const part of root.querySelectorAll("details")) part.open = true;
    return root.innerText.replaceAll(root.getAttribute("data-answer-id"), "<ID>");
  });
}
await browser.close();
writeFileSync(out, JSON.stringify(texts, null, 1) + "\n");
console.log(`${Object.keys(texts).length} answers recorded`);
