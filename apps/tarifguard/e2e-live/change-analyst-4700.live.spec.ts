import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";

import { expect, type Page, test } from "@playwright/test";

import { AMENDMENT_SHA256, expectAuthenticRow, expectSameAfterRepaints, followLocalOriginal, readDisplayedPage, saveCandidates } from "./original-page";
import { expectComparisonOf, watchImports } from "./reported-comparison";

/**
 * The 4700.00 journey on a REAL installation (the standalone Compose stack: the real API, the real
 * BAG originals, the local model; no mock, no replay): the July 2026 edition is imported with one
 * click, 4700.00 «Auftragstaxe» shows «Taxpunkte: 21.6 → 16.6 TP», its official amendment opens on
 * page 25 of 210, the row of 4700.00 on that page is displayed pixel for pixel as the curated
 * reference screenshots show it, with the console's marks and without them, and the drawer's link
 * returns the amendment whose SHA-256 the manifest pins.
 *
 * Expected values are the BAG's own, never taken from the code under test: 21.6 → 16.6 TP read by
 * hand from the originals on 2026-12-01 (probe P02), page 25 of 210 from the amendment itself, the
 * picture of the row from reference screenshots a curator compared with the original (reference/,
 * original-page.ts) and the SHA-256 from data/manifests/bag-al.json. The import takes about 20
 * minutes on the CPU of a Docker VM. The visual check's controls and the control of which
 * comparison the page opens run without a live stack (e2e/original-page-control.spec.ts,
 * e2e/reported-comparison-control.spec.ts).
 *
 * A second test keeps 6107.35 as a control of the same import (Erhan, 2026-12-06): where the
 * import shows the position, its reason stays «zu prüfen» and the brief shows the sentence of
 * section 4.1 that carries the change by its content (his decision of 2026-12-03); the sentence and
 * the change SR 11.11 → SR 811.11 are the ones change-analyst.live.spec.ts already expects.
 *
 * A third test adds a mark to page 25 and removes it again, at 32 places, and asks the row to be
 * the reference each time: what the console draws on the row is drawn the same after a repaint.
 *
 *   ANALYST_E2E_URL=http://127.0.0.1:<port> npx playwright test -c playwright.analyst.config.ts \
 *     e2e-live/change-analyst-4700.live.spec.ts
 *
 * <port> is the console's: 3300 where deploy/docker-compose.analyst.yml runs with its defaults,
 * or the port ANALYST_CONSOLE_PORT names (3301 for the run of 2026-12-06). The test imports July
 * 2026 into the installation it is pointed at, where that edition is not imported yet.
 *
 * ANALYST_E2E_SHOTS names a folder for the screenshots, ANALYST_E2E_REPORT_4700 a file for the
 * run's record (the import's run ID, the page's reading, the served hash, the control's finding).
 * ANALYST_E2E_CANDIDATES names a folder the row is written to as it is displayed, as candidates
 * for the reference screenshots: a curator's step (reference/README.md). Such a run fails after
 * writing them, by design, and writes over no file.
 */

const MANIFEST = path.join(__dirname, "../../../data/manifests/bag-al.json");
const SHOTS = process.env.ANALYST_E2E_SHOTS;
const REPORT = process.env.ANALYST_E2E_REPORT_4700;
const CANDIDATES = process.env.ANALYST_E2E_CANDIDATES;

/** One part of the run's record; the journey starts the file, the control adds to it. */
function record(part: Record<string, unknown>, fresh = false): void {
  if (!REPORT) return;
  const before = !fresh && fs.existsSync(REPORT) ? JSON.parse(fs.readFileSync(REPORT, "utf8")) : {};
  fs.writeFileSync(REPORT, JSON.stringify({ ...before, ...part }, null, 1) + "\n");
}

/** The import job the installation reports last; null where none ran (a fresh installation). */
async function latestImport(page: Page) {
  const response = await page.request.get("/api/analyst/imports/latest");
  return response.status() === 404 ? null : await response.json();
}

/** The SHA-256 the manifest pins for the amendment of 1 July 2026: the file the reference
 * screenshots must be of and the drawer's link must serve. */
function pinnedAmendment(): string {
  const manifest = JSON.parse(fs.readFileSync(MANIFEST, "utf8"));
  const edition = manifest.editions.find((e: { effective_date: string }) => e.effective_date === "2026-07-01");
  return edition.documents.find((d: { kind: string }) => d.kind === "amendment_pdf").sha256;
}

async function save(page: Page, name: string, body?: Buffer): Promise<void> {
  if (!SHOTS) return;
  fs.mkdirSync(SHOTS, { recursive: true });
  if (body) fs.writeFileSync(path.join(SHOTS, name), body);
  else await page.screenshot({ path: path.join(SHOTS, name), fullPage: false });
}

test.setTimeout(3_600_000);

