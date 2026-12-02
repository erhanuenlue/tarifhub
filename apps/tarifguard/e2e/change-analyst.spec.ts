import { readFileSync } from "node:fs";
import path from "node:path";

import { expect, test } from "@playwright/test";

/**
 * Change Analyst journey against the MOCK Analyst API (tests/mock-analyst.mjs, answers captured
 * from the real API: a brief, and a real import of July 2026 with its comparison and three
 * position briefs). It checks the console's half of the contract in CI: the page, the BFF proxy,
 * the import panel, the comparison overview, the drawer and the states. The same journey against
 * the real API, the real BAG originals and the local model is e2e-live/; this mocked run is never
 * reported as it.
 */
const IMPORT = JSON.parse(readFileSync(path.join(__dirname, "../tests/fixtures/analyst-comparison.json"), "utf8"));
const SUMMARY = IMPORT.view.comparison.summary;

test("change analyst (mocked API): import, coverage, a position, its sources, the agent, an error", async ({ page }) => {
  await page.goto("/change-analyst");
  await expect(page.getByTestId("edition-2026-01-01")).toContainText("importiert");
  await expect(page.getByTestId("edition-2026-07-01")).toBeVisible();
  if (await page.getByTestId("import-start").isVisible()) {
    await expect(page.getByTestId("edition-2026-07-01")).toContainText("freigegeben, nicht importiert");
    await expect(page.getByTestId("no-comparison")).toBeVisible();
    await page.getByTestId("import-start").click();
    await expect(page.getByTestId("import-status")).toHaveText("läuft");
  }
  await expect(page.getByTestId("import-status")).toHaveText("erledigt", { timeout: 15_000 });
  await expect(page.getByTestId("edition-2026-07-01")).toContainText("importiert");
  await expect(page.getByTestId("step-reading")).toContainText("Modellaufrufe");

  const comparison = page.getByTestId("comparison");
  await expect(comparison.getByTestId("coverage-summary")).toContainText(String(SUMMARY.affected));
  const rows = comparison.getByTestId("positions").locator("tbody tr");
  await expect(rows).toHaveCount(SUMMARY.affected);
  await comparison.getByLabel("Filter Begründung").selectOption("not_found");
  await expect(rows).toHaveCount(SUMMARY.reasons.not_found ?? 0);
  await comparison.getByLabel("Filter Begründung").selectOption("all");
  await comparison.getByLabel("Position suchen").fill("4700");
  await expect(rows).toHaveCount(1);
  await rows.first().click();

  const p4700 = page.getByTestId("position-4700.00");
  await expect(p4700.getByTestId("value-tax_points")).toHaveText("21.6 → 16.6");
  await expect(p4700.getByTestId("value-tax_points")).toHaveCSS("color", "rgb(12, 74, 110)");
  // The visual law: a frozen value shows its version and record-hash chips.
  await expect(p4700.getByTestId("frozen-records").locator(".chip-version")).toHaveCount(2);
  await expect(p4700.getByTestId("frozen-records").getByTitle(/^[0-9a-f]{64}$/)).toHaveCount(2);

  await p4700.getByTestId("open-official_amendment-2026-07-01-p25").click();
  const viewer = page.getByTestId("viewer");
  await expect(viewer.getByTestId("viewer-page")).toHaveText("Seite 25 von 210");
  await expect(viewer.getByTestId("viewer-mark")).toHaveCount(3);
  await viewer.getByRole("button", { name: "Schliessen" }).click();

  // A source whose bytes no longer match the manifest: an error, and no link to it.
  await p4700.getByTestId("open-list_pdf_from-2026-01-01-p1377").click();
  await expect(viewer.getByTestId("viewer-error")).toContainText("Quelle weicht ab");
  await expect(viewer.getByRole("link", { name: /Original öffnen/ })).toHaveCount(0);
  await viewer.getByRole("button", { name: "Schliessen" }).click();

  await p4700.getByTestId("open-workbook-2026-07-01").click();
  await expect(viewer.getByTestId("cell-C1007")).toContainText("16.600000000000001");
  await expect(viewer.getByTestId("cell-C1007").locator(".value-certified")).toHaveText("16.6");
  await viewer.getByRole("button", { name: "Schliessen" }).click();

  // The reason the section reading found: an AI assignment on the labelled surface, the quoted
  // sentence opening its page in the commentary.
  const reason = page.getByTestId("reason-panel");
  const ai = reason.locator(".ai-content");
  await expect(ai).toBeVisible();
  expect(await ai.evaluate((el) => getComputedStyle(el, "::before").content)).toContain("AI-generated");
  const expected = IMPORT.positions["4700.00"].reason;
  await expect(reason.getByTestId("reason-badge").first()).toHaveText(
    { documented: "Begründung belegt", not_found: "keine Begründung gefunden", conflicting: "widersprüchliche Belege", error: "Verarbeitungsfehler" }[expected.status as string] ?? expected.status,
  );
  const quote = reason.getByRole("button", { name: "Stelle zeigen" }).first();
  if (expected.changes.some((c: { reasons: unknown[] }) => c.reasons.length)) {
    await quote.click();
    await expect(viewer.getByTestId("viewer-page")).toBeVisible();
    await viewer.getByRole("button", { name: "Schliessen" }).click();
  }

  // The bounded agent for a follow-up question, searching the passage index of the comparison.
  await page.getByTestId("agent-start").click();
  await expect(page.getByTestId("agent-loading")).toBeVisible();
  await expect(page.getByTestId("agent-run")).toBeVisible();
  await page.getByTestId("agent-tools").locator("summary").click();
  await expect(page.getByTestId("agent-search-source")).toContainText("Passagen-Index");
  const verification = page.getByTestId("agent-verification");
  expect(await verification.evaluate((el) => el.closest(".ai-content"))).toBeNull();

  // 6107.35: no value changed, the legal reference did.
  await comparison.getByLabel("Position suchen").fill("");
  await comparison.getByTestId("example-6107.35").click();
  const p6107 = page.getByTestId("position-6107.35");
  await expect(p6107.getByTestId("text-change")).toContainText("SR 811.11");

  // The ad-hoc brief of the first milestone, still there: an unknown position is refused.
  await page.getByTestId("adhoc").locator("summary").click();
  await page.getByLabel("Positionen").fill("9999.99");
  await page.getByRole("button", { name: "Brief erstellen" }).click();
  await expect(page.getByTestId("adhoc-error")).toContainText("Auswahl nicht möglich");
});
