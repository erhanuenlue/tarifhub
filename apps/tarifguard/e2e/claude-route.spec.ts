import { expect, type Locator, type Page, test } from "@playwright/test";

/**
 * MOCK. The Claude route in the console (#175, #179): the attempts, the notice instead of an empty
 * answer, and one mark per statement from the source check. Every run here is a MOCK run: hand-
 * written in tests/fixtures/analyst-claude-cases.json (no model call, no judge call) and served by
 * the MOCK Analyst API (tests/mock-analyst.mjs) with `mock: true`, a signal the real API never
 * sends. The test picks the case through the mock's own control path, which the console does not
 * forward. The journey is the real one: the page, the import, the comparison, the row of 4700.00,
 * the BFF and the agent panel. The console must show each run as a mock, never as generated now.
 * Expected texts are written by hand. A real Claude run is e2e-live/, never this file.
 */
const MOCK_API = `http://127.0.0.1:${process.env.PLAYWRIGHT_MOCK_ANALYST_PORT ?? 8798}`;

async function mockCase(page: Page, name: string | null) {
  const res = await page.request.put(`${MOCK_API}/api/v1/mock/agent-case`, { data: { case: name } });
  expect(res.ok()).toBe(true);
}

/** The real journey up to the agent's MOCK answer for 4700.00. */
async function mockRunFor4700(page: Page, name: string): Promise<Locator> {
  await mockCase(page, name);
  await page.goto("/change-analyst");
  await expect(page.getByTestId("mock-notice")).toBeVisible();
  if (await page.getByTestId("import-start").isVisible()) await page.getByTestId("import-start").click();
  await expect(page.getByTestId("import-status")).toHaveText("erledigt", { timeout: 15_000 });
  const comparison = page.getByTestId("comparison");
  await comparison.getByLabel("Position suchen").fill("4700.00");
  await comparison.getByTestId("row-4700.00").click();
  await page.getByTestId("agent-start").click();
  const run = page.getByTestId("agent-run");
  await expect(run).toBeVisible();
  // a MOCK run is labelled as one, never as generated now or checked now
  await expect(run.getByTestId("agent-origin")).toHaveText("Mock-Antwort (Testdaten, nicht erzeugt)");
  await expect(run.getByTestId("agent-checks-ran")).toHaveText(
    "Mock-Antwort aus den Testdaten: kein Modell und keine Prüfung lief; die Markierungen sind die der Testdaten.",
  );
  await expect(run).not.toContainText("neu erzeugt");
  await expect(page.getByTestId("agent-panel")).not.toContainText("wird jetzt neu erzeugt");
  return run;
}

/** What a visitor reads in one agent run outside every labelled AI surface. */
async function textOutsideAiSurfaces(run: Locator): Promise<string> {
  return run.evaluate((el) => {
    const copy = el.cloneNode(true) as HTMLElement;
    copy.querySelectorAll(".ai-content").forEach((surface) => surface.remove());
    return copy.textContent ?? "";
  });
}

async function shot(page: Page, name: string) {
  await page.getByTestId("agent-panel").screenshot({ path: test.info().outputPath(`${name}.png`) });
}