test("4700.00 on a real installation: July 2026 imported, 21.6 → 16.6 TP, 16.6 readable on the authentic page 25, the original's hash", async ({ page }) => {
  // A real API that serves the committed manifest: the mock states none.
  const health = await (await page.request.get("/api/analyst/health")).json();
  expect(health.manifest_sha256).toBe(createHash("sha256").update(fs.readFileSync(MANIFEST)).digest("hex"));

  // The reference screenshots are of the file the manifest pins for July 2026, and so must the link's be.
  const pinned = pinnedAmendment();
  expect(AMENDMENT_SHA256, "the reference screenshots are of another file than the manifest pins").toBe(pinned);

  // Import the edition of 1 July 2026 (one click; an installation that has it is not imported
  // again, and an import under way, started before this test, is awaited like its own).
  const seen = watchImports(page);
  const underway = (await latestImport(page))?.status === "running";
  await page.goto("/change-analyst");
  await expect(page.getByTestId("edition-2026-01-01")).toContainText("importiert ·");
  const start = page.getByTestId("import-start");
  const status = page.getByTestId("import-status");
  const began = Date.now();
  let awaited = underway;
  if (underway) {
    await expect(status).toBeVisible();
  } else if (await start.isVisible()) {
    await expect(page.getByTestId("edition-2026-07-01")).toContainText("freigegeben, nicht importiert");
    await expect(start).toHaveText("Fassung 1. Juli 2026 importieren");
    await save(page, "4700-01-vor-import.png");
    await start.click();
    await expect(status).toHaveText("läuft");
    awaited = true;
  }
  let imported: number | null = null;
  if (awaited) {
    await expect(status).not.toHaveText("läuft", { timeout: 3_500_000 });
    imported = Math.round((Date.now() - began) / 1000);
  }
  await expect(status).toHaveText(/^(erledigt|teilweise)$/);
  await expect(page.getByTestId("edition-2026-07-01")).toContainText("importiert ·");
  const job = await latestImport(page);
  expect(job.job_id).toMatch(/^imp-\d{8}T\d{6}Z-[0-9a-f]{8}$/);
  expect(job.edition).toBe("2026-07-01");
  // the page shows the import's comparison unasked only where it saw the import running itself:
  // an import under way before the page opened may be over when the page first asks
  const witnessed = await seen.sawRunning(job.job_id);
  const comparisonKey = await expectComparisonOf(page, job, witnessed);
  await save(page, "4700-02-import-fertig.png");

  // Search 4700.00 and open «Auftragstaxe».
  const comparison = page.getByTestId("comparison");
  await comparison.getByLabel("Position suchen").fill("4700.00");
  const row = comparison.getByTestId("row-4700.00");
  await expect(row).toContainText("Auftragstaxe");
  await row.getByRole("button", { name: "Position 4700.00 öffnen" }).click();
  const card = page.getByTestId("position-4700.00");
  await expect(card.getByRole("heading", { level: 2 })).toHaveText(/^4700\.00\s*Auftragstaxe$/);

  // The official value, from the comparison of the frozen records, in the frozen-value style.
  await expect(card.getByTestId("official-values").getByRole("listitem")).toHaveText(/^Taxpunkte:\s*21\.6 → 16\.6\s*TP$/);
  await expect(card.getByTestId("value-tax_points")).toHaveClass(/value-certified/);
  await card.scrollIntoViewIfNeeded();
  await save(page, "4700-03-auftragstaxe.png");

  // «Amtliche Änderung 1. Juli 2026, S. 25»: the page of the hash-checked original.
  const amendment = card.getByRole("listitem").filter({ hasText: "Amtliche Änderung 1. Juli 2026, S. 25" });
  await amendment.getByRole("button", { name: "Seite 25 zeigen" }).click();
  const viewer = page.getByTestId("viewer");
  await expect(viewer.getByTestId("viewer-page")).toHaveText("Seite 25 von 210");
  await expect(viewer.getByTestId("viewer-not-found")).toHaveCount(0);
  await expect(viewer.getByTestId("viewer-mark")).toHaveCount(3);

  // The row of 4700.00 as displayed, against the reference screenshots: pixel for pixel.
  const reading = await readDisplayedPage(page, viewer);
  await save(page, "4700-04-seite-25.png");
  await save(page, "4700-05-seite-25-zeile.png", reading.marks_shown);
  await save(page, "4700-05-seite-25-zeile-ohne-marken.png", reading.marks_hidden);
  if (CANDIDATES) saveCandidates(reading, CANDIDATES);
  // a run that writes candidates judges nothing: it would compare the row with itself
  expect(CANDIDATES, "the row was written as candidates for the reference screenshots: this run checked nothing").toBeUndefined();
  const original = await followLocalOriginal(page, viewer);
  record(
    {
      console: page.url(),
      api_version: health.api_version,
      manifest_sha256: health.manifest_sha256,
      // the import as the API's allow-list lets it out: counts, dates, section keys, error codes
      import: {
        run_id: job.job_id,
        edition: job.edition,
        status: job.status,
        created_at: job.created_at,
        finished_at: job.finished_at,
        seconds_waited_by_this_test: imported, // null: the edition was already imported
        report: job.report,
      },
      comparison_on_screen: comparisonKey,
      page: { renderer: reading.renderer, displayed: reading.page },
      original,
    },
    true,
  );
  expectAuthenticRow(reading);

  // «Original öffnen (lokal, hash-geprüft)»: the bytes served, hashed here, against the manifest's
  // entry of the amendment of July 2026.
  expect(original.href).toBe("/api/analyst/sources/" + pinned + "#page=25");
  expect(original).toMatchObject({ status: 200, content_type: "application/pdf", sha256: pinned });
});

