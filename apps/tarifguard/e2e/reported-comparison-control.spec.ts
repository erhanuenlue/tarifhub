import { expect, type Page, test } from "@playwright/test";

import { expectComparisonOf, importAtRest, importOnThePage, latestImport } from "../e2e-live/reported-comparison";

/**
 * Control of the live 4700.00 journey's import step and of how it finds the comparison an import
 * reports (e2e-live/reported-comparison.ts), on the mocked console.
 *
 * An import that finds its comparison stored reports that one and builds none, so the import's
 * comparison need not be the newest the installation stores; a page opened afresh shows the
 * newest. The journey must then open the reported one itself, and must not do so where its page
 * started the import and followed it to its end: there the page has to show it unasked. Whether
 * the page started it the journey knows from what it did (it opens the page only when no import
 * runs, and starts the import itself or starts none), and an import that another starts beside it
 * fails the step. Every control makes the installation it needs: none depends on a test before it.
 */

const NEWER = "b".repeat(64); // a comparison stored after the one the import reports
const EDITION = { data: { edition: "2026-07-01" } };
const WAIT = 30_000; // the mocked import is over at the second ask

/** The same installation with one more comparison, stored later: listed first, as the store
 * orders them (newest first), with the content of ``like`` under its key. */
async function withNewerComparison(page: Page, like: string): Promise<void> {
  await page.route("**/api/analyst/comparisons", async (route) => {
    const response = await route.fetch();
    const list = await response.json();
    await route.fulfill({ response, json: [{ ...list[0], comparison_key: NEWER, created_at: "2026-12-07T00:00:00+00:00" }, ...list] });
  });
  await page.route("**/api/analyst/comparisons/" + NEWER, async (route) => {
    const response = await route.fetch({ url: route.request().url().replace(NEWER, like) });
    const view = await response.json();
    await route.fulfill({ response, json: { ...view, comparison: { ...view.comparison, comparison_key: NEWER } } });
  });
}

/** An installation that has the edition, with no import running: imported here where the mock is fresh. */
async function withTheEditionImported(page: Page): Promise<string> {
  if (!(await latestImport(page))) await page.request.post("/api/analyst/imports", EDITION);
  await importAtRest(page, WAIT);
  const stored = (await (await page.request.get("/api/analyst/comparisons")).json()) as { comparison_key: string }[];
  expect(stored.length).toBeGreaterThan(0);
  return stored[0].comparison_key;
}

test("control: a fresh page opens a newer comparison, and the journey opens the one the import reports", async ({ page }) => {
  const reported = await withTheEditionImported(page);
  expect(reported).not.toBe(NEWER);

  await withNewerComparison(page, reported);
  await page.goto("/change-analyst");
  const comparison = page.getByTestId("comparison");
  await expect(comparison.locator(`[title="${NEWER}"]`), "the fresh page does not open the newest comparison").toBeVisible();

  // where the page started the import it has to show the import's comparison unasked: the
  // journey selects nothing then, and a page that shows another one fails
  const job = { report: { comparison_key: reported } };
  await expect(expectComparisonOf(page, job, true)).rejects.toThrow(/does not show the comparison the import reports/);
  await expect(comparison.locator(`[title="${NEWER}"]`)).toBeVisible();

  // on a page that did not start the import, the journey opens the reported comparison
  expect(await expectComparisonOf(page, job, false)).toBe(reported);
  await expect(comparison.locator(`[title="${reported}"]`)).toBeVisible();
  await expect(page.getByLabel("Gespeicherter Vergleich")).toHaveValue(reported);
});

