import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";

import { expect, type Page, test } from "@playwright/test";

import { AMENDMENT_SHA256, expectAuthenticRow, followLocalOriginal, readDisplayedPage } from "./original-page";

/**
 * The 4700.00 journey on a REAL installation (the standalone Compose stack: the real API, the real
 * BAG originals, the local model; no mock, no replay): the July 2026 edition is imported with one
 * click, 4700.00 «Auftragstaxe» shows «Taxpunkte: 21.6 → 16.6 TP», its official amendment opens on
 * page 25 of 210, the value 16.6 can be read in the row of 4700.00 on the authentic page, and the
 * drawer's link returns the amendment whose SHA-256 the manifest pins.
 *
 * Expected values are the BAG's own, never taken from the code under test: 21.6 → 16.6 TP read by
 * hand from the originals on 2026-12-01 (probe P02), page 25 of 210 from the amendment itself, the
 * picture of the page from a crop of the hash-verified file (reference/, original-page.ts) and the
 * SHA-256 from data/manifests/bag-al.json. The import takes about 20 minutes on the CPU of a
 * Docker VM. The visual check's negative control runs without a live stack
 * (e2e/original-page-control.spec.ts).
 *
 * A second test keeps 6107.35 as a control of the same import (Erhan, 2026-12-06): where the
 * import shows the position, its reason stays «zu prüfen» and the brief shows the sentence of
 * section 4.1 that carries the change by its content (his decision of 2026-12-03); the sentence and
 * the change SR 11.11 → SR 811.11 are the ones change-analyst.live.spec.ts already expects.
 *
 *   ANALYST_E2E_URL=http://127.0.0.1:3301 npx playwright test -c playwright.analyst.config.ts \
 *     e2e-live/change-analyst-4700.live.spec.ts
 *
 * ANALYST_E2E_SHOTS names a folder for the screenshots, ANALYST_E2E_REPORT_4700 a file for the
 * run's record (the import's run ID, the page's reading, the served hash, the control's finding).
 */

const MANIFEST = path.join(__dirname, "../../../data/manifests/bag-al.json");
const SHOTS = process.env.ANALYST_E2E_SHOTS;
const REPORT = process.env.ANALYST_E2E_REPORT_4700;

/** One part of the run's record; the journey starts the file, the control adds to it. */
function record(part: Record<string, unknown>, fresh = false): void {
  if (!REPORT) return;
  const before = !fresh && fs.existsSync(REPORT) ? JSON.parse(fs.readFileSync(REPORT, "utf8")) : {};
  fs.writeFileSync(REPORT, JSON.stringify({ ...before, ...part }, null, 1) + "\n");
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

  // Import the edition of 1 July 2026 (one click; an installation that has it is not imported again).
  await page.goto("/change-analyst");
  await expect(page.getByTestId("edition-2026-01-01")).toContainText("importiert ·");
  const start = page.getByTestId("import-start");
  let imported: number | null = null;
  if (await start.isVisible()) {
    await expect(page.getByTestId("edition-2026-07-01")).toContainText("freigegeben, nicht importiert");
    await expect(start).toHaveText("Fassung 1. Juli 2026 importieren");
    await save(page, "4700-01-vor-import.png");
    const began = Date.now();
    await start.click();
    await expect(page.getByTestId("import-status")).toHaveText("läuft");
    await expect(page.getByTestId("import-status")).not.toHaveText("läuft", { timeout: 3_500_000 });
    imported = Math.round((Date.now() - began) / 1000);
  }
  await expect(page.getByTestId("import-status")).toHaveText(/^(erledigt|teilweise)$/);
  await expect(page.getByTestId("edition-2026-07-01")).toContainText("importiert ·");
  const job = await (await page.request.get("/api/analyst/imports/latest")).json();
  expect(job.job_id).toMatch(/^imp-\d{8}T\d{6}Z-[0-9a-f]{8}$/);
  expect(job.edition).toBe("2026-07-01");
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

  // The page as displayed, against the crop of the authentic file: 16.6 in the row of 4700.00.
  const reading = await readDisplayedPage(page, viewer);
  await save(page, "4700-04-seite-25.png");
  await save(page, "4700-05-seite-25-zeile.png", reading.displayed);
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
      page: { ...reading, displayed: undefined },
      original,
    },
    true,
  );
  expectAuthenticRow(reading);

  // «Original öffnen (lokal, hash-geprüft)»: the bytes served, hashed here, against the manifest.
  expect(original.href).toMatch(new RegExp("^/api/analyst/sources/" + AMENDMENT_SHA256 + "#page=25$"));
  expect(original).toMatchObject({ status: 200, content_type: "application/pdf", sha256: AMENDMENT_SHA256 });
});

test("control: 6107.35, where the import shows it, stays «zu prüfen» with the sentence of section 4.1", async ({ page }) => {
  await page.goto("/change-analyst");
  await expect(page.getByTestId("edition-2026-07-01")).toContainText("importiert ·");

  // Is the position among those the import shows? The comparison is loaded once 4700.00 is found.
  const comparison = page.getByTestId("comparison");
  const search = comparison.getByLabel("Position suchen");
  await search.fill("4700.00");
  await expect(comparison.getByTestId("row-4700.00")).toBeVisible();
  await search.fill("6107.35");
  await expect(comparison.getByTestId("row-4700.00")).toHaveCount(0);
  const row = comparison.getByTestId("row-6107.35");
  if ((await row.count()) === 0) {
    test.info().annotations.push({ type: "control", description: "6107.35 is not among the positions this import shows" });
    record({ control_6107_35: { shown: false } });
    return;
  }
  await row.getByRole("button", { name: "Position 6107.35 öffnen" }).click();
  const card = page.getByTestId("position-6107.35");

  // The official change: no value, the legal reference in the column Limitationen.
  await expect(card.getByTestId("official-values")).toHaveCount(0);
  const change = card.getByTestId("text-change");
  await expect(change).toContainText("Limitationen");
  await expect(change).toContainText("SR 11.11");
  await expect(change).toContainText("SR 811.11");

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
      reason_status: await status.innerText(),
      sentence: await sentence.locator("blockquote").innerText(),
      match: await sentence.getByTestId("evidence-match").innerText(),
    },
  });
});
