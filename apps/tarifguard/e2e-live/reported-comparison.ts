import { expect, type Page } from "@playwright/test";

/**
 * The comparison on screen is the one the import reports: an installation may hold others, and
 * the import's need not be the newest of them (an import that finds its comparison stored
 * reports that one and builds none).
 *
 * ``witnessed`` says whether this page saw the import finish. If it did, the page itself has to
 * show the import's comparison, and nothing is selected for it. A page opened afterwards shows
 * the newest stored comparison: there the reported one is opened through «Gespeicherter
 * Vergleich», the picker the page draws where it lists more than one.
 */
export async function expectComparisonOf(
  page: Page,
  job: { report?: { comparison_key?: unknown } },
  witnessed: boolean,
): Promise<string> {
  const key = String(job.report?.comparison_key);
  expect(key, "the import reports no comparison").toMatch(/^[0-9a-f]{64}$/);
  const comparison = page.getByTestId("comparison");
  if (!witnessed) {
    // a comparison is on screen once the list it comes from is loaded, the picker with it
    await expect(comparison).toBeVisible();
    const picker = page.getByLabel("Gespeicherter Vergleich");
    if (await picker.isVisible()) {
      await expect(
        picker.locator(`option[value="${key}"]`),
        "the installation does not list the comparison the import reports",
      ).toHaveCount(1);
      await picker.selectOption(key);
    }
  }
  await expect(comparison.locator(`[title="${key}"]`), "the page does not show the comparison the import reports").toBeVisible();
  return key;
}
