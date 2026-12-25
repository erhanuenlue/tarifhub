/**
 * The built page: numbers typed into the search field, and the reading notes below the answers. Every link opens its original with
 * a mark, and pictures of each state are written.
 *
 *   cd apps/tarifguard && node ../../docs/evidence/2026-12-25-position-lookup/scripts/look.mjs <url> <folder> [width]
 *
 * It looks up the six inputs and every unchanged position with a notice (results.json), asks all 14 positions with a note and
 * both pairs, and repeats one of each with a request that fails. It writes <folder>/page-<width>.json and exits 1 at any deviation.
 * That the other 160 answers have no note is recorded with the page's whole text, not here.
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
const NOTICES = JSON.parse(readFileSync(path.join(here, "../results.json"), "utf8")).unchanged_with_a_notice.positions;
const DATES = "vom 1. Januar 2026 und vom 1. Juli 2026";
const SAYS = {
  "1021.00": `1021.00 Albumin: keine Änderung zwischen den Fassungen ${DATES}. Der Tarif beträgt in beiden 2.3 Taxpunkte.`,
  "3451.00": `3451.00 Mycobacterium tuberculosis-Komplex: keine Änderung zwischen den Fassungen ${DATES}. Der Tarif beträgt in beiden 42.3 Taxpunkte.`,
  "1999.00": "1999.00 steht in keiner der beiden Fassungen der Analysenliste (1. Januar 2026 und 1. Juli 2026). Bitte prüfe die Nummer.",
};
const TEN = ["1006.00", "1245.00", "1314.00", "1374.00", "1446.10", "1718.10", "1727.10", "1749.00", "3333.00", "3396.00"];
const NOTES = {
  ...Object.fromEntries(TEN.map((p) => [p, ["vorschlag", "monitoring"]])),
  "4700.00": ["monitoring"], "4707.10": ["monitoring"], "4707.20": ["monitoring"], "6500.56": ["fehler"],
  "pair-a": ["monitoring"], "pair-b": [], "6500.53": [], "1779.00": [],
};
const PICTURES = ["1374.00", "4707.20", "6500.56", "pair-a"];
mkdirSync(folder, { recursive: true });
const browser = await chromium.launch();
const problems = [];
let links = 0;
const expect = (what, found, wanted) => {
  if (JSON.stringify(found) !== JSON.stringify(wanted)) problems.push(`${what}: ${JSON.stringify(found)} instead of ${JSON.stringify(wanted)}`);
};

async function open() {
  const page = await browser.newPage({ viewport: { width: Number(width), height: 1000 } });
  await page.goto(url + "/change-analyst");
  await page.getByTestId("general-change").waitFor();
  return page;
}
// after the links: a picture of a part taller than the window leaves the page scrolled past its end, and the next click would slip
const picture = (target, name) => target.screenshot({ path: path.join(folder, `${name}-${width}.png`) });
async function sound(page, what) {
  expect(`${what}: scrolls sideways by`, await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth), 0);
}

/** Every link of the part opened: the viewer marks the place, and the page's mark is where the reader looks. */
async function openAll(page, part, what) {
  const buttons = part.getByTestId("source");
  for (let i = 0; i < (await buttons.count()); i += 1) {
    const mode = await buttons.nth(i).getAttribute("data-mode");
    await buttons.nth(i).click();
    const viewer = page.getByTestId("viewer");
    await viewer.waitFor();
    try {
      await viewer.locator(mode === "cells" ? 'tr[data-marked="true"]' : '[data-testid="viewer-mark"]').first().waitFor({ timeout: 20000 });
      links += 1;
      if (["1021.00", "1374.00"].includes(what) && i === 1) await picture(page, `original-${what}`);
    } catch {
      problems.push(`${what}: link ${i + 1} opens without a mark`);
    }
    await page.getByRole("button", { name: "Schliessen" }).click();
    await viewer.waitFor({ state: "detached" });
  }
}

async function type(page, number) {
  await page.getByTestId("picker-search").fill(number);
  const status = page.getByTestId("list-status");
  if (await status.count()) await page.locator('[data-testid="list-status"]:not([data-state="open"])').waitFor({ state: "attached" });
  return status;
}