test.describe("MOCK: the Claude route in the agent panel", () => {
  test.afterAll(async ({ request }) => {
    await request.put(`${MOCK_API}/api/v1/mock/agent-case`, { data: { case: null } });
  });

  test("MOCK answered at effort high: one attempt, every statement confirmed", async ({ page }) => {
    const run = await mockRunFor4700(page, "answered");
    await expect(run.getByTestId("agent-attempt")).toHaveText(["Versuch 1: Effort high · Antwort erhalten · USD 0.0921"]);
    await expect(run.getByTestId("agent-notice")).toHaveCount(0);
    await expect(run.getByTestId("agent-mark")).toHaveText(["Aussage 1: bestätigt", "Fehlende Evidenz 1: bestätigt"]);
    await expect(run.getByTestId("agent-mark-meaning")).toHaveText([
      "bestätigt: Die Quellenprüfung hat die Aussage gegen ihre Passagen gelesen, und alle Prüfer finden sie dort belegt.",
    ]);
    await expect(run.getByTestId("agent-claim")).toHaveText([/Die Senkung der Position 4700\.00 tritt per 1\. Juli 2026 in Kraft\./]);
    await shot(page, "claude-mock-answered");
  });

  test("MOCK answered at effort low after high was lost to thinking: both attempts", async ({ page }) => {
    const run = await mockRunFor4700(page, "low_retry");
    await expect(run.getByTestId("agent-attempt")).toHaveText([
      "Versuch 1: Effort high · Ausgabelimit mit Nachdenken ausgeschöpft, keine Antwort · USD 0.6764",
      "Versuch 2: Effort low · Antwort erhalten · USD 0.0955",
    ]);
    await expect(run.getByTestId("agent-claim")).toHaveCount(1);
    await expect(run.getByTestId("agent-notice")).toHaveCount(0);
    await shot(page, "claude-mock-low-retry");
  });

  test("MOCK lost at both efforts: the notice instead of an answer", async ({ page }) => {
    const run = await mockRunFor4700(page, "notice");
    await expect(run.getByTestId("agent-notice")).toHaveText(
      "Keine Antwort: Claude hat das Ausgabelimit von 32'000 Tokens in 2 Versuchen (Effort high, dann low) mit Nachdenken ausgeschöpft, bevor die Antwort vollständig war. Alle Versuche sind verbucht.",
    );
    await expect(run.getByTestId("agent-attempt")).toHaveCount(2);
    await expect(run.getByTestId("agent-outcome")).toHaveCount(0);
    await expect(run.getByTestId("agent-claim")).toHaveCount(0);
    await expect(run.getByTestId("agent-marks")).toHaveCount(0);
    await shot(page, "claude-mock-notice");
  });

  test("MOCK an answer that says nothing: the notice instead of an empty answer", async ({ page }) => {
    const run = await mockRunFor4700(page, "empty");
    await expect(run.getByTestId("agent-notice")).toHaveText(
      "Keine Antwort: Claude hat eine Antwort ohne eine Aussage und ohne einen offenen Punkt geliefert (keine Aussage, nichts belegt). Sie wird nicht als Antwort gezeigt. Alle Versuche sind verbucht.",
    );
    await expect(run.getByTestId("agent-attempt")).toHaveText([
      "Versuch 1: Effort high · Ausgabelimit mit Nachdenken ausgeschöpft, keine Antwort · USD 0.6764",
      "Versuch 2: Effort low · Antwort erhalten · USD 0.0444",
    ]);
    await expect(run.getByTestId("agent-status")).toHaveCount(0);
    await shot(page, "claude-mock-empty");
  });

  test("MOCK withheld and unconfirmed statements: one mark each, explained, outside the AI surface", async ({ page }) => {
    const run = await mockRunFor4700(page, "marks");
    await expect(run.getByTestId("agent-mark")).toHaveText([
      "Aussage 1: zurückgehalten",
      "Aussage 2: bestätigt",
      "Aussage 3: zurückgehalten",
      "Aussage 4: zurückgehalten",
      "Aussage 5: nicht bestätigt",
      "Fehlende Evidenz 1: bestätigt",
    ]);
    await expect(run.getByTestId("agent-mark-meaning")).toHaveCount(3);
    const withheld = run.getByTestId("agent-withheld").getByRole("listitem");
    await expect(withheld.getByTestId("agent-statement-number")).toHaveText(["Aussage 1", "Aussage 3", "Aussage 4"]);
    await expect(withheld.nth(2)).toContainText("Grund: Quellenprüfung: Passage 2026-07-01/p4/s2.4/1 widerspricht der Aussage (luna 0.93).");
    const unconfirmed = run.getByTestId("agent-unconfirmed").getByRole("listitem");
    await expect(unconfirmed.getByTestId("agent-statement-number")).toHaveText(["Aussage 5"]);
    await expect(run.getByTestId("agent-claim")).toHaveCount(1);
    // the marks are the checks' result: outside every AI surface; the statements stay inside
    const outside = await textOutsideAiSurfaces(run);
    expect(outside).toContain("Aussage 5: nicht bestätigt");
    expect(outside).not.toContain("Der Kommentar begründet die Senkung der Position 4700.00 mit tieferen Kosten.");
    await shot(page, "claude-mock-marks");
  });
});
