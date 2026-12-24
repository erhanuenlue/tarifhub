import { readFileSync } from "node:fs";
import path from "node:path";

import { expect, type Locator, type Page, test } from "@playwright/test";

/**
 * Change Analyst journey against the MOCK Analyst API (tests/mock-analyst.mjs, answers captured
 * from the real API: a brief, and a real import of July 2026 replayed through the current code
 * with its comparison and four position briefs). It checks the console's half of the contract in
 * CI: the page, the BFF proxy, the import panel, the comparison overview, the drawer, the states,
 * and Erhan's decisions of 2026-12-03: every model assignment on the labelled AI surface, the
 * deterministic brief and the model's reading kept apart, German labels only. Expected texts are
 * the fixture's, read by hand, never computed with the code under test. The same journey against
 * the real API, the real BAG originals and the local model is e2e-live/; this mocked run is never
 * reported as it.
 */
const IMPORT = JSON.parse(readFileSync(path.join(__dirname, "../tests/fixtures/analyst-comparison.json"), "utf8"));
const SUMMARY = IMPORT.view.comparison.summary;
const RAW = /\b(documented|described|not_found|conflicting|mixed)\b/;

/** Opens the page; the first test imports July 2026 (the mock keeps its state across tests). */
async function openComparison(page: Page): Promise<Locator> {
  await page.goto("/change-analyst/vergleichsarm");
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
  const comparison = page.getByTestId("comparison");
  await expect(comparison.getByTestId("coverage-summary")).toContainText(String(SUMMARY.affected));
  return comparison;
}

/** Every badge sits on a labelled AI surface whose label the browser renders (counted first, so
 * the check cannot pass on an empty page). */
async function expectAiLabelled(badges: Locator, count: number) {
  await expect(badges).toHaveCount(count);
  const unlabelled = await badges.evaluateAll(
    (els) =>
      els.filter((el) => {
        const surface = el.closest(".ai-content");
        return !surface || !getComputedStyle(surface, "::before").content.includes("AI-generated");
      }).length,
  );
  expect(unlabelled).toBe(0);
}

/** What a visitor reads in one agent run outside every labelled AI surface. */
async function textOutsideAiSurfaces(run: Locator): Promise<string> {
  return run.evaluate((el) => {
    const copy = el.cloneNode(true) as HTMLElement;
    copy.querySelectorAll(".ai-content").forEach((surface) => surface.remove());
    return copy.textContent ?? "";
  });
}

