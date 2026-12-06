import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";

import { expect, type Locator, type Page, test } from "@playwright/test";

import { AMENDMENT_SHA256, expectAuthenticRow, followLocalOriginal, readDisplayedPage } from "../e2e-live/original-page";

/**
 * Controls of the visual check of the live 4700.00 journey (e2e-live/original-page.ts), run on the
 * console with the MOCK Analyst API: no live stack, no model. The mock serves a white 1 x 1 PNG as
 * every page image, the stand-in the replay of 6 December 2026 showed as «page 25». The negative
 * controls prove that such a page fails the visual check, also when the original behind the
 * drawer's link has the pinned SHA-256; the positive control, that a page rendered from that
 * original passes it. None is the live run, and none is reported as it.
 *
 * The first negative control needs nothing but the mock and runs everywhere. The other two need
 * the authentic amendment PDF of 1 July 2026 (public, pinned by data/manifests/bag-al.json, never
 * committed): at the manifest's path under the repository, or where ANALYST_E2E_AMENDMENT_PDF
 * names it. Without the file they are skipped by name (CI has no originals); the positive control
 * also needs poppler's pdftoppm.
 */

const ORIGINAL =
  process.env.ANALYST_E2E_AMENDMENT_PDF ??
  path.join(__dirname, "../../../data/raw/bag/al/2026-07-01/Anhang 3 KLV AL Änderungen_01.07.2026.pdf");
const WITHOUT = "the authentic amendment PDF is not on this machine (ANALYST_E2E_AMENDMENT_PDF)";
// The page image of the mocked API (tests/mock-analyst.mjs), byte for byte: a white 1 x 1 PNG.
const PLACEHOLDER = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGP4//8/AAX+Av4N70a4AAAAAElFTkSuQmCC",
  "base64",
);
const IMAGE = `**/api/analyst/sources/${AMENDMENT_SHA256}/pages/25/image`;
const SOURCE = `**/api/analyst/sources/${AMENDMENT_SHA256}`;
const RENDER_DPI = 110; // the resolution the Analyst API renders a page at (analyst_api._RENDER_DPI)

/** The authentic file, checked against the pin before a control serves it. */
function original(): Buffer {
  const data = fs.readFileSync(ORIGINAL);
  expect(createHash("sha256").update(data).digest("hex"), "the local file is not the pinned amendment").toBe(AMENDMENT_SHA256);
  return data;
}

/** The journey up to the drawer on page 25 of the amendment (the mock keeps its import state). */
async function openPage25(page: Page): Promise<Locator> {
  await page.goto("/change-analyst");
  await expect(page.getByTestId("edition-2026-01-01")).toContainText("importiert");
  await expect(page.getByTestId("edition-2026-07-01")).toBeVisible();
  if (await page.getByTestId("import-start").isVisible()) await page.getByTestId("import-start").click();
  await expect(page.getByTestId("import-status")).toHaveText("erledigt", { timeout: 15_000 });
  const comparison = page.getByTestId("comparison");
  await comparison.getByLabel("Position suchen").fill("4700.00");
  await comparison.getByTestId("row-4700.00").click();
  const card = page.getByTestId("position-4700.00");
  await card.getByRole("listitem").filter({ hasText: "Amtliche Änderung 1. Juli 2026, S. 25" }).getByRole("button").click();
  const viewer = page.getByTestId("viewer");
  await expect(viewer.getByTestId("viewer-page")).toHaveText("Seite 25 von 210");
  return viewer;
}

/** The page «loaded», which is all the earlier check asked: yet nothing of page 25 is on it. */
async function expectBlankPageFails(page: Page, viewer: Locator): Promise<void> {
  const reading = await readDisplayedPage(page, viewer);
  expect(reading.natural).toEqual({ width: 1, height: 1 });
  expect(reading.regions.row.contrast).toBe(0);
  expect(reading.regions.tax_points.match).toBe(0);
  expect(() => expectAuthenticRow(reading)).toThrow(/the displayed page is blank where the original prints «4700\.00 21\.6 16\.6 Auftragstaxe CHIGM»/);
}

test("negative control: a white 1 x 1 page image fails the visual check", async ({ page }) => {
  await page.route(IMAGE, (route) => route.fulfill({ contentType: "image/png", body: PLACEHOLDER }));
  await expectBlankPageFails(page, await openPage25(page));
});

test("negative control: the white 1 x 1 page image fails the visual check although the original's hash passes", async ({ page }) => {
  test.skip(!fs.existsSync(ORIGINAL), WITHOUT);
  const pdf = original();
  await page.route(IMAGE, (route) => route.fulfill({ contentType: "image/png", body: PLACEHOLDER }));
  await page.route(SOURCE, (route) => route.fulfill({ contentType: "application/pdf", body: pdf }));
  const viewer = await openPage25(page);

  // the hash check passes: the drawer's link returns the pinned bytes
  const served = await followLocalOriginal(page, viewer);
  expect(served).toMatchObject({ status: 200, content_type: "application/pdf", sha256: AMENDMENT_SHA256 });

  await expectBlankPageFails(page, viewer);
});

test("positive control: page 25 rendered from the pinned original passes the visual check, until a mark hides the value", async ({ page }, testInfo) => {
  test.skip(!fs.existsSync(ORIGINAL), WITHOUT);
  const pdf = original();
  const prefix = testInfo.outputPath("page-25");
  execFileSync("pdftoppm", ["-f", "25", "-l", "25", "-r", String(RENDER_DPI), "-png", "-singlefile", "-", prefix], { input: pdf });
  const rendered = fs.readFileSync(prefix + ".png");
  await page.route(IMAGE, (route) => route.fulfill({ contentType: "image/png", body: rendered }));
  await page.route(SOURCE, (route) => route.fulfill({ contentType: "application/pdf", body: pdf }));
  const viewer = await openPage25(page);

  expect((await followLocalOriginal(page, viewer)).sha256).toBe(AMENDMENT_SHA256);
  const reading = await readDisplayedPage(page, viewer);
  await testInfo.attach("band-displayed.png", { body: reading.displayed, contentType: "image/png" });
  await testInfo.attach("reading.json", {
    body: JSON.stringify({ ...reading, displayed: undefined }, null, 1),
    contentType: "application/json",
  });
  expectAuthenticRow(reading);

  // and the same page with the console's mark made opaque: the page is still authentic under it,
  // but a person no longer reads the value, so the check fails for that reason alone
  await page.addStyleTag({ content: '[data-testid="viewer-mark"] { background: #fff !important; }' });
  const hidden = await readDisplayedPage(page, viewer);
  await testInfo.attach("reading-mark-opaque.json", {
    body: JSON.stringify({ ...hidden, displayed: undefined }, null, 1),
    contentType: "application/json",
  });
  expect(hidden.regions.tax_points.match).toBeGreaterThanOrEqual(0.85);
  expect(() => expectAuthenticRow(hidden)).toThrow(/the console's mark hides «16\.6» on the page/);
});