test("control: an import under way is waited for before the page opens: the page started none, and the journey opens that import's comparison itself", async ({ page }) => {
  // an import is started and reported as running, before any page is open
  const started = await (await page.request.post("/api/analyst/imports", EDITION)).json();
  expect(started.status).toBe("running");
  // what the page is told of imports, once it is open
  const told: string[] = [];
  page.on("response", async (response) => {
    if (/\/api\/analyst\/imports(\/latest)?$/.test(new URL(response.url()).pathname)) told.push((await response.json()).status);
  });

  const step = await importOnThePage(page, { timeout: WAIT });
  expect(step).toMatchObject({ startedHere: false, seconds: null, job: { job_id: started.job_id, status: "done" } });
  await expect(page.getByTestId("import-status")).toHaveText("erledigt");
  expect(told, "the page was told of the import when it was over, and never that it ran").toEqual(["done"]);

  // with a newer comparison stored, such a page opens that one, not the import's
  const reported = String(step.job.report?.comparison_key);
  await withNewerComparison(page, reported);
  await page.goto("/change-analyst");
  const comparison = page.getByTestId("comparison");
  await expect(comparison.locator(`[title="${NEWER}"]`)).toBeVisible();
  // a journey that waited for the page to show the import's comparison unasked would wait in vain
  await expect(expectComparisonOf(page, step.job, true)).rejects.toThrow(/does not show the comparison the import reports/);
  // the journey knows its page started none, and opens the reported comparison itself
  expect(await expectComparisonOf(page, step.job, step.startedHere)).toBe(reported);
  await expect(page.getByLabel("Gespeicherter Vergleich")).toHaveValue(reported);
});

test("control: a page that starts an import and follows it to its end shows that import's comparison unasked, although a newer one is stored", async ({ page }) => {
  await withNewerComparison(page, await withTheEditionImported(page));
  const comparison = page.getByTestId("comparison");
  const step = await importOnThePage(page, {
    timeout: WAIT,
    button: "import-again",
    // before its import the page shows the newest stored comparison, as every fresh page does
    beforeStart: () => expect(comparison.locator(`[title="${NEWER}"]`)).toBeVisible(),
  });
  expect(step.startedHere).toBe(true);
  await expect(page.getByTestId("import-status")).toHaveText("erledigt");
  await expect(page.getByTestId("edition-2026-07-01")).toContainText("importiert ·");
  const reported = String(step.job.report?.comparison_key);
  expect(reported).not.toBe(NEWER);

  // nothing is selected for the page: it left the newest comparison for the import's by itself
  expect(await expectComparisonOf(page, step.job, step.startedHere)).toBe(reported);
  await expect(comparison.locator(`[title="${NEWER}"]`)).toHaveCount(0);
  await expect(page.getByLabel("Gespeicherter Vergleich")).toHaveValue(reported);
});

test("control: an import that another starts beside the page's own fails the journey's import step: the page then follows the other one", async ({ page }) => {
  await withTheEditionImported(page);
  // once the page has started its import, another is started, before the page asks how its own goes
  let started = false;
  let other: { job_id: string } | null = null;
  page.on("request", (request) => {
    if (request.method() === "POST" && new URL(request.url()).pathname === "/api/analyst/imports") started = true;
  });
  await page.route("**/api/analyst/imports/latest", async (route) => {
    if (started && !other) other = await (await page.request.post("/api/analyst/imports", EDITION)).json();
    await route.continue();
  });

  await expect(importOnThePage(page, { timeout: WAIT, button: "import-again" })).rejects.toThrow(/another import ran beside this journey, so which comparison the page must show cannot be told/);
  // the page did follow the other import to its end, and shows it
  expect(other).not.toBeNull();
  await expect(page.getByTestId("import-job").locator(".chip-version")).toHaveText(other!.job_id);
});

test("control: an import that another starts while the page opens fails the journey's import step too, where the page starts none", async ({ page }) => {
  await withTheEditionImported(page);
  // the installation is at rest when the journey asks, and another import starts as the page opens
  let other: { job_id: string } | null = null;
  await page.route("**/api/analyst/imports/latest", async (route) => {
    if (!other) other = await (await page.request.post("/api/analyst/imports", EDITION)).json();
    await route.continue();
  });

  await expect(importOnThePage(page, { timeout: WAIT })).rejects.toThrow(/another import ran beside this journey, so which comparison the page must show cannot be told/);
  expect(other).not.toBeNull();
  await expect(page.getByTestId("import-job").locator(".chip-version")).toHaveText(other!.job_id);
});
