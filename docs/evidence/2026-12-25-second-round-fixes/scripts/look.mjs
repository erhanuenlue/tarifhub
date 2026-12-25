/**
 * The built product page against the real API and originals: the seven positions of the ticket at a desktop's and a phone's width.
 *
 *   cd apps/tarifguard && node ../../docs/evidence/2026-12-25-second-round-fixes/scripts/look.mjs <url> <folder for screenshots> <1440|390>
 *
 * Per position: which quotes of sheet 48b stand (told from erwartet-48b.json and not from the page), the descriptions of section 2.3
 * in the order of the original, each new quote's links opened with their mark, no warning, nothing scrolls sideways.
 */
import { mkdirSync, readFileSync } from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";
import { fileURLToPath } from "node:url";

const { chromium, expect } = createRequire(path.join(process.cwd(), "package.json"))("@playwright/test");
const [url, out, width] = process.argv.slice(2);
const read = (name) => JSON.parse(readFileSync(path.join(path.dirname(fileURLToPath(import.meta.url)), "..", name), "utf8"));
const { positions: wanted } = read("erwartet-48b.json");
const sentence = Object.fromEntries(read("fragen-48b.json").questions.map((q) => [q.id, q.satz[0]]));
const POSITIONS = ["6500.56", "6500.53", "6299.61", "1374.00", "4707.10", "1779.00", "6107.35"];
const FIVE = ["Die aktualisierten Abschnitte", "Neu sind unter anderem", "Patienten und Patientinnen", "Auch der Umgang mit Varianten", "In der AL wird die Referenzierung"];

mkdirSync(out, { recursive: true });
const browser = await chromium.launch();
await Promise.all(POSITIONS.map(async (position) => {
  const page = await browser.newPage({ viewport: { width: Number(width), height: 900 } });
  await page.goto(url + "/change-analyst");
  await page.getByTestId("picker-list").waitFor();
  await page.getByTestId("picker-search").fill(position);
  await page.getByTestId("picker-search").press("Enter");
  await page.getByTestId("ask").click();
  await page.locator('[data-testid="evidence-answer"][data-revision="2"]').waitFor();
  await page.locator('[data-testid="answer-phase"][data-phase="done"]').waitFor({ state: "attached" });
  const cards = page.locator('[data-testid="card"][data-kind="commentary"]');
  const quote = (text) => cards.filter({ has: page.getByTestId("commentary-text").getByText(text, { exact: true }) });
  await expect(page.locator('[data-code="approval_void"]')).toHaveCount(0);
  for (const no of ["Q3", "Q4", "Q6", "Q7", "Q8", "Q9", "Q10", "Q11", "Q14", "Q15", "Q17"]) await expect(page.getByText(sentence[no])).toHaveCount(0);
  for (const yes of ["Q1", "Q2"]) await expect(quote(sentence[yes])).toHaveCount(position in wanted && wanted[position].added.some((c) => c.questions[0] === yes) ? 1 : 0);
  const described = await page.locator('[data-role="beschreibung"] [data-testid="commentary-text"]').allInnerTexts();
  if (position === "6500.56" || position === "6299.61") expect(FIVE.map((begin, i) => described[i].startsWith(begin))).toEqual([true, true, true, true, true]);
  let opened = 0;
  for (const card of wanted[position]?.added ?? []) {
    const one = quote(card.sentences.join(" "));
    await expect(one).toHaveCount(1);
    await expect(one.getByTestId("commentary-heading")).toHaveText(card.heading);
    const links = one.locator(':scope > [data-testid="sources"]').getByTestId("source");
    await expect(links).toHaveCount(card.sentences.length);
    if (card.sentences.length === 2) await expect(links.nth(1)).toHaveText(/, S\. 5, mit Fussnote 3$/);
    await one.scrollIntoViewIfNeeded();
    await one.screenshot({ path: path.join(out, `${position}-${width}-${card.questions[0]}.png`) });
    for (let i = 0; i < card.sentences.length; i += 1) {
      await links.nth(i).click();
      const viewer = page.getByTestId("viewer");
      await expect(viewer.getByTestId("viewer-mark").first()).toBeVisible();
      await page.waitForFunction(() => [...document.querySelectorAll('[data-testid="viewer"] img')].every((x) => x.complete && x.naturalWidth));
      await viewer.getByTestId("viewer-mark").last().scrollIntoViewIfNeeded(); // the viewer opens a page at its top
      await expect(viewer.getByTestId("viewer-mark").first()).toBeInViewport();
      await page.screenshot({ path: path.join(out, `${position}-${width}-${card.questions[0]}-original-${i + 1}.png`) });
      await page.getByRole("button", { name: "Schliessen" }).click();
      opened += 1;
    }
  }
  const sideways = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  expect(sideways).toBeLessThanOrEqual(0);
  await page.getByTestId("evidence-answer").screenshot({ path: path.join(out, `${position}-${width}.png`) });
  console.log(`${position} at ${width}: ${described.length} descriptions, ${opened} places opened with their mark`);
  await page.close();
}));
await browser.close();
