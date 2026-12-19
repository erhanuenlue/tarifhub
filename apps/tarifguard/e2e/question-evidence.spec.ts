import { readFileSync } from "node:fs";
import path from "node:path";

import { expect, type Locator, type Page, test } from "@playwright/test";

import { AMENDMENT_SHA256, openPair } from "./demo-gate";

/**
 * The deterministic evidence of pair B's question (1012.00 + 1745.00) through the console's own
 * viewer: each position's remark before and after with its row in the amendment (pages 5 and 19),
 * the commentary's sentences on page 3, and the in-force sentence of section 2.2 on page 4, marked
 * at y 64.4 (the occurrence the brief counted), never at the equal sentence of 2.3 (y 307.5). The
 * briefs, pair B's LIVE run and every page view are the real API's (tests/fixtures/analyst-demo.json,
 * build_console_fixture.py demo); the drawer of a single position and pair A stay as they were.
 */
const MOCK_API = `http://127.0.0.1:${process.env.PLAYWRIGHT_MOCK_ANALYST_PORT ?? 8798}`;
const DEMO = JSON.parse(readFileSync(path.join(process.cwd(), "tests/fixtures/analyst-demo.json"), "utf8"));
const COMMENTARY_SHA256 = "fe1856df9f7d0023aac52e13dc61a0055a7105b4810f18cc8822366625af5105";
const SENTENCE = "Diese Änderungen treten per 1. Juli 2026 in Kraft.";

test.afterEach(async ({ request }) => {
  await request.put(`${MOCK_API}/api/v1/mock/agent-case`, { data: { case: null } });
});

async function drawer(page: Page, codes: string[], run: string | null) {
  const res = await page.request.put(`${MOCK_API}/api/v1/mock/agent-case`, { data: { case: run } });
  expect(res.ok()).toBe(true);
  await page.goto("/change-analyst/vergleichsarm");
  const start = page.getByTestId("import-start");
  await expect(start.or(page.getByTestId("comparison")).first()).toBeVisible(); // alone, or after another spec
  if (await start.isVisible()) await start.click();
  await expect(page.getByTestId("import-status")).toHaveText("erledigt", { timeout: 15_000 });
  await openPair(page, codes);
}

/** Opens one place and returns what the viewer asked for and the tops of its marks, in points. */
async function opened(page: Page, button: Locator, sha: string, pageNumber: number) {
  const pathname = `/api/analyst/sources/${sha}/pages/${pageNumber}`;
  const viewed = page.waitForResponse((r) => new URL(r.url()).pathname === pathname);
  await button.click();
  const response = await viewed;
  const view = await response.json();
  const viewer = page.getByTestId("viewer");
  await expect(viewer.getByTestId("viewer-page")).toHaveText(new RegExp(`^Seite ${pageNumber} von \\d+$`));
  await expect(viewer.getByTestId("viewer-mark").first()).toBeVisible();
  await expect(viewer.getByTestId("viewer-not-found")).toHaveCount(0);
  const tops = await viewer.getByTestId("viewer-mark").evaluateAll((all) => all.map((m) => parseFloat((m as HTMLElement).style.top)));
  const lines = [...new Set(tops.map((top) => Math.round((top / 100) * view.height * 10) / 10))].sort((a, b) => a - b);
  await viewer.getByRole("button", { name: "Schliessen" }).click();
  await expect(viewer).toHaveCount(0);
  const asked = new URL(response.url()).searchParams;
  return { mode: asked.get("mode"), find: asked.getAll("find"), occurrence: asked.get("occurrence"), lines };
}

