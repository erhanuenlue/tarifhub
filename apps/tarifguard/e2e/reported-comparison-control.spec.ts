import { expect, test } from "@playwright/test";

import { expectComparisonOf } from "../e2e-live/reported-comparison";

/**
 * Control of how the live 4700.00 journey finds the comparison an import reports
 * (e2e-live/reported-comparison.ts), on the mocked console. An import that finds its comparison
 * stored reports that one and builds none, so the import's comparison need not be the newest the
 * installation stores; a page opened afresh shows the newest. The journey must then open the
 * reported one itself, and must not do so where the page saw the import finish: there the page
 * has to show it unasked.
 */

const NEWER = "b".repeat(64); // a comparison stored after the one the import reports

test("control: a fresh page opens a newer comparison, and the journey opens the one the import reports", async ({ page }) => {
  await page.goto("/change-analyst");
  await expect(page.getByTestId("edition-2026-07-01")).toBeVisible();
  if (await page.getByTestId("import-start").isVisible()) await page.getByTestId("import-start").click();
  await expect(page.getByTestId("import-status")).toHaveText("erledigt", { timeout: 15_000 });
  const stored = (await (await page.request.get("/api/analyst/comparisons")).json()) as { comparison_key: string }[];
  const reported = stored[0].comparison_key;
  expect(reported).not.toBe(NEWER);

  // the same installation with one more comparison, stored later: listed first, as the store
  // orders them (newest first), with the reported comparison's own content under its key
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