test("change analyst (mocked API): import, the reasons on the AI surface, 4700.00, its sources and roles", async ({ page }) => {
  const comparison = await openComparison(page);
  await expect(page.getByTestId("step-reading")).toContainText("Modellaufrufe");
  // 2026-12-03: after the import on this page the ad-hoc pair is the newest two
  await expect(page.getByLabel("Von Fassung")).toHaveValue("2026-01-01");
  await expect(page.getByLabel("Bis Fassung")).toHaveValue("2026-07-01");
  const rows = comparison.getByTestId("positions").locator("tbody tr");
  await expect(rows).toHaveCount(174);
  await expect(page.getByTestId("comparison-outdated")).toHaveCount(0); // the fixture's comparison is current

  // The totals: positions and changes per status, the model's assignment, labelled as such.
  const totals = comparison.getByTestId("reason-totals");
  await expect(totals).toContainText("KI-Zuordnung");
  const total = (status: string) => totals.getByTestId("reason-total-" + status);
  await expect(total("documented").getByTestId("reason-badge")).toHaveText("Grund genannt");
  await expect(total("documented")).toContainText("160 Positionen · 172 Änderungen");
  await expect(total("described").getByTestId("reason-badge")).toHaveText("beschrieben, Grund nicht genannt");
  await expect(total("described")).toContainText("12 Positionen · 14 Änderungen");
  await expect(total("not_found").getByTestId("reason-badge")).toHaveText("nicht im Kommentar gefunden");
  await expect(total("not_found")).toContainText("1 Position · 1 Änderung");
  await expect(total("mixed").getByTestId("reason-badge")).toHaveText("gemischt");
  await expect(total("mixed")).toContainText("1 Position");
  await expectAiLabelled(totals.getByTestId("reason-badge"), 6);

  // Each row's reason status sits on its own labelled AI surface; a mixed row shows its counts.
  await expectAiLabelled(comparison.getByTestId("positions").getByTestId("reason-badge"), 174);
  await expect(comparison.getByTestId("row-6500.56").getByTestId("reason-badge")).toHaveText(
    "gemischt: 1 Grund genannt · 1 beschrieben",
  );
  await expect(comparison.getByTestId("row-1474.10").getByTestId("reason-badge")).toHaveText("beschrieben, Grund nicht genannt");
  await expect(comparison.getByTestId("row-1474.10")).toContainText("2 Änderungen");

  // The filter offers every status, German only.
  const filter = comparison.getByLabel("Filter Begründung");
  expect(await filter.evaluate((el) => getComputedStyle(el.closest(".ai-content")!, "::before").content)).toContain("AI-generated");
  await expect(filter.locator("option")).toHaveText([
    "alle",
    "Grund genannt (160)",
    "beschrieben, Grund nicht genannt (12)",
    "nicht im Kommentar gefunden (1)",
    "widersprüchlich (0)",
    "nicht gelesen (0)",
    "gemischt (1)",
  ]);
  await filter.selectOption("described");
  await expect(rows).toHaveCount(12);
  await filter.selectOption("mixed");
  await expect(rows).toHaveCount(1);
  await filter.selectOption("not_found");
  await expect(rows).toHaveCount(1);
  await filter.selectOption("all");
  await expect(rows).toHaveCount(174);
  expect(await comparison.innerText()).not.toMatch(RAW);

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

  // The deterministic brief names the commentary sentence of section 2.4 by the designation.
  const designation = p4700.getByRole("listitem").filter({ hasText: "In diesem Zusammenhang empfiehlt der Runde Tisch Kostendämpfung" });
  await expect(designation).toHaveCount(1);
  await expect(designation).toContainText("Abschnitt 2.4");
  await expect(designation.getByTestId("evidence-match")).toHaveText("nennt die Bezeichnung");
  await expect(p4700.locator(".ai-content")).toHaveCount(0);

  // The model's reading: one labelled AI surface, the header with its status and counts on it.
  const reason = page.getByTestId("reason-panel");
  const ai = reason.locator(".ai-content");
  await expect(ai).toBeVisible();
  expect(await ai.evaluate((el) => getComputedStyle(el, "::before").content)).toContain("AI-generated");
  const header = reason.getByTestId("reason-header");
  await expect(header.getByTestId("reason-badge")).toHaveText("Grund genannt");
  await expect(header.getByTestId("reason-counts")).toHaveText("1 Änderung: 1 Grund genannt");
  // Every reason status on the page (the filtered row, the totals, the panel) carries the label.
  await expectAiLabelled(page.getByTestId("reason-badge"), 1 + 6 + 2);

  // The roles: the direct reason apart from the background and the validity.
  const change = reason.getByTestId("reason-change");
  await expect(change).toHaveCount(1);
  const direct = change.getByTestId("role-reasons");
  await expect(direct).toContainText("Grund laut Modell");
  await expect(direct.locator("blockquote")).toHaveText([
    /^Der Runde Tisch zur Kostendämpfung im Gesundheitswesen hat empfohlen/,
    /^Nach Anhörung des Ausschusses Analysenliste/,
  ]);
  await expect(direct.getByTestId("quote-rule").first()).toHaveText("Regel: nennt einen Grund («empfohlen»)");
  await expect(change.getByTestId("role-background")).toContainText("Hintergrund");
  await expect(change.getByTestId("role-background")).toContainText("Mit sinkenden Geburtenzahlen steigen die Kosten");
  await expect(change.getByTestId("role-validity")).toContainText("Gültigkeit");
  await expect(change.getByTestId("role-validity")).toContainText("Diese Änderung tritt per 1. Juli 2026 in Kraft.");
  await expect(direct).not.toContainText("Mit sinkenden Geburtenzahlen");
  expect(await reason.innerText()).not.toMatch(RAW);

  // A quoted sentence opens its page in the commentary original.
  await direct.getByRole("button", { name: "Stelle zeigen" }).first().click();
  await expect(viewer.getByTestId("viewer-page")).toBeVisible();
  await viewer.getByRole("button", { name: "Schliessen" }).click();
});

