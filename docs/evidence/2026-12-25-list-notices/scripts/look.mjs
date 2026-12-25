/**
 * The built page: at which of the 174 changed positions and both pairs the notice stands below the answer, whether every link of
 * it opens its original with a mark, and what the page looks like.
 *
 *   cd apps/tarifguard && node ../../docs/evidence/2026-12-25-list-notices/scripts/look.mjs <url> <folder> [width]
 *
 * It asks every question of the page's own list and the six prepared ones, in four windows side by side, and compares with
 * erwartet.json: a notice at exactly the positions marked «unter_den_174», with exactly their columns, and at none of the six.
 * It writes <folder>/page-<width>.json and pictures of a few states; it exits 1 at any deviation.
 */
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";
import { fileURLToPath } from "node:url";

const { chromium } = createRequire(path.join(process.cwd(), "package.json"))("@playwright/test");
const [url, folder, width = "1440"] = process.argv.slice(2);
if (!url || !folder) {
  console.error("usage: look.mjs <url> <folder> [width]");
  process.exit(2);
}
const here = path.dirname(fileURLToPath(import.meta.url));
const wanted = JSON.parse(readFileSync(path.join(here, "../erwartet.json"), "utf8")).positionen;
const PREPARED = ["pair-a", "pair-b", "4700.00", "1368.00", "1012.00", "1745.00"];
const PICTURES = { "1779.00": "one-column", "6299.61": "two-columns", "6247.60": "two-pages", "1368.00": "none", "pair-a": "pair" };
mkdirSync(folder, { recursive: true });

const browser = await chromium.launch();
const problems = [];
const seen = {};
let links = 0;

async function open() {
  const page = await browser.newPage({ viewport: { width: Number(width), height: 1000 } });
  await page.goto(url + "/change-analyst");
  await page.getByTestId("general-change").waitFor();
  return page;
}

const sideways = (page) => page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);

/** One question asked through the page: the columns of its notice, and every link of it opened. */
async function ask(page, question) {
  if (PREPARED.includes(question)) await page.getByLabel("Frage").selectOption(question);
  else {
    await page.getByTestId("picker-search").fill(question);
    await page.getByTestId("picker-search").press("Enter");
  }
  await page.getByTestId("ask").click();
  await page.locator('[data-testid="answer-phase"][data-phase="done"]').waitFor({ state: "attached" });
  await page.locator('[data-testid="list-check-phase"][data-phase="done"]').waitFor({ state: "attached" });
  const notice = page.getByTestId("list-notices");
  const columns = await notice.getByTestId("list-column").evaluateAll((all) => all.map((c) => c.dataset.column));
  if (await page.locator('[data-testid="evidence-answer"] [data-testid="list-notices"]').count()) problems.push(`${question}: the notice stands in the answer`);
  if ((await sideways(page)) > 0) problems.push(`${question}: the page scrolls sideways`);
  if (PICTURES[question]) {
    const target = (await notice.count()) ? notice : page.getByTestId("evidence-answer");
    await target.screenshot({ path: path.join(folder, `${PICTURES[question]}-${width}.png`) });
  }
  const buttons = notice.getByTestId("source");
  for (let i = 0; i < (await buttons.count()); i += 1) {
    const mode = await buttons.nth(i).getAttribute("data-mode");
    await buttons.nth(i).click();
    const viewer = page.getByTestId("viewer");
    await viewer.waitFor();
    const mark = viewer.locator(mode === "cells" ? 'tr[data-marked="true"]' : '[data-testid="viewer-mark"]');
    try {
      await mark.first().waitFor({ timeout: 20000 });
      links += 1;
    } catch {
      problems.push(`${question}: link ${i + 1} opens without a mark`);
    }
    await page.getByRole("button", { name: "Schliessen" }).click();
    await viewer.waitFor({ state: "detached" });
  }
  return columns;
}

const first = await open();
await first.getByTestId("picker").locator("..").screenshot({ path: path.join(folder, `general-closed-${width}.png`) });
const general = first.getByTestId("general-change");
await general.locator("summary").focus();
await first.keyboard.press("Enter");
if (!(await general.evaluate((d) => d.open))) problems.push("the general change does not open with the keyboard");
await general.screenshot({ path: path.join(folder, `general-open-${width}.png`) });
if ((await sideways(first)) > 0) problems.push("the page scrolls sideways with the general change open");
for (let i = 0; i < 3; i += 1) {
  await general.getByTestId("source").nth(i).click();
  await first.locator('[data-testid="viewer"] [data-testid="viewer-mark"]').first().waitFor({ timeout: 20000 });
  if (i === 1) await first.screenshot({ path: path.join(folder, `general-original-${width}.png`) });
  await first.getByRole("button", { name: "Schliessen" }).click();
  await first.getByTestId("viewer").waitFor({ state: "detached" });
  links += 1;
}
const codes = await first.locator('[data-testid="picker-list"] optgroup option').evaluateAll((o) => o.map((x) => x.value));
const questions = [...PREPARED, ...codes.filter((c) => !PREPARED.includes(c))];
await first.close();
await Promise.all(
  [0, 1, 2, 3].map(async (n) => {
    const page = await open();
    for (const question of questions.filter((_, i) => i % 4 === n)) seen[question] = await ask(page, question);
    await page.close();
  }),
);
await browser.close();

for (const question of questions) {
  const columns = wanted[question]?.unter_den_174 ? wanted[question].unterschiede.map((u) => u.spalte) : [];
  if (JSON.stringify([...seen[question]].sort()) !== JSON.stringify([...columns].sort())) problems.push(`${question}: ${seen[question]} instead of ${columns}`);
}
const noticed = questions.filter((q) => seen[q].length).sort();
const result = { questions: questions.length, with_a_notice: noticed.length, positions: noticed, links_opened_with_a_mark: links, problems };
writeFileSync(path.join(folder, `page-${width}.json`), JSON.stringify(result, null, 1) + "\n");
console.log(JSON.stringify(result));
process.exit(problems.length ? 1 : 0);
