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
 *            digit without naming a position)
 *   1474.10  TP unchanged, two text changes (Kumulierbarkeit, Limitationen), section 2.1
 * and the outcomes Erhan decided on 2026-12-03, asserted instead of recorded: 6107.35's reason is
 * named and linked by the content of the change («811.11»), the deterministic brief shows the
 * content sentence; 1474.10's two changes are described without a reason; 4700.00's brief shows
 * the designation sentence of section 2.4 and its reading keeps the direct reason apart from the
 * background. The import took about 20 minutes on the CPU of a virtual machine (the standalone installation,
 * removed on 2026-12-13); a second import must write nothing.
 *
 *   ANALYST_E2E_URL=http://127.0.0.1:3000 npx playwright test -c playwright.analyst.config.ts \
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

test("ADR-035: July 2026 is imported (by one click when it is not yet), the comparison lists its 174 positions and four of them open their brief and reason", async ({ page }) => {
  await page.goto("/change-analyst/vergleichsarm");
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
    await expect(reason.getByTestId("reason-header").getByTestId("reason-badge")).toBeVisible();
    found[code] = await reason.getByTestId("reason-header").innerText();
    if (code === "4700.00") {
      // Erhan's decision of 2026-12-03: the brief names the designation sentence of section 2.4,
      // and the reading keeps the direct reason apart from the background.
      const designation = card
        .getByRole("listitem")
        .filter({ hasText: "In diesem Zusammenhang empfiehlt der Runde Tisch Kostendämpfung" });
      await expect(designation.getByTestId("evidence-match")).toHaveText("nennt die Bezeichnung");
      const taxPoints = reason.getByTestId("reason-change").filter({ hasText: "Taxpunkte 21.6 → 16.6" });
      const direct = taxPoints.getByTestId("role-reasons");
      await expect(direct).toContainText("Grund laut Modell");
      await expect(direct).toContainText("Der Runde Tisch zur Kostendämpfung im Gesundheitswesen hat empfohlen");
      await expect(taxPoints.getByTestId("role-background")).toContainText("Hintergrund");
      await expect(taxPoints.getByTestId("role-background")).toContainText("Mit sinkenden Geburtenzahlen steigen die Kosten");
      await expect(direct).not.toContainText("Mit sinkenden Geburtenzahlen");
    }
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
  // Erhan's decision of 2026-12-03: section 4.1 carries the change by its content. The brief shows
  // the sentence; the reading names it as the reason, linked by «811.11».
  const content = p6107
    .getByTestId("content-evidence")
    .getByRole("listitem")
    .filter({ hasText: "In einigen Positionen fehlte in der deutschen Fassung die Ziffer 8" });
  await expect(content.getByTestId("evidence-match")).toHaveText(
    "beschreibt die Änderung über ihren Inhalt («811.11»), nennt die Position nicht",
  );
  const reason6107 = page.getByTestId("reason-panel");
  await expect(reason6107.getByTestId("reason-header").getByTestId("reason-badge")).toHaveText("Grund genannt");
  const limitation = reason6107.getByTestId("reason-change").filter({ hasText: "Spalte Limitationen" });
  await expect(limitation.getByTestId("linked-by")).toHaveText(
    "der Abschnitt nennt die Position nicht; verknüpft über den Inhalt der Änderung («811.11»)",
  );
  await expect(limitation.getByTestId("role-reasons")).toContainText("In einigen Positionen fehlte in der deutschen Fassung die Ziffer 8");
  found["6107.35"] = await reason6107.getByTestId("reason-header").innerText();
  await shot(page, "15-6107.png");

  // 1474.10 (Erhan's decision of 2026-12-03): two text changes, each described without a reason.
  await comparison.getByLabel("Position suchen").fill("1474.10");
  const row1474 = comparison.getByTestId("row-1474.10");
  await expect(row1474.getByTestId("reason-badge")).toHaveText("beschrieben, Grund nicht genannt");
  await row1474.click();
  const reason1474 = page.getByTestId("reason-panel");
  await expect(reason1474.getByTestId("reason-counts")).toHaveText("2 Änderungen: 2 beschrieben, Grund nicht genannt");
  await expect(reason1474.getByTestId("reason-change")).toHaveCount(2);
  found["1474.10"] = await reason1474.getByTestId("reason-header").innerText();
  await comparison.getByLabel("Position suchen").fill("");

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