test("6107.35: the official text change, the sentence that carries it by content, the agent's denials not taken over", async ({ page }) => {
  const comparison = await openComparison(page);
  await comparison.getByTestId("example-6107.35").click();

  // The official change, from the records: no value changed, the legal reference did.
  const p6107 = page.getByTestId("position-6107.35");
  const textChange = p6107.getByTestId("text-change");
  await expect(textChange).toContainText("Limitationen");
  await expect(textChange).toContainText("SR 11.11");
  await expect(textChange).toContainText("SR 811.11");
  await expect(p6107.getByTestId("official-values")).toHaveCount(0);
  await expect(p6107.getByTestId("open-workbook-2026-01-01")).toBeVisible();
  await expect(p6107.getByTestId("open-workbook-2026-07-01")).toBeVisible();

  // The deterministic brief: no sentence names 6107.35, one carries its change by content.
  const none = p6107.getByTestId("no-commentary");
  await expect(none).toContainText("Kein Satz des Kommentars nennt diese Position mit Nummer oder Bezeichnung.");
  await expect(none).toContainText("über ihren Inhalt");
  const content = p6107.getByTestId("content-evidence").getByRole("listitem");
  await expect(content).toHaveCount(1);
  await expect(content.locator("blockquote")).toHaveText(/^In einigen Positionen fehlte in der deutschen Fassung die Ziffer 8/);
  await expect(content.getByTestId("evidence-match")).toHaveText(
    "beschreibt die Änderung über ihren Inhalt («811.11»), nennt die Position nicht",
  );
  await expect(content).toContainText("Abschnitt 4.1");
  await expect(p6107.locator(".ai-content")).toHaveCount(0);
  await content.getByRole("button", { name: "Stelle zeigen" }).click();
  const viewer = page.getByTestId("viewer");
  await expect(viewer).toContainText("BAG-Kommentar, Satz über den Inhalt der Änderung");
  await expect(viewer.getByTestId("viewer-page")).toHaveText(/^Seite 8 von \d+$/);
  await viewer.getByRole("button", { name: "Schliessen" }).click();

  // The model's reading: a direct reason, linked by the content of the change.
  const reason = page.getByTestId("reason-panel");
  await expect(reason.getByTestId("reason-header").getByTestId("reason-badge")).toHaveText("Grund genannt");
  const change = reason.getByTestId("reason-change");
  await expect(change).toHaveCount(1);
  await expect(change.getByTestId("linked-by")).toHaveText(
    "der Abschnitt nennt die Position nicht; verknüpft über den Inhalt der Änderung («811.11»)",
  );
  await expect(change.getByTestId("role-reasons")).toContainText("Grund laut Modell");
  await expect(change.getByTestId("role-statements")).toContainText("Beschreibt die Änderung");
  for (const role of ["role-reasons", "role-statements"]) {
    await expect(change.getByTestId(role).locator("blockquote")).toHaveText([
      /^In einigen Positionen fehlte in der deutschen Fassung die Ziffer 8/,
    ]);
  }

  // The agent (the recorded false denial of run ca-20261202T215758Z-a8f4735f, re-checked).
  await page.getByTestId("agent-start").click();
  await expect(page.getByTestId("agent-loading")).toBeVisible();
  await expect(page.getByTestId("agent-run")).toBeVisible();
  await expect(page.getByTestId("agent-searches")).toBeVisible();
  await expect(page.getByTestId("agent-searches")).toHaveText("Suchen: Modell 0, Dienst 1 von 2");
  // the mock replays a stored run: never shown as checked now (#176)
  await expect(page.getByTestId("agent-checks-ran")).toHaveText(
    "Gespeicherte Antwort: die Prüfergebnisse sind die aufgezeichneten; bei der Wiedergabe lief keine Prüfung neu.",
  );
  // #182: the official state first, then nothing of this answer: its two denials contradict the
  // brief, its two other statements cite no passage
  await expect(page.getByTestId("official-line-6107.35")).toContainText("Taxpunkte unverändert; veröffentlichter Text geändert (Limitationen)");
  await expect(page.getByTestId("agent-summary")).toHaveText("0 von 4 Aussagen des Modells geprüft und übernommen");
  await expect(page.getByTestId("agent-claim")).toHaveCount(0);
  await expect(page.getByTestId("agent-headline")).toHaveCount(0);
  await expectAiLabelled(page.getByTestId("agent-nothing"), 1);
  await expect(page.getByTestId("agent-refused")).toHaveText([
    "Aussage 1: zurückgehalten. Die Prüfung konnte diese Angabe anhand der amtlichen Belege nicht bestätigen.",
    "Aussage 2: zurückgehalten. Die Prüfung konnte diese Angabe anhand der amtlichen Belege nicht bestätigen.",
    "Aussage 3: zurückgehalten. Die Aussage zitiert keine Passage.",
    "Aussage 4: zurückgehalten. Die Aussage zitiert keine Passage.",
  ]);
  await expect(page.getByTestId("agent-panel")).not.toContainText("keine Belege dafür");
  await expect(page.getByTestId("agent-unrelated-citations")).toHaveCount(0);
  await page.getByTestId("agent-tools").locator("summary").click();
  await expect(page.getByTestId("agent-follow-ups")).toHaveText("Nachsuche des Dienstes: 1");
  await expect(page.getByTestId("agent-search-source")).toContainText("Passagen-Index");
});