test("pair B shows each position's remark, the commentary and the in-force sentence, each opening its own place", async ({ page }) => {
  await drawer(page, ["1012.00", "1745.00"], "demo_live_1012.00_1745.00");
  const block = page.getByTestId("question-evidence");
  await expect(block).toBeVisible();
  await expect(block.locator(".ai-content")).toHaveCount(0);
  for (const [code, pageNumber, points] of [["1012.00", 5, "15.4"], ["1745.00", 19, "6.5"]] as const) {
    const own = block.getByTestId("question-evidence-" + code);
    await expect(own.getByTestId("remark-before")).toContainText("SVTM");
    await expect(own.getByTestId("remark-before")).toContainText("gültig ab 01.02.2022");
    await expect(own.getByTestId("remark-after")).toContainText("gültig ab 01.02.2026");
    await expect(own.getByTestId("remark-date")).toHaveText(
      "«gültig ab 01.02.2026» in der Bemerkung: Version des Referenzdokuments, nicht der Beginn der Gültigkeit der Position",
    );
    const row = await opened(page, own.getByTestId("open-official_amendment-2026-07-01-p" + pageNumber), AMENDMENT_SHA256, pageNumber);
    expect([row.mode, row.find]).toEqual(["row", [code, points]]);
    // the commentary's heading and sentence of 2.2, on page 3, each marked on its own lines: the
    // sentence from «Emp-» (y 701.0) on, never the introduction's «Empfehlungen» / «der» (143.4, 156.3)
    const said = own.getByTestId("open-commentary-2026-07-01-p3");
    await expect(said).toHaveCount(2);
    const marked = [[667.9, 680.6], [701, 714.1, 727, 740, 753.2]];
    for (const k of [0, 1]) {
      const place = await opened(page, said.nth(k), COMMENTARY_SHA256, 3);
      expect([place.mode, place.occurrence, place.lines]).toEqual(["text", "0", marked[k]]);
    }
    // the in-force sentence of 2.2 at the occurrence the brief counted: y 64.4, never 2.3's 307.5
    const line = own.getByTestId("in-force-line");
    await expect(line.getByTestId("in-force-section")).toHaveText(
      "Abschnitt 2.2 «Positionen betreffend Immunhämatologie 1012.00, 1013.00, 1281.10, 1288.00, 1653.00, 1744.00, 1745.00: Aktualisierung des Referenzdokumentes»",
    );
    await expect(line.getByTestId("in-force-text")).toHaveText(SENTENCE);
    const inForce = await opened(page, line.getByTestId("open-in_force-2026-07-01-p4"), COMMENTARY_SHA256, 4);
    expect([inForce.mode, inForce.find, inForce.occurrence, inForce.lines]).toEqual(["text", [SENTENCE], "0", [64.4]]);
  }
  await block.screenshot({ path: test.info().outputPath("question-evidence-pair-b.png") });
  // the recorded LIVE answer released nothing: the evidence stays, the official lines point to it
  await page.getByTestId("agent-start").click();
  const run = page.getByTestId("agent-run");
  await expect(run).toBeVisible();
  await expect(run.getByTestId("agent-claim")).toHaveCount(0);
  await expect(run.getByTestId("official-line-1745.00")).toContainText("Wortlaut vorher und nachher oben unter «Belege der Frage»");
  await expect(block).toBeVisible();
});

test("the drawer of a single position shows no question evidence", async ({ page }) => {
  await drawer(page, ["1012.00"], null);
  await expect(page.getByTestId("position-1012.00")).toBeVisible();
  await expect(page.getByTestId("question-evidence")).toHaveCount(0);
});

test("pair A shows no question evidence and its official lines as before", async ({ page }) => {
  await drawer(page, ["4700.00", "1368.00"], "demo_live_4700.00_1368.00");
  await expect(page.getByTestId("question-evidence")).toHaveCount(0);
  await page.getByTestId("agent-start").click();
  const run = page.getByTestId("agent-run");
  await expect(run).toBeVisible();
  const released = (DEMO.runs["live_4700.00_1368.00"].response.answer?.claims ?? []).length;
  await expect(run.getByTestId("agent-claim")).toHaveCount(released);
  await expect(run.getByTestId("official-line-4700.00")).toHaveText(/^Position 4700\.00,Taxpunkte 21\.6 → 16\.6, gültig ab 1\. Juli 2026Änderungsdokument S\. 25 öffnen$/);
  await expect(run.getByTestId("official-line-1368.00")).toHaveText(/^Position 1368\.00,Taxpunkte 59\.4 → 64\.4, gültig ab 1\. Juli 2026Änderungsdokument S\. 11 öffnen$/);
});
