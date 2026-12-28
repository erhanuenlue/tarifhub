import { expect, test } from "@playwright/test";

import { COURSE } from "../tests/course-name";

/**
 * Part B of the stored-runs ticket (checklist X-06, Z-38): each page of the console carries one
 * plain mark of where it comes from, and no page names the course the base came from.
 */
const PAGES: [string, string][] = [
  ["/", "übernommene Basis (Commit 530f850)"],
  ["/search", "übernommene Basis (Commit 530f850)"],
  ["/review", "übernommene Basis (Commit 530f850)"],
  ["/explain", "übernommene Basis (Commit 530f850)"],
  ["/coding-check", "übernommene Basis (Commit 530f850)"],
  ["/tariffs/SL/7680565740013", "übernommene Basis (Commit 530f850)"],
  ["/change-analyst", "Projektarbeit"],
  ["/change-analyst/alle-aenderungen", "Projektarbeit"],
  ["/change-analyst/vergleichsarm", "Projektarbeit"],
  ["/change-analyst/gespeichert", "Projektarbeit"],
  ["/change-analyst/gespeichert/P04", "Projektarbeit"],
  ["/change-analyst/vergleichsarm/gespeichert/V01", "Projektarbeit"],
];

for (const [url, mark] of PAGES) {
  test(`${url} carries its mark and names no earlier course`, async ({ page }) => {
    await page.goto(url);
    await expect(page.getByTestId("page-origin")).toHaveText(mark);
    await expect(page.getByTestId("page-origin")).toHaveCount(1);
    await page.waitForLoadState("networkidle");
    const text = await page.locator("body").innerText();
    for (const pattern of COURSE) expect(pattern.test(text), `${url}: ${pattern}`).toBe(false);
  });
}
