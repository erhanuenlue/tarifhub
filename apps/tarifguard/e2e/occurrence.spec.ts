import { readFileSync } from "node:fs";
import path from "node:path";

import { expect, type Page, test } from "@playwright/test";

/**
 * F05 of the review of 352d7ce, through the console's own viewer: page 4 of the July 2026
 * commentary prints «Diese Änderungen treten per 1. Juli 2026 in Kraft.» in section 2.2 (y 64.4) and
 * again in 2.3 (y 307.5). The stored briefs of 1012.00 (2.2) and 6203.56 (2.3) and the page views
 * are the real API's (tests/fixtures/analyst-occurrence.json, written by
 * tools/commentary_rag/build_console_fixture.py pages); the mock API serves them as captured.
 */
const MOCK_API = `http://127.0.0.1:${Number(process.env.PLAYWRIGHT_MOCK_ANALYST_PORT ?? 8798)}`;
const OCCURRENCE = JSON.parse(readFileSync(path.join(process.cwd(), "tests/fixtures/analyst-occurrence.json"), "utf8"));
const HEIGHT = OCCURRENCE.pages[0].view.height as number;
const SENTENCE = "Diese Änderungen treten per 1. Juli 2026 in Kraft.";

async function openPosition(page: Page, code: string) {
  const res = await page.request.put(`${MOCK_API}/api/v1/mock/agent-case`, { data: { case: null } });
  expect(res.ok()).toBe(true);
  await page.goto("/change-analyst/vergleichsarm");
  const start = page.getByTestId("import-start");
  await expect(start.or(page.getByTestId("comparison")).first()).toBeVisible(); // alone, or after another spec
  if (await start.isVisible()) await start.click();
  await expect(page.getByTestId("import-status")).toHaveText("erledigt", { timeout: 15_000 });
  const comparison = page.getByTestId("comparison");
  await comparison.getByLabel("Position suchen").fill(code);
  await comparison.getByTestId("row-" + code).click();
  const card = page.getByTestId("position-" + code);
  await expect(card).toBeVisible();
  return card;
}

/** The top of each drawn mark, in the points of the page (the viewer draws them in per cent). */
async function markedLines(page: Page): Promise<number[]> {
  const marks = page.getByTestId("viewer").getByTestId("viewer-mark");
  const tops = await marks.evaluateAll((all) => all.map((m) => parseFloat((m as HTMLElement).style.top)));
  return [...new Set(tops.map((top) => Math.round((top / 100) * HEIGHT * 10) / 10))].sort((a, b) => a - b);
}

async function openInForce(page: Page, code: string) {
  const card = await openPosition(page, code);
  await card.getByTestId("open-in_force-2026-07-01-p4").click();
  const viewer = page.getByTestId("viewer");
  await expect(viewer.getByTestId("viewer-page")).toHaveText(/^Seite 4 von \d+$/);
  await expect(viewer.getByTestId("viewer-image")).toBeVisible();
  return viewer;
}

test("1012.00 marks the in-force sentence of 2.2 at y 64.4, not the equal one of 2.3", async ({ page }) => {
  const viewer = await openInForce(page, "1012.00");
  await expect(viewer.getByTestId("viewer-mark")).toHaveCount(SENTENCE.split(" ").length);
  await expect(viewer.getByTestId("viewer-not-found")).toHaveCount(0);
  expect(await markedLines(page)).toEqual([64.4]);
});

test("6203.56 marks the in-force sentence of 2.3 alone, at y 307.5 and its next line", async ({ page }) => {
  const viewer = await openInForce(page, "6203.56");
  await expect(viewer.getByTestId("viewer-mark")).toHaveCount(SENTENCE.split(" ").length);
  await expect(viewer.getByTestId("viewer-not-found")).toHaveCount(0);
  const lines = await markedLines(page);
  expect(lines[0]).toBe(307.5);
  expect(lines).not.toContain(64.4);
  await page.screenshot({ path: test.info().outputPath("occurrence-6203.56-p4.png") });
});

test("an occurrence the page does not hold shows the warning and no mark", async ({ page }) => {
  // the stored brief of 6203.56 as the API sends it, with one occurrence more than page 4 holds
  await page.route("**/api/analyst/comparisons/*/positions/6203.56", async (route) => {
    const res = await route.fetch();
    const body = await res.json();
    for (const a of body.anchors) if (a.claim === "in_force" && a.text === SENTENCE) a.occurrence = 2;
    for (const e of body.item.in_force) if (e.text === SENTENCE) e.occurrence = 2;
    await route.fulfill({ response: res, json: body });
  });
  const viewer = await openInForce(page, "6203.56");
  await expect(viewer.getByTestId("viewer-not-found")).toBeVisible();
  await expect(viewer.getByTestId("viewer-not-found")).toContainText("ohne Markierung");
  await expect(viewer.getByTestId("viewer-mark")).toHaveCount(0);
});