test("control: 6107.35, where the import shows it, stays «zu prüfen» with the sentence of section 4.1", async ({ page }) => {
  await page.goto("/change-analyst");
  await expect(page.getByTestId("edition-2026-07-01")).toContainText("importiert ·");

  // Is the position among those of the import's comparison? Asked of the API, not of the list on
  // the page: a position the comparison holds must have its row, and only one it does not hold
  // leaves this control without a subject (skipped, by name).
  const job = await latestImport(page);
  const key = await expectComparisonOf(page, job, false); // a page opened after the import
  const stored = await (await page.request.get("/api/analyst/comparisons/" + key)).json();
  const codes = (stored.positions as { code: string }[]).map((p) => p.code);
  // the list is read as it is meant: it holds the journey's own position (else nothing is skipped)
  expect(codes, "the import's comparison does not list 4700.00").toContain("4700.00");
  const held = codes.includes("6107.35");
  if (!held) record({ control_6107_35: { shown: false } });
  test.skip(!held, "6107.35 is not among the positions of this import's comparison");
  const comparison = page.getByTestId("comparison");
  await comparison.getByLabel("Position suchen").fill("6107.35");
  const row = comparison.getByTestId("row-6107.35");
  await expect(row).toBeVisible();
  await row.getByRole("button", { name: "Position 6107.35 öffnen" }).click();
  const card = page.getByTestId("position-6107.35");

  // The official change: no value, the legal reference in the column Limitationen, corrected
  // from «SR 11.11» to «SR 811.11» and not the other way round.
  await expect(card.getByTestId("official-values")).toHaveCount(0);
  const change = card.getByTestId("text-change");
  await expect(change).toContainText("Limitationen");
  const before = change.locator("p").filter({ hasText: /^\s*vorher:/ });
  const after = change.locator("p").filter({ hasText: /^\s*nachher:/ });
  await expect(before).toContainText("SR 11.11");
  await expect(after).toContainText("SR 811.11");
  await expect(after).not.toContainText("SR 11.11");

  // The reason stays to check, and the brief shows the sentence that carries the change by content.
  const status = card.getByTestId("reason-status");
  await expect(status.locator("span").first()).toHaveText("zu prüfen");
  await expect(status).toContainText("«811.11»");
  await expect(card.getByTestId("no-commentary")).toContainText("über ihren Inhalt");
  const sentence = card
    .getByTestId("content-evidence")
    .getByRole("listitem")
    .filter({ hasText: "In einigen Positionen fehlte in der deutschen Fassung die Ziffer 8" });
  await expect(sentence).toHaveCount(1);
  await expect(sentence).toContainText("Abschnitt 4.1");
  await expect(sentence.getByTestId("evidence-match")).toHaveText(
    "beschreibt die Änderung über ihren Inhalt («811.11»), nennt die Position nicht",
  );
  await card.scrollIntoViewIfNeeded();
  await save(page, "4700-06-kontrolle-6107.png");
  record({
    control_6107_35: {
      shown: true,
      before: await before.innerText(),
      after: await after.innerText(),
      reason_status: await status.innerText(),
      sentence: await sentence.locator("blockquote").innerText(),
      match: await sentence.getByTestId("evidence-match").innerText(),
    },
  });
});

test("4700.00 on a real installation: the row is the reference again after each repaint, a mark added and removed", async ({ page }) => {
  // the way of the journey above to page 25, on a page opened after the import
  await page.goto("/change-analyst");
  await expect(page.getByTestId("edition-2026-07-01")).toContainText("importiert ·");
  await expectComparisonOf(page, await latestImport(page), false);
  const comparison = page.getByTestId("comparison");
  await comparison.getByLabel("Position suchen").fill("4700.00");
  await comparison.getByTestId("row-4700.00").getByRole("button", { name: "Position 4700.00 öffnen" }).click();
  const card = page.getByTestId("position-4700.00");
  await card.scrollIntoViewIfNeeded();
  const amendment = card.getByRole("listitem").filter({ hasText: "Amtliche Änderung 1. Juli 2026, S. 25" });
  await amendment.getByRole("button", { name: "Seite 25 zeigen" }).click();
  const viewer = page.getByTestId("viewer");
  await expect(viewer.getByTestId("viewer-page")).toHaveText("Seite 25 von 210");
  await expect(viewer.getByTestId("viewer-mark")).toHaveCount(3);

  // what the console draws on the row is drawn the same every time: else the exact comparison
  // would refuse the authentic page whenever something repainted it before the row is read
  const repaints = await expectSameAfterRepaints(page, viewer);
  record({ repaints: { checked: repaints, differing: 0 } });
});
