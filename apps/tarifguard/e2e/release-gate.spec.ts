import { readFileSync } from "node:fs";
import path from "node:path";

import { expect, type Locator, type Page, test } from "@playwright/test";

/**
 * MOCK API, real journey (issue #182): the demo question on 4700.00 with the answer of live run
 * ca-20261214T232220Z-a8be2e43 as the service's release gate returns it. The fixture is written by
 * the gate itself (tools/commentary_rag/gate_replay.py fixture) and compared with it in
 * test_gate_replay.py, so the mock and the API cannot drift. The wording of the statements the gate
 * did not release is read from the run's raw record (docs/evidence/2026-12-15-verify-display/replay),
 * to show that none of it is on the page. Expected texts are written by hand.
 */
const MOCK_API = `http://127.0.0.1:${process.env.PLAYWRIGHT_MOCK_ANALYST_PORT ?? 8798}`;
const RECORD = path.join(__dirname, "../../../docs/evidence/2026-12-15-verify-display/replay/inputs.json");
const RAW = JSON.parse(readFileSync(RECORD, "utf8")).live_runs["ca-20261214T232220Z-a8be2e43"].answer;
/** The raw answer behind the case "second_check" (gate_replay.SECOND_CHECK_RUN). */
const SECOND_CHECK = JSON.parse(
  readFileSync(path.join(__dirname, "../../../docs/evidence/2026-12-16-facts-guard/live/runs.json"), "utf8"),
).runs.find((r: { run_id: string }) => r.run_id === "ca-20261215T233050Z-905ac164").answer;

async function ask(page: Page, name: string | null, position = "4700.00"): Promise<Locator> {
  const res = await page.request.put(`${MOCK_API}/api/v1/mock/agent-case`, { data: { case: name } });
  expect(res.ok()).toBe(true);
  await page.goto("/change-analyst/vergleichsarm");
  const start = page.getByTestId("import-start");
  await expect(start.or(page.getByTestId("comparison")).first()).toBeVisible(); // alone, or after another spec
  if (await start.isVisible()) await start.click();
  await expect(page.getByTestId("import-status")).toHaveText("erledigt", { timeout: 15_000 });
  const comparison = page.getByTestId("comparison");
  await comparison.getByLabel("Position suchen").fill(position);
  await comparison.getByTestId("row-" + position).click();
  await page.getByTestId("agent-start").click();
  const run = page.getByTestId("agent-run");
  await expect(run).toBeVisible();
  return run;
}

/** No 20 characters in a row of a statement that was not released are on the page, unless they are
 * the evidence's own words (`allowed`: what a statement quotes may stand there as evidence). */
async function expectNoWordingOf(page: Page, statements: string[], allowed: string) {
  const seen = ((await page.locator("body").textContent()) ?? "") + (await page.content());
  const found = statements.flatMap((text) =>
    Array.from({ length: Math.max(0, text.length - 19) }, (_, i) => text.slice(i, i + 20)).filter(
      (part) => seen.includes(part) && !allowed.includes(part),
    ),
  );
  expect(found).toEqual([]);
}