test("4700.00: a claimed effective date is checked against the brief's edition (synthetic answer)", async ({ page }) => {
  // January to July 2026: the brief applies the change of 4700.00 from the July edition. The answer
  // is hand-written (tests/fixtures/analyst-dates.json); its check is the service's own.
  const comparison = await openComparison(page);
  await comparison.getByLabel("Position suchen").fill("4700.00");
  await comparison.getByTestId("row-4700.00").click();
  await page.getByTestId("agent-start").click();
  await expect(page.getByTestId("agent-run-id")).toHaveText("Lauf synthetisch-4700.00");
  await expect(page.getByTestId("agent-summary")).toHaveText("1 von 3 Aussagen des Modells geprüft und übernommen");
  await expect(page.getByTestId("agent-refused")).toHaveText([
    // true of the one passage it cites (2.4/1 names the Auftragstaxe, no number); until #207 «Widerspricht den amtlichen Belegen»
    "Aussage 1: zurückgehalten. Die Angaben 4700.00 · 21.6 · 16.6 und 1 weitere stehen in keiner der zitierten Passagen.",
    "Aussage 3: zurückgehalten. Die Prüfung konnte die zitierten Passagen nicht der genannten Position zuordnen.",
  ]);
  await expect(page.getByTestId("agent-run")).not.toContainText("1. Januar 2026"); // the wrong date is nowhere
  // the supported date stays shown, on the labelled AI surface
  const claims = page.getByTestId("agent-claim");
  await expect(claims).toHaveCount(1);
  await expect(claims.first()).toContainText("Die Senkung der Position 4700.00 tritt per 1. Juli 2026 in Kraft.");
  await expectAiLabelled(claims, 1);
});

