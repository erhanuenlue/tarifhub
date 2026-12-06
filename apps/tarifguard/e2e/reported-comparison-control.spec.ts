import { expect, type Page, test } from "@playwright/test";

import { expectComparisonOf, watchImports } from "../e2e-live/reported-comparison";

/**
 * Control of how the live 4700.00 journey finds the comparison an import reports
 * (e2e-live/reported-comparison.ts), on the mocked console. An import that finds its comparison
 * stored reports that one and builds none, so the import's comparison need not be the newest the
 * installation stores; a page opened afresh shows the newest. The journey must then open the
 * reported one itself, and must not do so where the page saw the import finish: there the page
 * has to show it unasked. Whether the page saw it is what the page itself was told of the import,
 * never what was reported before the page opened.
 */

const NEWER = "b".repeat(64); // a comparison stored after the one the import reports

/** The same installation with one more comparison, stored later: listed first, as the store
 * orders them (newest first), with the content of ``reported`` under its key. */
async function withNewerComparison(page: Page, reported: string): Promise<void> {
  await page.route("**/api/analyst/comparisons", async (route) => {
    const response = await route.fetch();
    const list = await response.json();
    await route.fulfill({ response, json: [{ ...list[0], comparison_key: NEWER, created_at: "2026-12-07T00:00:00+00:00" }, ...list] });
  });
  await page.route("**/api/analyst/comparisons/" + NEWER, async (route) => {
    const response = await route.fetch({ url: route.request().url().replace(NEWER, reported) });
    const view = await response.json();
    await route.fulfill({ response, json: { ...view, comparison: { ...view.comparison, comparison_key: NEWER } } });
  });
}

test("control: a fresh page opens a newer comparison, and the journey opens the one the import reports", async ({ page }) => {
  await page.goto("/change-analyst");
  await expect(page.getByTestId("edition-2026-07-01")).toBeVisible();
  if (await page.getByTestId("import-start").isVisible()) await page.getByTestId("import-start").click();
  await expect(page.getByTestId("import-status")).toHaveText("erledigt", { timeout: 15_000 });
  const stored = (await (await page.request.get("/api/analyst/comparisons")).json()) as { comparison_key: string }[];
  const reported = stored[0].comparison_key;
  expect(reported).not.toBe(NEWER);

  await withNewerComparison(page, reported);
  await page.goto("/change-analyst");
  const comparison = page.getByTestId("comparison");
  await expect(comparison.locator(`[title="${NEWER}"]`), "the fresh page does not open the newest comparison").toBeVisible();

  // where the page saw the import finish it has to show the import's comparison unasked: the
  // journey selects nothing then, and a page that shows another one fails
  const job = { report: { comparison_key: reported } };
  await expect(expectComparisonOf(page, job, true)).rejects.toThrow(/does not show the comparison the import reports/);
  await expect(comparison.locator(`[title="${NEWER}"]`)).toBeVisible();

  // on a page that did not see the import finish, the journey opens the reported comparison
  expect(await expectComparisonOf(page, job, false)).toBe(reported);
  await expect(comparison.locator(`[title="${reported}"]`)).toBeVisible();
  await expect(page.getByLabel("Gespeicherter Vergleich")).toHaveValue(reported);
});

test("control: an import that is over when the page first asks was not witnessed by the page, although it was reported running before the page opened", async ({ page }) => {
  // an import is started and reported as running, before any page is open
  const started = await (await page.request.post("/api/analyst/imports", { data: { edition: "2026-07-01" } })).json();
  expect(started.status).toBe("running");
  const before = await (await page.request.get("/api/analyst/imports/latest")).json();
  expect([before.job_id, before.status]).toEqual([started.job_id, "running"]);

  // it is over when the page first asks: the page shows it as done and was never told it ran
  const seen = watchImports(page);
  await page.goto("/change-analyst");
  await expect(page.getByTestId("import-status")).toHaveText("erledigt");
  const job = await (await page.request.get("/api/analyst/imports/latest")).json();
  expect([job.job_id, job.status]).toEqual([started.job_id, "done"]);
  expect(await seen.sawRunning(job.job_id)).toBe(false);

  // with a newer comparison stored, such a page opens that one, not the import's
  await withNewerComparison(page, job.report.comparison_key);
  await page.goto("/change-analyst");
  const comparison = page.getByTestId("comparison");
  await expect(comparison.locator(`[title="${NEWER}"]`)).toBeVisible();
  expect(await seen.sawRunning(job.job_id)).toBe(false);

  // judged by the report from before the page opened, the journey waits for the page to show
  // the import's comparison unasked, which this page never does
  await expect(expectComparisonOf(page, job, before.status === "running")).rejects.toThrow(/does not show the comparison the import reports/);
  // judged by what the page was told, it opens the reported comparison itself
  expect(await expectComparisonOf(page, job, await seen.sawRunning(job.job_id))).toBe(job.report.comparison_key);
  await expect(page.getByLabel("Gespeicherter Vergleich")).toHaveValue(job.report.comparison_key);
});

test("control: a page that starts an import and sees it end has witnessed it", async ({ page }) => {
  const seen = watchImports(page);
  await page.goto("/change-analyst");
  await expect(page.getByTestId("edition-2026-07-01")).toContainText("importiert");
  await page.getByTestId("import-again").click();
  await expect(page.getByTestId("import-status")).toHaveText("läuft");
  await expect(page.getByTestId("import-status")).toHaveText("erledigt", { timeout: 15_000 });
  const job = await (await page.request.get("/api/analyst/imports/latest")).json();
  expect(await seen.sawRunning(job.job_id)).toBe(true);
  // and it shows the import's comparison unasked
  expect(await expectComparisonOf(page, job, await seen.sawRunning(job.job_id))).toBe(job.report.comparison_key);
});
