import { expect, test } from "@playwright/test";

/**
 * Change Analyst journey against the MOCK Analyst API (tests/mock-analyst.mjs, a brief captured
 * from the real API). It checks the console's half of the contract in CI: the page, the BFF
 * proxy, the drawer and the states. The same journey against the real API and the real BAG
 * originals is e2e-live/change-analyst.live.spec.ts; this mocked run is never reported as it.
 */
test("change analyst (mocked API): values, page drill-down, cell view, open reason, error", async ({ page }) => {
  await page.goto("/change-analyst");
  await page.getByLabel("Von Fassung").selectOption("2026-01-01");
  await page.getByLabel("Bis Fassung").selectOption("2026-07-01");
  await page.getByLabel("Positionen").fill("4700.00, 1368.00, 6107.35");
  await page.getByRole("button", { name: "Brief erstellen" }).click();
  await expect(page.getByTestId("loading")).toBeVisible();
  await expect(page.getByTestId("brief")).toBeVisible();
  await expect(page.getByTestId("run-id")).toContainText(/Lauf ca-/);

  const p4700 = page.getByTestId("position-4700.00");
  await expect(p4700.getByTestId("value-tax_points")).toHaveText("21.6 → 16.6");
  await expect(p4700.getByTestId("value-tax_points")).toHaveCSS("color", "rgb(12, 74, 110)");
  // The visual law: a frozen value shows its version and record-hash chips.
  await expect(p4700.getByTestId("frozen-records").locator(".chip-version")).toHaveCount(2);
  await expect(p4700.getByTestId("frozen-records").getByTitle(/^[0-9a-f]{64}$/)).toHaveCount(2);
  await expect(page.getByTestId("position-1368.00").getByTestId("value-tax_points")).toHaveText("59.4 → 64.4");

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

  const p6107 = page.getByTestId("position-6107.35");
  await expect(p6107.getByTestId("reason-status")).toContainText("offen");
  await expect(p6107.getByTestId("text-change")).toContainText("SR 811.11");

  // The bounded agent's fresh answer, on the labelled AI surface.
  await page.getByTestId("agent-start").click();
  await expect(page.getByTestId("agent-loading")).toBeVisible();
  await expect(page.getByTestId("agent-run")).toBeVisible();
  await expect(page.getByTestId("agent-run-id")).toContainText(/Lauf ca-/);
  const ai = page.getByTestId("agent-run").locator(".ai-content");
  await expect(ai).toBeVisible();
  expect(await ai.evaluate((el) => getComputedStyle(el, "::before").content)).toContain("AI-generated");
  // The deterministic check against the brief sits outside the AI surface.
  const verification = page.getByTestId("agent-verification");
  await expect(verification).toContainText("keine Aussage widerspricht");
  await expect(verification.getByTestId("agent-check").filter({ hasText: "4700.00" })).toContainText(
    "amtliche Änderung genannt · Kommentar zitiert",
  );
  await expect(verification.getByTestId("agent-check").filter({ hasText: "6107.35" })).toContainText(
    "Begründung bleibt offen",
  );
  expect(await verification.evaluate((el) => el.closest(".ai-content"))).toBeNull();
  await expect(page.getByTestId("agent-citation").first()).toContainText("vom Brief geprüft");

  await page.getByLabel("Positionen").fill("9999.99");
  await page.getByRole("button", { name: "Brief erstellen" }).click();
  await expect(page.getByTestId("error")).toContainText("Auswahl nicht möglich");
});