test("1474.10: two changes described without a reason, one linked by the sentence before", async ({ page }) => {
  const comparison = await openComparison(page);
  await comparison.getByLabel("Position suchen").fill("1474.10");
  const rows = comparison.getByTestId("positions").locator("tbody tr");
  await expect(rows).toHaveCount(1);
  await expect(rows.first().getByTestId("reason-badge")).toHaveText("beschrieben, Grund nicht genannt");
  await expect(rows.first()).toContainText("2 Änderungen");
  await rows.first().click();

  const reason = page.getByTestId("reason-panel");
  const header = reason.getByTestId("reason-header");
  await expect(header.getByTestId("reason-badge")).toHaveText("beschrieben, Grund nicht genannt");
  await expect(header.getByTestId("reason-counts")).toHaveText("2 Änderungen: 2 beschrieben, Grund nicht genannt");
  await expect(reason.getByTestId("reason-change")).toHaveCount(2);
  const cumulation = reason.getByTestId("reason-change").filter({ hasText: "Spalte Kumulierbarkeit" });
  await expect(cumulation.getByTestId("reason-badge")).toHaveText("beschrieben, Grund nicht genannt");
  const described = cumulation.getByTestId("role-statements");
  await expect(described).toContainText("Beschreibt die Änderung");
  await expect(described.locator("blockquote")).toHaveText([/^Sie ist auch nicht mit der Position 1474\.10/]);
  await expect(described.getByTestId("open-reason-statements-2.1-S11")).toBeVisible();
  await expect(cumulation.getByTestId("linked-by")).toHaveText(
    "der Satz nennt die Position; die geänderte Nummer «1779.00» steht im Satz davor",
  );
  await expect(cumulation.getByTestId("role-reasons")).toHaveCount(0);
  await expect(cumulation).not.toContainText("Grund laut Modell");
});

test("the ad-hoc brief: a payload of before 2026-12-03 still renders, an unknown position is refused", async ({ page }) => {
  await openComparison(page);
  await page.getByTestId("adhoc").locator("summary").click();
  await page.getByLabel("Positionen").fill("6107.35");
  await page.getByRole("button", { name: "Brief erstellen" }).click();
  const p6107 = page.getByTestId("adhoc-brief").getByTestId("position-6107.35");
  await expect(p6107.getByTestId("no-commentary")).toHaveText("Kein Satz des Kommentars nennt diese Position mit Nummer oder Bezeichnung.");
  await expect(p6107.getByTestId("content-evidence")).toHaveCount(0);
  // Its agent run was recorded before the searches were counted: no budget is made up.
  await page.getByTestId("agent-start").click();
  await expect(page.getByTestId("agent-searches")).toHaveText("Suchen: Modell 0, Dienst 1");

  await page.getByLabel("Positionen").fill("9999.99");
  await page.getByRole("button", { name: "Brief erstellen" }).click();
  await expect(page.getByTestId("adhoc-error")).toContainText("Auswahl nicht möglich");
});

test("6107.35: no wording of a statement that was not taken over is anywhere on the page", async ({ page }) => {
  // Issue #182 (before it, #102 item 1: such statements were shown, on an AI surface). The recorded
  // false denial (run ca-20261202T215758Z-a8f4735f): the page names it and says why, without it.
  const comparison = await openComparison(page);
  await comparison.getByTestId("example-6107.35").click();
  await page.getByTestId("agent-start").click();
  const run = page.getByTestId("agent-run");
  await expect(run.getByTestId("agent-refused")).toHaveCount(4);
  const refused = run.getByTestId("agent-not-released");
  expect(await refused.evaluate((el) => el.closest(".ai-content"))).toBeNull();
  await run.getByTestId("agent-tools").locator("summary").click();
  const html = await page.content();
  for (const words of ["Es gibt keine Belege dafür", "Die Passagen erwähnen keine Änderung", "Die Passagen belegen keine Verbindung"]) {
    expect(html).not.toContain(words);
  }
});

