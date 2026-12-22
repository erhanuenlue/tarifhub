import { expect, type Locator, type Page, test } from "@playwright/test";

/**
 * MOCK. The Claude route in the console (#175, #179): the attempts, the notice instead of an empty
 * answer, and what the release gate leaves of an answer (#182). Every run here is a MOCK run: hand-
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
  await page.goto("/change-analyst/vergleichsarm");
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

const MOCK_CHECKS = "Mock-Antwort aus den Testdaten: kein Modell und keine Prüfung lief; die Markierungen sind die der Testdaten.";

test.describe("MOCK: the Claude route in the agent panel", () => {
  test.afterAll(async ({ request }) => {
    await request.put(`${MOCK_API}/api/v1/mock/agent-case`, { data: { case: null } });
  });

  test("MOCK answered at effort high: one attempt, its one statement released, the missing-evidence hint counted", async ({ page }) => {
    const run = await mockRunFor4700(page, "answered");
    await expect(run.getByTestId("agent-attempt")).toHaveText(["Versuch 1: Effort high · Antwort erhalten · USD 0.0921"]);
    await expect(run.getByTestId("agent-notice")).toHaveCount(0);
    await expect(run.getByTestId("agent-checks-ran")).toHaveText(MOCK_CHECKS);
    await expect(run.getByTestId("agent-summary")).toHaveText("1 von 1 Aussagen des Modells geprüft und übernommen");
    await expect(run.getByTestId("agent-mark")).toHaveText(["bestätigt (Prüfmodelle)"]);
    await expect(run.getByTestId("agent-mark-meaning")).toHaveCount(1);
    await expect(run.getByTestId("agent-missing-evidence")).toContainText("1 Hinweis des Modells auf fehlende Belege wurde nicht übernommen.");
    await expect(run).not.toContainText("Übergangsfrist");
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

  test("MOCK searches in both attempts: each under its attempt, the limit per attempt", async ({ page }) => {
    const run = await mockRunFor4700(page, "both_searched");
    await expect(page.getByTestId("agent-panel")).toContainText("(höchstens zwei Suchen je Versuch)");
    await expect(run.getByTestId("agent-searches")).toHaveText("Suchen: Modell 3 in 2 Versuchen, Dienst 0, höchstens 2 je Versuch");
    const tools = run.getByTestId("agent-tools");
    await tools.locator("summary").click();
    await expect(tools.getByText("Suchen des Modells: 3 in 2 Versuchen", { exact: true })).toBeVisible();
    await expect(tools.getByTestId("agent-search-source")).toContainText("höchstens 2 Suchen des Modells je Versuch;");
    await expect(tools.getByTestId("agent-attempt-heading")).toHaveText(["Versuch 1 (Effort high): 2 Suchen", "Versuch 2 (Effort low): 1 Suche"]);
    const [lost, last] = [tools.getByTestId("agent-attempt-searches").nth(0), tools.getByTestId("agent-attempt-searches").nth(1)];
    await expect(lost).toContainText("4700.00 Auftragstaxe Senkung");
    await expect(lost).toContainText("Neugeborenen-Screening Vergütung");
    await expect(lost).not.toContainText("gefunden");
    await expect(last).toContainText("4700.00 Inkrafttreten");
    await expect(last).toContainText("gefunden: 2026-07-01/p5/s2.4/3 (S. 5)");
    await shot(page, "claude-mock-both-searched");
    // at a phone's width nothing runs out of the panel
    await page.setViewportSize({ width: 390, height: 844 });
    const outside = await page.getByTestId("agent-panel").evaluate((panel) => {
      const edge = panel.getBoundingClientRect().right;
      return [...panel.querySelectorAll("*")].filter((e) => e.getBoundingClientRect().right > edge).map((e) => e.outerHTML.slice(0, 120));
    });
    expect(outside).toEqual([]);
    await shot(page, "claude-mock-both-searched-390");
  });

  test("MOCK lost at both efforts: the notice instead of an answer", async ({ page }) => {
    const run = await mockRunFor4700(page, "notice");
    await expect(run.getByTestId("agent-notice")).toHaveText(
      "Keine Antwort: Claude hat das Ausgabelimit von 32'000 Tokens in 2 Versuchen (Effort high, dann low) mit Nachdenken ausgeschöpft, bevor die Antwort vollständig war. Alle Versuche sind verbucht.",
    );
    await expect(run.getByTestId("agent-attempt")).toHaveCount(2);
    await expect(run.getByTestId("agent-outcome")).toHaveCount(0);
    await expect(run.getByTestId("agent-claim")).toHaveCount(0);
    await expect(run.getByTestId("agent-summary")).toHaveCount(0);
    await expect(run.getByTestId("official-line-4700.00")).toContainText("21.6 → 16.6"); // the brief's, without an answer too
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
    await expect(run.getByTestId("agent-summary")).toHaveCount(0);
    await shot(page, "claude-mock-empty");
  });

  test("MOCK withheld and unconfirmed statements: name, mark and reason, outside the AI surface, no wording", async ({ page }) => {
    const run = await mockRunFor4700(page, "marks");
    await expect(run.getByTestId("agent-claim")).toHaveCount(1);
    await expect(run.getByTestId("agent-claim")).toHaveAttribute("value", "2");
    await expect(run.getByTestId("agent-refused")).toHaveText([
      "Aussage 1: zurückgehalten. Die Angaben 4700.00 · 21.6 · 16.6 und 1 weitere stehen in keiner der zitierten Passagen.",
      "Aussage 3: zurückgehalten. Die Prüfung konnte die zitierten Passagen nicht der genannten Position zuordnen.",
      "Aussage 4: zurückgehalten. Mindestens ein Prüfmodell bewertet die Aussage als widersprüchlich zu den geprüften Belegen.",
      "Aussage 5: nicht bestätigt. Nicht alle Prüfmodelle haben die Aussage mit der erforderlichen Sicherheit bestätigt.",
    ]);
    await expect(run.getByTestId("agent-mark-meaning")).toHaveCount(3);
    const outside = await textOutsideAiSurfaces(run);
    expect(outside).toContain("Aussage 5: nicht bestätigt");
    await expect(run).not.toContainText("mit tieferen Kosten");
    await expect(run).not.toContainText("im Notfall");
    await shot(page, "claude-mock-marks");
  });
});