test.describe("the release gate in the console (MOCK API, gated live run)", () => {
  test.afterAll(async ({ request }) => {
    await request.put(`${MOCK_API}/api/v1/mock/agent-case`, { data: { case: null } });
  });

  test("the official line first, released statements with their numbers, the others by name and reason", async ({ page }) => {
    const run = await ask(page, "run_2");
    const official = run.locator(":scope > *").first();
    await expect(official).toHaveAttribute("data-testid", "agent-official");
    expect(await official.evaluate((el) => el.closest(".ai-content"))).toBeNull();
    await expect(official).toContainText("Amtliche Änderung (aus dem Brief, nicht vom Modell)");
    await expect(official).toContainText("Position 4700.00,");
    await expect(official).toContainText("Taxpunkte 21.6 → 16.6, gültig ab 1. Juli 2026");
    await expect(official.locator(".value-certified")).toHaveCSS("color", "rgb(12, 74, 110)");

    await expect(run.getByTestId("agent-summary")).toHaveText("6 von 10 Aussagen des Modells geprüft und übernommen");
    const claims = run.getByTestId("agent-claim");
    await expect(claims).toHaveCount(6);
    expect(await claims.evaluateAll((els) => els.map((el) => [el.getAttribute("value"), Boolean(el.closest(".ai-content"))]))).toEqual(
      ["1", "3", "4", "6", "7", "9"].map((n) => [n, true]),
    );
    await expect(run.getByTestId("agent-mark").first()).toHaveText("bestätigt (Code, Änderungsdokument S. 25)");
    await expect(run.getByTestId("agent-mark").nth(1)).toHaveText("bestätigt (Prüfmodelle)");
    await expect(run.getByTestId("agent-not-released")).toContainText("Nicht übernommen (4)");
    const split = "nicht bestätigt. Nicht alle Prüfmodelle haben die Aussage mit der erforderlichen Sicherheit bestätigt.";
    await expect(run.getByTestId("agent-refused")).toHaveText([
      "Aussage 2: nicht bestätigt. Kein Prüfmodell hat die Aussage mit der erforderlichen Sicherheit bestätigt.",
      "Aussage 5: " + split,
      "Aussage 8: " + split,
      "Aussage 10: " + split,
    ]);
    await expect(run.getByTestId("agent-missing-evidence")).toContainText("4 Hinweise des Modells auf fehlende Belege");
    await expect(run.getByTestId("agent-unconfirmed")).toHaveCount(0);
    await expect(run.getByTestId("agent-withheld")).toHaveCount(0);
    await page.getByTestId("agent-panel").screenshot({ path: test.info().outputPath("mock-gate-4700.png") });

    await run.getByTestId("agent-tools").locator("summary").click();
    const html = await page.content();
    expect(html).not.toMatch(/\b(luna|astra|jev)\b/i);
    await expect(run).not.toContainText(/0\.82|0\.76|0\.87|0\.88/);
    await expect(page.locator("body")).not.toContainText(/(?<!\d)0\.(82|76|87|88)/);
    const shown = [0, 2, 3, 5, 6, 8];
    const allowed = [
      ...RAW.claims.filter((_: unknown, i: number) => shown.includes(i)).map((c: { text: string }) => c.text),
      (await page.getByTestId("position-4700.00").textContent()) ?? "",
      (await page.getByTestId("reason-panel").textContent()) ?? "",
      (await run.getByTestId("agent-facts").textContent()) ?? "",
    ].join("\n");
    const refused = RAW.claims.filter((_: unknown, i: number) => !shown.includes(i)).map((c: { text: string }) => c.text);
    expect([refused.length, RAW.missing_evidence.length]).toEqual([4, 4]);
    await expectNoWordingOf(page, [...refused, ...RAW.missing_evidence], allowed);
  });

  test("the official line and the code-confirmed statement open the amendment at page 25", async ({ page }) => {
    const run = await ask(page, "run_2");
    const viewer = page.getByTestId("viewer");
    await run.getByTestId("agent-official").getByRole("button", { name: "Änderungsdokument S. 25 öffnen" }).click();
    await expect(viewer.getByTestId("viewer-page")).toHaveText("Seite 25 von 210");
    await page.screenshot({ path: test.info().outputPath("mock-gate-amendment-p25.png") });
    await viewer.getByRole("button", { name: "Schliessen" }).click();
    await run.getByTestId("agent-amendment").click();
    await expect(viewer.getByTestId("viewer-page")).toHaveText("Seite 25 von 210");
    await viewer.getByRole("button", { name: "Schliessen" }).click();
    // the brief confirms the statement and it names the edition of the cited passage: that
    // commentary sentence stands beside the amendment (F07 of the review of 352d7ce)
    const confirmed = run.getByTestId("agent-claim").first();
    await expect(confirmed.getByTestId("agent-amendment")).toHaveCount(1);
    await expect(confirmed.getByTestId("agent-citation")).toHaveCount(1);
    await confirmed.getByTestId("agent-citation").click();
    await expect(viewer.getByTestId("viewer-page")).toHaveText(/^Seite 6 von \d+$/);
    await expect(viewer.getByTestId("viewer-not-found")).toHaveCount(0);
    await viewer.getByRole("button", { name: "Schliessen" }).click();
    await run.getByTestId("agent-claim").nth(1).getByTestId("agent-citation").first().click();
    await expect(viewer.getByTestId("viewer-page")).toHaveText(/^Seite 4 von \d+$/);
  });

  test("a statement whose only place is the amendment shows it, and it opens on page 4 with the row marked (#194)", async ({ page }) => {
    const run = await ask(page, "amendment_only", "1006.00");
    await expect(run.getByTestId("agent-origin")).toHaveText("Mock-Antwort (Testdaten, nicht erzeugt)");
    await expect(run.getByTestId("agent-summary")).toHaveText("1 von 1 Aussagen des Modells geprüft und übernommen");
    const claim = run.getByTestId("agent-claim");
    await expect(claim).toHaveCount(1);
    await expect(claim.getByTestId("agent-claim-text")).toHaveText("Die Position 1006.00 sinkt von 47.7 TP auf 38.2 TP.");
    await expect(claim.getByTestId("agent-mark")).toHaveText("bestätigt (Code, Änderungsdokument S. 4)");
    await expect(claim.getByTestId("agent-citation")).toHaveCount(0);
    await expect(claim.getByRole("button")).toHaveCount(1);
    await page.getByTestId("agent-panel").screenshot({ path: test.info().outputPath("mock-place-1006.png") });

    await claim.getByTestId("agent-amendment").click();
    const viewer = page.getByTestId("viewer");
    await expect(viewer.getByTestId("viewer-page")).toHaveText("Seite 4 von 210");
    await expect(viewer.getByTestId("viewer-mark")).toHaveCount(3); // 1006.00, 47.7 and 38.2
    await expect(viewer.getByTestId("viewer-not-found")).toHaveCount(0);
    await page.screenshot({ path: test.info().outputPath("mock-place-1006-amendment-p4.png") });
  });

  test("a statement the second check withholds is named with its plain reason, and its wording is nowhere (#184)", async ({ page }) => {
    const run = await ask(page, "second_check", "1368.00");
    await expect(run.getByTestId("agent-origin")).toHaveText("gespeicherte Antwort (Wiedergabe)");
    await expect(run.getByTestId("agent-summary")).toHaveText("7 von 13 Aussagen des Modells geprüft und übernommen");
    await expect(run.getByTestId("agent-claim")).toHaveCount(7);
    await expect(run.getByTestId("agent-refused")).toHaveText([
      "Aussage 3: nicht bestätigt. Nicht alle Prüfmodelle haben die Aussage mit der erforderlichen Sicherheit bestätigt.",
      "Aussage 4: nicht bestätigt. Nicht alle Prüfmodelle haben die Aussage mit der erforderlichen Sicherheit bestätigt.",
      "Aussage 6: nicht bestätigt. Das zweite Prüfmodell bewertet die Aussage als in den zitierten Passagen nur teilweise belegt.",
      "Aussage 8: zurückgehalten. Die Prüfung konnte die Begründung keiner Position sicher zuordnen.",
      "Aussage 11: zurückgehalten. Die Prüfung konnte diese Angabe anhand der amtlichen Belege nicht bestätigen.",
      "Aussage 12: zurückgehalten. Die Prüfung konnte die Begründung keiner Position sicher zuordnen.",
    ]);
    await expect(run.getByTestId("agent-mark-meaning").first()).toContainText("Danach hat das zweite Prüfmodell sie als vollständig belegt bewertet");
    await page.getByTestId("agent-panel").screenshot({ path: test.info().outputPath("mock-second-check-1368.png") });

    await run.getByTestId("agent-tools").locator("summary").click();
    const seen = ((await page.locator("body").textContent()) ?? "") + (await page.content());
    expect(seen).not.toMatch(/\b(luna|astra|jev|V1b)\b|gpt-|judge_partly/i);
    const withheld: string = SECOND_CHECK.claims[5].text;
    expect(withheld.length).toBeGreaterThan(60);
    const allowed = [
      (await page.getByTestId("position-1368.00").textContent()) ?? "",
      (await page.getByTestId("reason-panel").textContent()) ?? "", // the brief quotes the commentary's own words
    ].join("\n");
    await expectNoWordingOf(page, [withheld], allowed);
  });

  test("without a source check only the code-confirmed statement is shown, and the notice counts the others", async ({ page }) => {
    const run = await ask(page, "run_2_source_check_off");
    await expect(run.getByTestId("agent-claim")).toHaveCount(1);
    await expect(run.getByTestId("agent-mark")).toHaveText(["bestätigt (Code, Änderungsdokument S. 25)"]);
    await expect(run.getByTestId("agent-gate-notice")).toContainText("9 von 10 Aussagen sind nicht übernommen.");
    await expect(run.getByTestId("agent-refused")).toHaveCount(9);
    await page.getByTestId("agent-panel").screenshot({ path: test.info().outputPath("mock-gate-no-judges.png") });
  });

  test("nothing released: one sentence on the AI surface, the official line stays, no green headline", async ({ page }) => {
    const run = await ask(page, "nothing_released");
    await expect(run.getByTestId("agent-origin")).toHaveText("Mock-Antwort (Testdaten, nicht erzeugt)");
    await expect(run.getByTestId("official-line-4700.00")).toContainText("21.6 → 16.6");
    await expect(run.getByTestId("agent-nothing")).toHaveText("Keine Aussage wurde übernommen.");
    await expect(run.getByTestId("agent-nothing-meaning")).toHaveText(
      "Das Modell hat 5 Aussagen geschrieben, keine davon hat alle Prüfungen bestanden. Das sagt nichts darüber, ob sich etwas " +
        "geändert hat: Den Stand aus den amtlichen Dokumenten zeigt oben «Amtliche Änderung». Der Grund je Aussage steht unter " +
        "«Nicht übernommen».",
    );
    await expect(run.getByTestId("agent-headline")).toHaveCount(0);
    await expect(run.getByTestId("agent-refused").first()).toHaveText(
      "Aussage 1: nicht bestätigt. Die Zahl 52,5 steht in keiner der zitierten Passagen.",
    );
    await page.getByTestId("agent-panel").screenshot({ path: test.info().outputPath("mock-gate-nothing.png") });
  });

  test("a wrong section and a wrong passage are refused with their plain reason, and a date without a place is listed (#189)", async ({ page }) => {
    const run = await ask(page, "nothing_released");
    await expect(run.locator(":scope > *").first()).toHaveAttribute("data-testid", "agent-official");
    await expect(run.getByTestId("agent-refused").nth(3)).toHaveText(
      "Aussage 4: nicht bestätigt. Die Aussage nennt Abschnitt 2.5, die zitierte Passage steht in Abschnitt 2.4.",
    );
    await expect(run.getByTestId("agent-refused").nth(4)).toHaveText(
      "Aussage 5: nicht bestätigt. Die Zahlenprüfung konnte diese Angabe in der genannten Passage nicht bestätigen: 85.",
    );
    await run.getByTestId("agent-tools").locator("summary").click();
    await expect(run.getByTestId("agent-dates-without-place")).toHaveText(
      "Ohne Platz in der Ausgangsauswahl: 2026-07-01/p5/s2.4/3 (Gültigkeit der Änderung von 4700.00)",
    );
    await page.getByTestId("agent-panel").screenshot({ path: test.info().outputPath("mock-gate-address.png") });
  });
});
