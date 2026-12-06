import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";

import { expect, type Locator, type Page, test, type TestInfo } from "@playwright/test";

import {
  AMENDMENT_SHA256,
  DECIMAL_POINT,
  expectAuthenticRow,
  followLocalOriginal,
  readDisplayedPage,
} from "../e2e-live/original-page";

/**
 * Controls of the visual check of the live 4700.00 journey (e2e-live/original-page.ts), run on the
 * console with the MOCK Analyst API: no live stack, no model. The mock serves a white 1 x 1 PNG as
 * every page image, the stand-in the replay of 6 December 2026 showed as «page 25». The negative
 * controls prove that such a page fails the visual check, also when the original behind the
 * drawer's link has the pinned SHA-256; the positive control, that a page rendered from that
 * original passes it. Three more negative controls alter that authentic page in one thing each, as
 * the review of 2026-12-06 did: the decimal point of «16.6» erased (the value reads 166), the mark
 * over the position's number opaque (the value without its row), the marks not painted (nothing
 * highlighted). Each must fail the check for that reason. None is the live run, and none is
 * reported as it.
 *
 * The first negative control needs nothing but the mock and runs everywhere. The others need the
 * authentic amendment PDF of 1 July 2026 (public, pinned by data/manifests/bag-al.json, never
 * committed): at the manifest's path under the repository, or where ANALYST_E2E_AMENDMENT_PDF
 * names it. Without the file they are skipped by name (CI has no originals); those that show the
 * page also need poppler's pdftoppm.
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

/** Page 25 of the pinned original as the Analyst API renders it: pdftoppm at its resolution. */
function rendered(pdf: Buffer, testInfo: TestInfo): Buffer {
  const prefix = testInfo.outputPath("page-25");
  execFileSync("pdftoppm", ["-f", "25", "-l", "25", "-r", String(RENDER_DPI), "-png", "-singlefile", "-", prefix], { input: pdf });
  return fs.readFileSync(prefix + ".png");
}

/** The drawer on page 25 with ``image`` as the page image and the pinned original behind its link. */
async function openWith(page: Page, image: Buffer, pdf: Buffer): Promise<Locator> {
  await page.route(IMAGE, (route) => route.fulfill({ contentType: "image/png", body: image }));
  await page.route(SOURCE, (route) => route.fulfill({ contentType: "application/pdf", body: pdf }));
  return openPage25(page);
}

/** ``png`` with a white rectangle painted over ``box`` (pixels of the image). */
async function whitened(page: Page, png: Buffer, box: { x: number; y: number; width: number; height: number }): Promise<Buffer> {
  const blank = await page.context().newPage();
  try {
    const encoded = await blank.evaluate(
      async ({ base64, rect }) => {
        const bytes = Uint8Array.from(atob(base64), (c) => c.charCodeAt(0));
        const bitmap = await createImageBitmap(new Blob([bytes], { type: "image/png" }));
        const canvas = new OffscreenCanvas(bitmap.width, bitmap.height);
        const context = canvas.getContext("2d")!;
        context.drawImage(bitmap, 0, 0);
        context.fillStyle = "#fff";
        context.fillRect(rect.x, rect.y, rect.width, rect.height);
        const out = new Uint8Array(await (await canvas.convertToBlob({ type: "image/png" })).arrayBuffer());
        let binary = "";
        for (let i = 0; i < out.length; i += 0x8000) binary += String.fromCharCode(...out.subarray(i, i + 0x8000));
        return btoa(binary);
      },
      { base64: png.toString("base64"), rect: box },
    );
    return Buffer.from(encoded, "base64");
  } finally {
    await blank.close();
  }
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
  const viewer = await openWith(page, rendered(pdf, testInfo), pdf);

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

test("negative control: page 25 with the decimal point of «16.6» erased (it reads 166) fails the visual check", async ({ page }, testInfo) => {
  test.skip(!fs.existsSync(ORIGINAL), WITHOUT);
  const pdf = original();
  // the authentic page as the API renders it, and nothing changed on it but the point's ink:
  // a white square over the box the reference measures it in, a quarter of a point around
  const k = RENDER_DPI / 72;
  const { ink } = DECIMAL_POINT;
  const x = Math.floor((ink.x0 - 0.25) * k);
  const y = Math.floor((ink.y0 - 0.25) * k);
  const square = { x, y, width: Math.ceil((ink.x1 + 0.25) * k) - x, height: Math.ceil((ink.y1 + 0.25) * k) - y };
  const altered = await whitened(page, rendered(pdf, testInfo), square);
  await testInfo.attach("page-25-without-the-point.png", { body: altered, contentType: "image/png" });
  const viewer = await openWith(page, altered, pdf);

  const reading = await readDisplayedPage(page, viewer);
  await testInfo.attach("band-displayed.png", { body: reading.displayed, contentType: "image/png" });
  await testInfo.attach("reading.json", {
    body: JSON.stringify({ ...reading, displayed: undefined }, null, 1),
    contentType: "application/json",
  });
  // the word as a whole still fits the reference: its picture hardly changes without the point
  expect(reading.regions.tax_points.match).toBeGreaterThanOrEqual(0.85);
  expect(() => expectAuthenticRow(reading)).toThrow(/no decimal point in «16\.6»/);
});

test("negative control: an opaque mark over the position's number alone fails the visual check", async ({ page }, testInfo) => {
  test.skip(!fs.existsSync(ORIGINAL), WITHOUT);
  const pdf = original();
  const viewer = await openWith(page, rendered(pdf, testInfo), pdf);
  expectAuthenticRow(await readDisplayedPage(page, viewer));

  // the leftmost mark is the one over «4700.00»; the mark over the value stays as the console draws it
  await viewer.getByTestId("viewer-mark").evaluateAll((marks) => {
    const lefts = marks.map((mark) => mark.getBoundingClientRect().left);
    (marks[lefts.indexOf(Math.min(...lefts))] as HTMLElement).style.setProperty("background", "#fff", "important");
  });
  const hidden = await readDisplayedPage(page, viewer);
  await testInfo.attach("reading-position-mark-opaque.json", {
    body: JSON.stringify({ ...hidden, displayed: undefined }, null, 1),
    contentType: "application/json",
  });
  expect(() => expectAuthenticRow(hidden)).toThrow(/the console's mark hides «4700\.00» on the page/);
});

test("negative control: marks that are not painted fail the visual check", async ({ page }, testInfo) => {
  test.skip(!fs.existsSync(ORIGINAL), WITHOUT);
  const pdf = original();
  const viewer = await openWith(page, rendered(pdf, testInfo), pdf);
  expectAuthenticRow(await readDisplayedPage(page, viewer));

  // the marks keep their place and their number, but nothing of them is drawn
  await page.addStyleTag({ content: '[data-testid="viewer-mark"] { visibility: hidden !important; }' });
  await expect(viewer.getByTestId("viewer-mark")).toHaveCount(3);
  const unpainted = await readDisplayedPage(page, viewer);
  await testInfo.attach("reading-marks-not-painted.json", {
    body: JSON.stringify({ ...unpainted, displayed: undefined }, null, 1),
    contentType: "application/json",
  });
  expect(() => expectAuthenticRow(unpainted)).toThrow(/does not highlight «16\.6»/);
});
