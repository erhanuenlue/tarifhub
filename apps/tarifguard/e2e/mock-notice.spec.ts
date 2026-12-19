import { expect, test } from "@playwright/test";

/**
 * Issue #136: the console in mock mode (the offline stack of playwright.config.ts, the same mocks
 * `npm run dev:mock` starts) says that it shows mock data, and an agent answer the mock serves
 * from a stored run is labelled as stored, never as "neu erzeugt". The console learns both from
 * a signal the mock sends, not from the content it shows.
 */
test("mock mode: a visible mock notice, and a stored agent answer labelled as a replay", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByTestId("mock-notice")).toBeVisible();
  await expect(page.getByTestId("mock-notice")).toContainText("Mock-Daten");

  await page.goto("/change-analyst/vergleichsarm");
  await expect(page.getByTestId("mock-notice")).toBeVisible();
  await expect(page.getByTestId("edition-2026-07-01")).toBeVisible();
  if (await page.getByTestId("import-start").isVisible()) await page.getByTestId("import-start").click();
  await expect(page.getByTestId("import-status")).toHaveText("erledigt", { timeout: 15_000 });
  await page.getByTestId("comparison").getByTestId("example-6107.35").click();
  await page.getByTestId("agent-start").click();
  const run = page.getByTestId("agent-run");
  await expect(run).toBeVisible();
  await expect(run.getByTestId("agent-origin")).toHaveText("gespeicherte Antwort (Wiedergabe)");
  await expect(run).not.toContainText("neu erzeugt");
});
