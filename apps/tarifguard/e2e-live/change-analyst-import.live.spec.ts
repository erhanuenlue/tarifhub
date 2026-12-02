import fs from "node:fs";
import path from "node:path";

import { expect, type Page, test } from "@playwright/test";

/**
 * The journey of ADR-035 against the REAL API, the REAL BAG originals and the local model: the
 * installation starts with the January 2026 edition, the July 2026 edition is imported with one
 * click, and everything after it runs by itself. Expected values are the BAG's own figures (read
 * by hand from the originals on 2026-12-01, probe P02), never taken from the code under test:
 *   174 affected positions (12 tax-point changes, 1 added, 161 text only), from the workbooks
 *   4700.00  21.6 -> 16.6 TP, commentary section 2.5 (and 2.4)
 *   1368.00  59.4 -> 64.4 TP, commentary section 2.5
 *   6107.35  TP unchanged, Limitationen "SR 11.11" -> "SR 811.11" (section 4.1 states the missing
 *            digit without naming a position; whether the local model links it is reported)
 * The import takes about 20 minutes on the CPU of a Docker VM; a second import must write nothing.
 *
 *   ANALYST_E2E_URL=http://127.0.0.1:3300 npx playwright test -c playwright.analyst.config.ts \
 *     e2e-live/change-analyst-import.live.spec.ts
 */

const SHOTS = process.env.ANALYST_E2E_SHOTS;
const REPORT = process.env.ANALYST_E2E_REPORT_IMPORT;
const shot = async (page: Page, name: string) => {
  if (!SHOTS) return;
  fs.mkdirSync(SHOTS, { recursive: true });
  await page.screenshot({ path: path.join(SHOTS, name), fullPage: false });
};
const found: Record<string, unknown> = {};

test.setTimeout(3_600_000);

test("ADR-035: one click imports July 2026, every affected position opens its brief and its sources", async ({ page }) => {
  await page.goto("/change-analyst");
  await expect(page.getByTestId("edition-2026-01-01")).toContainText("importiert");
  const start = page.getByTestId("import-start");
  if (await start.isVisible()) {
    await expect(page.getByTestId("edition-2026-07-01")).toContainText("freigegeben, nicht importiert");
    await shot(page, "10-vor-import.png");
    const started = Date.now();
    await start.click();
    await expect(page.getByTestId("import-status")).toHaveText("läuft");
    await shot(page, "11-import-laeuft.png");
    await expect(page.getByTestId("import-status")).not.toHaveText("läuft", { timeout: 3_500_000 });
    found.import_seconds = Math.round((Date.now() - started) / 1000);
  }
  await expect(page.getByTestId("import-status")).toHaveText(/erledigt|teilweise/);
  await expect(page.getByTestId("edition-2026-07-01")).toContainText("importiert");
  await shot(page, "12-import-fertig.png");

  const comparison = page.getByTestId("comparison");
  await expect(comparison).toBeVisible();
  const summary = comparison.getByTestId("coverage-summary");
  await expect(summary).toContainText("174");
  await expect(summary).toContainText("12 Wert geändert · 1 neu · 0 gestrichen · 161 nur Text");
  await expect(comparison.getByTestId("positions").locator("tbody tr")).toHaveCount(174);
  found.reasons = await summary.innerText();
  await shot(page, "13-vergleich.png");

  for (const [code, value] of [
    ["4700.00", "21.6 → 16.6"],
    ["1368.00", "59.4 → 64.4"],
  ]) {
    await comparison.getByTestId("example-" + code).click();
    const card = page.getByTestId("position-" + code);
    await expect(card.getByTestId("value-tax_points")).toHaveText(value);
    await expect(card.getByTestId("value-tax_points")).toHaveClass(/value-certified/);
    const reason = page.getByTestId("reason-panel");
    await expect(reason).toBeVisible();
    await expect(reason.locator(".ai-content")).toBeVisible();
    found[code] = await reason.getByTestId("reason-badge").first().innerText();
    const quote = reason.getByRole("button", { name: "Stelle zeigen" }).first();
    if (await quote.isVisible()) {
      await quote.click();
      const viewer = page.getByTestId("viewer");
      await expect(viewer.getByTestId("viewer-page")).toHaveText(/^Seite \d+ von 8$/);
      await expect(viewer.getByTestId("viewer-not-found")).toHaveCount(0);
      await shot(page, "14-begruendung-" + code + ".png");
      await viewer.getByRole("button", { name: "Schliessen" }).click();
    }
  }

  await comparison.getByTestId("example-6107.35").click();
  const p6107 = page.getByTestId("position-6107.35");
  await expect(p6107.getByTestId("text-change")).toContainText("SR 811.11");
  await expect(p6107.getByTestId("official-values")).toHaveCount(0);
  const reason6107 = page.getByTestId("reason-panel");
  found["6107.35"] = await reason6107.getByTestId("reason-badge").first().innerText();
  if ((await reason6107.getByTestId("linked-by").count()) > 0) {
    await expect(reason6107.getByTestId("linked-by").first()).toContainText("nennt die Position nicht");
  }
  await shot(page, "15-6107.png");

  // A second import on unchanged files writes nothing.
  await page.getByTestId("import-again").click();
  await expect(page.getByTestId("import-status")).toHaveText("läuft");
  await expect(page.getByTestId("import-status")).not.toHaveText("läuft", { timeout: 600_000 });
  const added = page.getByTestId("import-added");
  await expect(added).toContainText(
    "0 Tarifdatensätze, 0 Passagen, 0 Einbettungen, 0 Indexrevisionen, 0 Abschnittslesungen, 0 Modellaufrufe, 0 Vergleiche, 0 Briefs",
  );
  found.second_import = await added.innerText();
  await shot(page, "16-zweiter-import.png");
  if (REPORT) fs.writeFileSync(REPORT, JSON.stringify(found, null, 1) + "\n");
});