test("6107.35: the official line of a text change shows the edition's date and asks for its amendment page", async ({ page }) => {
  // Issue #199, MOCK API: the mock answers "found" for every page it does not know, so this proves
  // which document and page the button asks for, not that the position stands there (e2e-live/ does).
  const comparison = await openComparison(page);
  await comparison.getByTestId("example-6107.35").click();
  await page.getByTestId("agent-start").click();
  const run = page.getByTestId("agent-run");
  await expect(run.getByTestId("agent-claim")).toHaveCount(0); // the run releases no statement
  await expect(run.locator(":scope > *").first()).toHaveAttribute("data-testid", "agent-official");
  const line = run.getByTestId("official-line-6107.35");
  await expect(line).toHaveText(
    "Position 6107.35:Taxpunkte unverändert; veröffentlichter Text geändert (Limitationen), Wortlaut vorher und nachher im Brief oben; gültig ab 1. Juli 2026 (Stichtag der Fassung)Änderungsdokument S. 28 öffnen",
  );
  await expect(line).not.toContainText("in Kraft");
  await page.getByTestId("agent-panel").screenshot({ path: test.info().outputPath("mock-official-date-6107.35.png") });

  const asked = page.waitForRequest((r) => /\/api\/analyst\/sources\/[0-9a-f]{64}\/pages\/\d+(\?|$)/.test(r.url()));
  await line.getByRole("button", { name: "Änderungsdokument S. 28 öffnen" }).click();
  expect(new URL((await asked).url()).pathname).toMatch(/\/sources\/ea19b151[0-9a-f]{56}\/pages\/28$/);
  await expect(page.getByTestId("viewer").getByTestId("viewer-page")).toHaveText(/^Seite 28 von \d+$/);
});

test("the ad-hoc brief's answer without a source check: the official lines of its positions, no statement of the model", async ({ page }) => {
  // The answer recorded for the ad-hoc brief (analyst-brief.json, 2 December 2026) had no source
  // check, and the code confirms none of its three long statements: none is shown (#182).
  await openComparison(page);
  await page.getByTestId("adhoc").locator("summary").click();
  await page.getByLabel("Positionen").fill("4700.00, 6107.35");
  await page.getByRole("button", { name: "Brief erstellen" }).click();
  await page.getByTestId("agent-start").click();
  const run = page.getByTestId("agent-run");
  await expect(run.getByTestId("official-line-4700.00")).toContainText("Taxpunkte 21.6 → 16.6");
  await expect(run.getByTestId("official-line-6107.35")).toContainText("Taxpunkte unverändert");
  await expect(run.getByTestId("agent-gate-notice")).toHaveText(
    "Die Quellenprüfung lief nicht (kein Schlüssel für die Prüfmodelle). Übernommen ist nur, was der Code am amtlichen Änderungsdokument bestätigt; 3 von 3 Aussagen sind nicht übernommen.",
  );
  // one AI surface with the run's text, and the run's own label (LIVE or GESPEICHERT) on another
  await expect(run.locator(".ai-content:not(:has([data-testid=run-label]))")).toHaveCount(1);
  await expect(run.getByTestId("run-label")).toHaveAttribute("data-origin", "GESPEICHERT");
  await expectAiLabelled(run.getByTestId("agent-nothing"), 1);
  await expect(run.getByTestId("agent-claim")).toHaveCount(0);
  await expect(run.getByTestId("agent-headline")).toHaveCount(0);
});

test("1368.00: what the model asked its own search for is shown only on a labelled AI surface", async ({ page }) => {
  // The rule of issue #102, item 1, at another place of the panel. A synthetic run
  // (tests/fixtures/analyst-search.json, no model call): after the service's follow-up the model
  // asks for one search of its own. Its search terms are the model's words, generated text, so they
  // sit on a labelled AI surface; what it said it was seeking is a sentence no check reads, so the
  // API leaves it out (#182). The service's follow-up
  // of the same run is its own and stays outside.
  const comparison = await openComparison(page);
  await comparison.getByLabel("Position suchen").fill("1368.00");
  await comparison.getByTestId("row-1368.00").click();
  await page.getByTestId("agent-start").click();
  const run = page.getByTestId("agent-run");
  await expect(run.getByTestId("agent-run-id")).toHaveText("Lauf synthetisch-modellsuche");
  await expect(run.getByTestId("agent-searches")).toHaveText("Suchen: Modell 1, Dienst 1 von 2");
  const tools = run.getByTestId("agent-tools");
  await tools.locator("summary").click();
  const asked = ["Neugeborenen-Screening Tarif"];
  for (const words of asked) {
    await expect(tools.getByText(words)).toBeVisible();
    await expectAiLabelled(tools.getByText(words), 1);
  }
  const outside = await textOutsideAiSurfaces(run);
  for (const words of asked) expect(outside).not.toContain(words);
  await expect(run).not.toContainText("Begründung der Tarifanpassung");
  expect(outside).toContain("1368.00: «1368.00» brachte keine Stelle, die die Position nennt");
});

