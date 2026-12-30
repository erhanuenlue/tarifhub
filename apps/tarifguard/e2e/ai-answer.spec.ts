import { expect, test } from "@playwright/test";

import { approvals, faults, imported, openPage } from "./ai-live";

/** /change-analyst, the step «Antwort»: why something changed stands there in the approved words of the BAG, whole, with its page. */
const WHY = [
  ["1012.00 und 1745.00", 1, ["So beschreibt der Kommentar die Änderung", "Inkrafttreten"], [3, 4]],
  ["4700.00", 2, ["Grund der Änderung", "Vorgeschichte laut Kommentar, kein aktueller Entscheid", "Grund der Änderung", "Inkrafttreten"], [4, 4, 4, 4, 4, 5, 5]],
  ["1012.00", 4, ["So beschreibt der Kommentar die Änderung", "Inkrafttreten"], [3, 4]],
  ["1745.00", 5, ["So beschreibt der Kommentar die Änderung", "Inkrafttreten"], [3, 4]],
] as const;

test.beforeEach(async ({ page }) => {
  await imported();
  await approvals("real");
  await page.setViewportSize({ width: 1280, height: 720 });
  await openPage(page);
});
test.afterEach(async () => {
  await approvals(null);
});

for (const [name, at, headings, pages] of WHY)
  test(`${name}: why it changed stands on the answer, and every sentence opens its page`, async ({ page }) => {
    await page.getByTestId("chooser").click();
    await page.getByRole("option").nth(at).click();
    await page.getByTestId("ask").click();
    const stage = page.getByTestId("stage-antwort");
    await expect(stage.getByRole("heading", { level: 3 })).toHaveText([...headings]);
    const places = stage.getByTestId("answer-place");
    await expect(places).toHaveText(pages.map((n) => `Kommentar des BAG, Seite ${n}`));
    expect(await faults(page)).toEqual([]);
    // the first explaining sentence can be read without a scroll, even below the mock's own notice
    const first = await stage.getByTestId("answer-sentence").first().boundingBox();
    expect(first!.y + first!.height).toBeLessThanOrEqual(720);
    for (const [i, n] of pages.entries()) {
      await places.nth(i).click();
      await expect(page.getByTestId("viewer")).toBeVisible();
      await expect(page.getByTestId("viewer")).toContainText(`Seite ${n}`);
      await page.getByRole("button", { name: "Schliessen" }).click();
    }
  });

for (const [name, at] of [["4700.00 und 1368.00", 0], ["1368.00", 3]] as const)
  test(`${name}: the headline says why itself, so the page of the BAG stands beside it as before`, async ({ page }) => {
    await page.getByTestId("chooser").click();
    await page.getByRole("option").nth(at).click();
    await page.getByTestId("ask").click();
    await expect(page.getByTestId("answer-mark").first()).toBeVisible();
    await expect(page.getByTestId("answer-original")).toBeVisible();
    await expect(page.getByTestId("answer-sentence")).toHaveCount(0);
  });