async function lookUps() {
  const page = await open();
  for (const [number, says] of Object.entries(SAYS)) {
    const status = await type(page, number);
    expect(number, await status.getByRole("status").innerText(), says);
    expect(`${number}: links`, await status.getByTestId("sources").first().getByTestId("source").count().catch(() => 0), says.includes("keine Änderung") ? 4 : 0);
    expect(`${number}: the notice`, await status.getByTestId("list-notices").count(), number === "3451.00" ? 1 : 0);
    expect(`${number}: stands below the count`, await page.getByTestId("picker-count").evaluate((c) => c.nextElementSibling?.getAttribute("data-testid")), "list-status");
    await sound(page, number);
    await openAll(page, status, number);
    await picture(page.getByTestId("picker"), `number-${number}`);
  }
  for (const [number, seen] of [["6299.50", "picker-note"], ["4700.00", "picker-list"], ["1779.00", "picker-list"], ["1021", "picker-empty"]]) {
    const status = await type(page, number);
    expect(`${number}: no text of its own`, await status.count(), 0);
    expect(`${number}: ${seen}`, await page.getByTestId(seen).isVisible(), true);
    await picture(page.getByTestId("picker"), `number-${number}`);
  }
  const notices = [];
  for (const number of NOTICES) {
    const status = await type(page, number);
    if ((await status.getAttribute("data-state")) === "unverändert" && (await status.getByTestId("list-notices").count()) === 1) notices.push(number);
    await sound(page, number);
  }
  expect("the unchanged positions with a notice", notices, NOTICES);
  await page.route(/\/list-check\?position=/, (route) => route.abort());
  const failed = await type(page, "1000.00");
  expect("a look-up that fails says nothing", await failed.innerText(), "");
  await picture(page.getByTestId("picker"), "number-failed");
  await page.close();
}

async function ask(page, question) {
  if (question.startsWith("pair-") || question === "4700.00") await page.getByLabel("Frage").selectOption(question);
  else {
    await page.getByTestId("picker-search").fill(question);
    await page.getByTestId("picker-search").press("Enter");
  }
  await page.getByTestId("ask").click();
  await page.locator('[data-testid="answer-phase"][data-phase="done"]').waitFor({ state: "attached" });
  for (const phase of ["reading-notes-phase", "list-check-phase"]) await page.locator(`[data-testid="${phase}"][data-phase="done"]`).waitFor({ state: "attached" });
}

async function notes(questions) {
  const page = await open();
  for (const question of questions) {
    await ask(page, question);
    const section = page.getByTestId("reading-notes");
    expect(`${question}: notes`, await section.getByTestId("reading-note").evaluateAll((all) => all.map((n) => n.dataset.note)), NOTES[question]);
    expect(`${question}: a note stands in the answer`, await page.locator('[data-testid="evidence-answer"] [data-testid="reading-notes"]').count(), 0);
    if (await section.count()) {
      expect(`${question}: stands right below the answer`, await page.getByTestId("evidence-answer").evaluate((a) => a.nextElementSibling?.getAttribute("data-testid")), "reading-notes");
      await openAll(page, section, question);
      if (PICTURES.includes(question)) await picture(section, `notes-${question}`);
    }
    await sound(page, question);
  }
  await page.close();
}

async function failing() {
  const page = await open();
  await ask(page, "1374.00");
  const text = () => page.getByTestId("evidence-answer").evaluate((a) => a.innerText.replaceAll(a.getAttribute("data-answer-id"), "<ID>"));
  const before = await text();
  await page.route(/\/reading-notes\?/, (route) => route.fulfill({ status: 503, json: {} }));
  await ask(page, "1374.00");
  expect("a request for the notes that fails: notes", await page.getByTestId("reading-notes").count(), 0);
  expect("a request for the notes that fails: the answer is as before", (await text()) === before, true);
  await picture(page.getByTestId("evidence-answer"), "notes-failed");
  await page.close();
}

const asked = Object.keys(NOTES);
await Promise.all([lookUps(), failing(), ...[0, 1, 2].map((n) => notes(asked.filter((_, i) => i % 3 === n)))]);
await browser.close();
const result = { width: Number(width), looked_up: 7 + NOTICES.length, answers: asked.length, links_opened_with_a_mark: links, problems };
writeFileSync(path.join(folder, `page-${width}.json`), JSON.stringify(result, null, 1) + "\n");
console.log(JSON.stringify(result));
process.exit(problems.length ? 1 : 0);