test("6107.35: the service's own search is shown outside the AI surface, and a run without a search of the model adds none", async ({ page }) => {
  // Control of the test above. In the recorded run of 6107.35 (ca-20261202T215758Z-a8f4735f) the
  // service searched once and the model not at all. The service's search is deterministic, not
  // model output: the run's tool calls render as before, with no AI surface among them.
  const comparison = await openComparison(page);
  await comparison.getByTestId("example-6107.35").click();
  await page.getByTestId("agent-start").click();
  const run = page.getByTestId("agent-run");
  await expect(run.getByTestId("agent-searches")).toHaveText("Suchen: Modell 0, Dienst 1 von 2");
  const tools = run.getByTestId("agent-tools");
  await tools.locator("summary").click();
  await expect(tools.getByTestId("agent-follow-ups")).toHaveText("Nachsuche des Dienstes: 1");
  await expect(
    tools.getByText("6107.35: «6107.35» brachte keine Stelle, die die Position nennt", { exact: true }),
  ).toBeVisible();
  await expect(tools.getByText("Suchen des Modells: 0", { exact: true })).toBeVisible();
  await expect(tools.locator(".ai-content")).toHaveCount(0);
});

test("erneut importieren: the page shows the comparison the import built; a position it lacks is closed", async ({ page }) => {
  // 2026-12-03: after a re-import the page kept showing the earlier comparison
  const comparison = await openComparison(page);
  await comparison.getByLabel("Position suchen").fill("1474.10");
  await comparison.getByTestId("row-1474.10").click();
  await expect(page.getByTestId("position-1474.10")).toBeVisible();
  await page.getByTestId("import-again").click();
  await expect(page.getByTestId("import-status")).toHaveText("läuft");
  await expect(page.getByTestId("import-status")).toHaveText("erledigt", { timeout: 15_000 });
  const picker = page.getByLabel("Gespeicherter Vergleich");
  await expect(picker).toHaveValue(/^00000000/);
  await expect(page.getByTestId("comparison-outdated")).toHaveCount(0);
  // the new comparison (of the mock) has no 1474.10: closed, never requested
  await expect(page.getByTestId("position-1474.10")).toHaveCount(0);
  await expect(page.getByTestId("error")).toHaveCount(0);
  await expect(page.getByTestId("loading")).toHaveCount(0);
  await comparison.getByLabel("Position suchen").fill("4700.00");
  await comparison.getByTestId("row-4700.00").click();
  await expect(page.getByTestId("position-4700.00")).toBeVisible();
  // the earlier derivation stays listed and says so when chosen
  await picker.selectOption({ index: 1 });
  await expect(page.getByTestId("comparison-outdated")).toBeVisible();
  await expect(page.getByTestId("position-4700.00")).toHaveCount(0);
});

test("a repeat import that changes nothing keeps the open position and its agent's answer", async ({ page }) => {
  const comparison = await openComparison(page);
  await comparison.getByLabel("Position suchen").fill("6107.35");
  await comparison.getByTestId("row-6107.35").click();
  await page.getByTestId("agent-start").click();
  await expect(page.getByTestId("agent-run")).toBeVisible();
  await page.getByTestId("import-again").click();
  await expect(page.getByTestId("import-status")).toHaveText("läuft");
  await expect(page.getByTestId("import-status")).toHaveText("erledigt", { timeout: 15_000 });
  await expect(page.getByTestId("position-6107.35")).toBeVisible();
  await expect(page.getByTestId("agent-run")).toBeVisible();
});

test("every position opens from the keyboard", async ({ page }) => {
  // 2026-12-03: the rows opened only on a mouse click
  const comparison = await openComparison(page);
  await comparison.getByLabel("Position suchen").fill("1368.00");
  await comparison.getByRole("button", { name: "Position 1368.00 öffnen" }).focus();
  await page.keyboard.press("Enter");
  await expect(page.getByTestId("position-1368.00")).toBeVisible();
});
