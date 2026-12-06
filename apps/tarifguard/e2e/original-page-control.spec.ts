import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import zlib from "node:zlib";

import { type Browser, expect, type Locator, type Page, test, type TestInfo } from "@playwright/test";

import {
  AMENDMENT_SHA256,
  decodePng,
  type Difference,
  difference,
  differencesFromReference,
  expectAuthenticRow,
  expectSameAfterRepaints,
  followLocalOriginal,
  type Picture,
  readDisplayedPage,
  ROW,
  type RowReading,
} from "../e2e-live/original-page";

/**
 * Controls of the visual check of the live 4700.00 journey (e2e-live/original-page.ts), run on the
 * console with the MOCK Analyst API: no live stack, no model. The check accepts the row of 4700.00
 * only when it is the reference screenshot, pixel for pixel, with the console's marks and without
 * them. These controls show the one page it accepts and, one thing changed at a time, pages it
 * refuses, each with the screenshot that differs, how many of its pixels and where:
 *
 *   the comparison itself, without a browser page: one channel of one pixel, another size;
 *   the page: a white placeholder; another digit in the place of one of the value's («18.6»,
 *   «16.8», «10.6», «16.0»), the decimal point erased (166) or faded to almost the paper's colour,
 *   one pixel that closes the first «6», a faint point between the «1» and the «6» (1.6.6), one
 *   more «6» after the value, lighter than the paper (16.66);
 *   the marks: a mark in the shape of a digit after the value (16.66), a dark bar on the first row
 *   of the «1», a point of another hue as bright as the tinted paper, a mark of one pixel, the
 *   value's own mark not painted while its neighbours are, no mark painted, and a mark that paints
 *   the reference over a page without its decimal point;
 *   the renderer: the same pixels on another viewport, another device pixel ratio, the page
 *   displayed a quarter of a pixel narrower, and the page rendered at another resolution;
 *   and the authentic page once more after each of 32 repaints, which it has to survive unchanged.
 *
 * None is the live run, and none is reported as it.
 *
 * Pixels are the same only on the renderer of the reference screenshots (reference/README.md), so
 * the controls that compare pixels run on that renderer alone and need the authentic amendment PDF
 * of 1 July 2026 (public, pinned by data/manifests/bag-al.json, never committed): at the manifest's
 * path under the repository, or where ANALYST_E2E_AMENDMENT_PDF names it, with poppler's pdftoppm.
 * Elsewhere they are skipped by name. These run everywhere, CI included: the comparison itself, the
 * reference files against their record, the white placeholder, and the browser build, which must
 * be the one the references were made with.
 */

test.use({ viewport: { width: 1280, height: 900 }, deviceScaleFactor: 1 });

const ORIGINAL =
  process.env.ANALYST_E2E_AMENDMENT_PDF ??
  path.join(__dirname, "../../../data/raw/bag/al/2026-07-01/Anhang 3 KLV AL Änderungen_01.07.2026.pdf");
const REFERENCE = path.join(__dirname, "../e2e-live/reference");
const RECORD = JSON.parse(fs.readFileSync(path.join(REFERENCE, "page-25-row-4700.json"), "utf8"));
const IMAGE = `**/api/analyst/sources/${AMENDMENT_SHA256}/pages/25/image`;
const SOURCE = `**/api/analyst/sources/${AMENDMENT_SHA256}`;
const RENDER_DPI = 110; // the resolution the Analyst API renders a page at (analyst_api._RENDER_DPI)
// Page 25 as the installation the references were made on serves it (GET .../pages/25/image on
// tarifhub-4700, 2026-12-06): what this machine's pdftoppm must render for a control to say anything.
const PAGE_25_SHA256 = "8db6cc1318291c4aa8cb0e79382e0ef561b4a1305e1ef271ea64445f7c34dafe";
const PLACEHOLDER = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGP4//8/AAX+Av4N70a4AAAAAElFTkSuQmCC",
  "base64",
);

/** Skips the test unless it runs where a pixel means something: the references' renderer, with the original. */
function onTheReferenceRenderer(browser: Browser): void {
  test.skip(!fs.existsSync(ORIGINAL), "the authentic amendment PDF is not on this machine (ANALYST_E2E_AMENDMENT_PDF)");
  const here = { chromium: browser.version(), os: os.platform(), arch: os.arch() };
  const { chromium, os: system, arch } = RECORD.renderer;
  test.skip(
    JSON.stringify(here) !== JSON.stringify({ chromium, os: system, arch }),
    "this is not the renderer of the reference screenshots: pixels are compared on that one alone",
  );
}

function original(): Buffer {
  const data = fs.readFileSync(ORIGINAL);
  expect(createHash("sha256").update(data).digest("hex"), "the local file is not the pinned amendment").toBe(AMENDMENT_SHA256);
  return data;
}

/** A page of the pinned original as pdftoppm renders it: at the API's resolution, or ``size`` pixels wide and high. */
function rendered(pdf: Buffer, testInfo: TestInfo, pageNo = 25, size?: { width: number; height: number }): Buffer {
  const file = testInfo.outputPath("amendment.pdf");
  fs.writeFileSync(file, pdf);
  const prefix = testInfo.outputPath(`page-${pageNo}` + (size ? `-${size.width}x${size.height}` : ""));
  const resolution = size ? ["-scale-to-x", String(size.width), "-scale-to-y", String(size.height)] : ["-r", String(RENDER_DPI)];
  execFileSync("pdftoppm", ["-f", String(pageNo), "-l", String(pageNo), ...resolution, "-png", "-singlefile", file, prefix], { timeout: 60_000 });
  return fs.readFileSync(prefix + ".png");
}

/** Page 25 as the Analyst API serves it. */
function page25(pdf: Buffer, testInfo: TestInfo): Buffer {
  const png = rendered(pdf, testInfo);
  expect(
    createHash("sha256").update(png).digest("hex"),
    "this machine's pdftoppm does not render page 25 as the installation of the reference screenshots serves it: the controls say nothing here",
  ).toBe(PAGE_25_SHA256);
  return png;
}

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
  await expect(viewer.getByTestId("viewer-mark")).toHaveCount(3);
  return viewer;
}

/** The drawer on page 25 with ``image`` as the page image and the pinned original behind its link. */
async function openWith(page: Page, image: Buffer, pdf: Buffer): Promise<Locator> {
  await page.route(IMAGE, (route) => route.fulfill({ contentType: "image/png", body: image }));
  await page.route(SOURCE, (route) => route.fulfill({ contentType: "application/pdf", body: pdf }));
  return openPage25(page);
}

// --------------------------------------------------------------------------- //
// Staging: the page image as numbers, and one more mark
// --------------------------------------------------------------------------- //

function encodePng({ width, height, data }: Picture): Buffer {
  const chunk = (type: string, body: Buffer) => {
    const out = Buffer.alloc(12 + body.length);
    out.writeUInt32BE(body.length, 0);
    out.write(type, 4, "latin1");
    body.copy(out, 8);
    let crc = -1;
    for (const byte of out.subarray(4, 8 + body.length)) {
      crc ^= byte;
      for (let k = 0; k < 8; k++) crc = crc & 1 ? 0xedb88320 ^ (crc >>> 1) : crc >>> 1;
    }
    out.writeUInt32BE((crc ^ -1) >>> 0, 8 + body.length);
    return out;
  };
  const header = Buffer.alloc(13);
  header.writeUInt32BE(width, 0);
  header.writeUInt32BE(height, 4);
  header.set([8, 6, 0, 0, 0], 8);
  const raw = Buffer.alloc(height * (width * 4 + 1));
  for (let y = 0; y < height; y++) data.copy(raw, y * (width * 4 + 1) + 1, y * width * 4, (y + 1) * width * 4);
  return Buffer.concat([Buffer.from("89504e470d0a1a0a", "hex"), chunk("IHDR", header), chunk("IDAT", zlib.deflateSync(raw)), chunk("IEND", Buffer.alloc(0))]);
}

type Colour = [number, number, number];
type Box = { x0: number; y0: number; x1: number; y1: number }; // end exclusive
const pixel = (picture: Picture, x: number, y: number): Colour => {
  const i = 4 * (y * picture.width + x);
  return [picture.data[i], picture.data[i + 1], picture.data[i + 2]];
};
const paint = (picture: Picture, x: number, y: number, colour: Colour) => picture.data.set(colour.map(Math.round), 4 * (y * picture.width + x));
const luminance = (c: Colour) => 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];

/** ``png`` with ``change`` applied to its pixels. */
function repainted(png: Buffer, change: (picture: Picture) => void): Buffer {
  const picture = decodePng(png);
  change(picture);
  return encodePng(picture);
}

// The value «16.6» in the page image the API serves (910 x 1287 pixels at 110 dpi), read from that
// image on 2026-12-06: the row's paper is rgb(189, 214, 238), the value's ink red.
const PAPER: Colour = [189, 214, 238];
const POINT: Box = { x0: 214, y0: 140, x1: 216, y1: 142 }; // the decimal point's ink, 2 x 2 pixels
const LAST_SIX: Box = { x0: 217, y0: 132, x1: 225, y1: 143 }; // the last «6», its ink and soft edges
const OPENING = { x: 211, y: 135 }; // where the first «6» is open, between its hook and its bowl
const STEM = { x: 202, y: 136 }; // full ink, in the stem of the «1»
const GAP: Box = { x0: 204, y0: 140, x1: 206, y1: 142 }; // blank, on the baseline between «1» and «6»
const ADVANCE = 8; // one digit further, in pixels of the page image

// The ink of single characters as the original's text layer places it (pdftotext -bbox-layout and
// the glyph outlines, PDF points): the value's on page 25 and a digit of the same type elsewhere.
const POINTS = RENDER_DPI / 72; // pixels of the page image per PDF point
const FIRST_SIX_INK: Box = { x0: 134.836, y0: 86.727, x1: 139.418, y1: 93.6 };
const LAST_SIX_INK: Box = { x0: 142.364, y0: 86.727, x1: 146.945, y1: 93.6 };
const EIGHT = { page: 26, ink: { x0: 129.927, y0: 86.727, x1: 134.509, y1: 93.6 } }; // of «1.8»
const ZERO = { page: 25, ink: { x0: 90.327, y0: 86.727, x1: 94.909, y1: 93.6 } }; // the last of «4700.00»

/**
 * ``base`` with the digit ``from`` shows at ``ink`` (PDF points, a quarter of a point of its own
 * row's paper around it) in the place of the character at ``onto``, centred on it, on its line.
 * Pixels are copied as they are, so nothing but that one rectangle of the page changes.
 */
function withDigit(base: Buffer, from: Buffer, ink: Box, onto: Box): { png: Buffer; changed: Box } {
  const [source, margin] = [decodePng(from), 0.25];
  const cut = {
    x0: Math.floor((ink.x0 - margin) * POINTS),
    y0: Math.floor((ink.y0 - margin) * POINTS),
    x1: Math.ceil((ink.x1 + margin) * POINTS),
    y1: Math.ceil((ink.y1 + margin) * POINTS),
  };
  const dx = Math.round(((onto.x0 + onto.x1 - ink.x0 - ink.x1) / 2) * POINTS);
  const dy = Math.round((onto.y0 - ink.y0) * POINTS);
  const changed = { x0: cut.x0 + dx, y0: cut.y0 + dy, x1: cut.x1 + dx, y1: cut.y1 + dy };
  const png = repainted(base, (picture) => {
    for (let y = cut.y0; y < cut.y1; y++) {
      for (let x = cut.x0; x < cut.x1; x++) paint(picture, x + dx, y + dy, pixel(source, x, y));
    }
  });
  // the control's own claim, held against the two page images: every other pixel is the original's
  const altered = difference(png, base);
  expect(altered.pixels, "the digit changes the page").toBeGreaterThan(0);
  expect(inside(altered.within!, changed), "and nothing outside the one character's rectangle").toBe(true);
  return { png, changed };
}

/** One more mark of the console's on the page, ``rect`` in CSS pixels from the page image's corner,
 * painted ``background`` without a frame. A mark like the others: it goes when they are hidden. */
async function addMark(viewer: Locator, rect: { x: number; y: number; width: number; height: number }, background: string): Promise<void> {
  await viewer.getByTestId("viewer-image").evaluate(
    (frame, { rect, background }) => {
      const mark = frame.querySelector('[data-testid="viewer-mark"]')!.cloneNode() as HTMLElement;
      for (const [property, value] of Object.entries({
        left: rect.x + "px",
        top: rect.y + "px",
        width: rect.width + "px",
        height: rect.height + "px",
        background,
        outline: "0",
        "border-radius": "0",
      })) {
        mark.style.setProperty(property, value, "important");
      }
      frame.append(mark);
    },
    { rect, background },
  );
}

/** The mark the console lays on the value: the rightmost of the row's three («4700.00», «21.6», «16.6»). */
async function valueMark(viewer: Locator): Promise<Locator> {
  const marks = viewer.getByTestId("viewer-mark");
  const lefts = await marks.evaluateAll((els) => els.map((el) => el.getBoundingClientRect().left));
  return marks.nth(lefts.indexOf(Math.max(...lefts)));
}

// --------------------------------------------------------------------------- //
// What a control expects of the two screenshots
// --------------------------------------------------------------------------- //

const SHOWN = 726 / 910; // CSS pixels of the displayed page per pixel of the page image
const inside = (inner: Box, outer: Box) => inner.x0 >= outer.x0 && inner.y0 >= outer.y0 && inner.x1 <= outer.x1 && inner.y1 <= outer.y1;

/** A rectangle of the page image as columns and rows of the row's screenshot, with ``around``
 * pixels more on each side: the browser's resampling spreads a changed pixel over its neighbours. */
function inTheRow(box: Box, around = 3): Box {
  return {
    x0: Math.floor(box.x0 * SHOWN - ROW.x) - around,
    y0: Math.max(0, Math.floor(box.y0 * SHOWN - ROW.y) - around),
    x1: Math.ceil(box.x1 * SHOWN - ROW.x) + around,
    y1: Math.min(ROW.height, Math.ceil(box.y1 * SHOWN - ROW.y) + around),
  };
}

/** A rectangle in CSS pixels from the page image's corner as columns and rows of the row's screenshot. */
const cssInTheRow = (rect: { x: number; y: number; width: number; height: number }): Box => ({
  x0: Math.floor(rect.x - ROW.x),
  y0: Math.floor(rect.y - ROW.y),
  x1: Math.ceil(rect.x + rect.width - ROW.x),
  y1: Math.ceil(rect.y + rect.height - ROW.y),
});

type Expected = "same" | Box;

/**
 * The check refuses the displayed row, and for the reason the control stages: each screenshot is
 * the reference where the control says "same", and differs from it inside the given rectangle of
 * the row and nowhere else where it names one.
 */
async function expectRefused(page: Page, viewer: Locator, testInfo: TestInfo, expected: { marks_shown: Expected; marks_hidden: Expected }): Promise<Record<"marks_shown" | "marks_hidden", Difference>> {
  const reading = await readDisplayedPage(page, viewer);
  const differences = differencesFromReference(reading);
  await attach(testInfo, reading, differences);
  for (const shot of ["marks_shown", "marks_hidden"] as const) {
    const [found, where] = [differences[shot], expected[shot]];
    if (where === "same") {
      expect(found.pixels, `${shot}: this screenshot is the reference`).toBe(0);
    } else {
      expect(found.pixels, `${shot}: this screenshot differs from the reference`).toBeGreaterThan(0);
      expect({ differs_within: found.within, inside: inside(found.within!, where) }, `${shot}: and only where the control changed the page`).toEqual({ differs_within: found.within, inside: true });
    }
  }
  const first = expected.marks_shown === "same" ? "without the console's marks" : "with the console's marks";
  const count = differences[expected.marks_shown === "same" ? "marks_hidden" : "marks_shown"].pixels;
  expect(() => expectAuthenticRow(reading)).toThrow(`the row of 4700.00 ${first} is not the reference screenshot: ${count} of ${ROW.width * ROW.height} pixels differ`);
  return differences;
}

/** What the control saw, kept with the test's results: the two screenshots and what differs in them. */
async function attach(testInfo: TestInfo, reading: RowReading, differences: unknown): Promise<void> {
  const kept: [string, Buffer | string][] = [
    ["row-marks-shown.png", reading.marks_shown],
    ["row-marks-hidden.png", reading.marks_hidden],
    ["reading.json", JSON.stringify({ renderer: reading.renderer, page: reading.page, differences }, null, 1)],
  ];
  for (const [name, content] of kept) {
    fs.writeFileSync(testInfo.outputPath(name), content);
    await testInfo.attach(name, { path: testInfo.outputPath(name) });
  }
}

// --------------------------------------------------------------------------- //
// The comparison itself
// --------------------------------------------------------------------------- //

/** A picture of one colour, ``width`` x ``height``. */
const plain = (width: number, height: number, colour: Colour): Picture => {
  const picture = { width, height, data: Buffer.alloc(width * height * 4, 255) };
  for (let i = 0; i < width * height; i++) picture.data.set(colour, 4 * i);
  return picture;
};

test("the comparison counts every pixel that differs in any channel, by one level or in opacity alone, and says where", () => {
  const paper = plain(6, 4, PAPER);
  expect(difference(encodePng(paper), encodePng(plain(6, 4, PAPER)))).toEqual({ pixels: 0, within: null, first: "none" });

  const one = plain(6, 4, PAPER);
  one.data[4 * (2 * 6 + 3) + 2] -= 1; // the blue of the pixel in column 3, row 2, one level darker
  expect(difference(encodePng(one), encodePng(paper))).toEqual({
    pixels: 1,
    within: { x0: 3, y0: 2, x1: 4, y1: 3 },
    first: "the first in column 3, row 2: rgba(189, 214, 237, 255) against the reference's rgba(189, 214, 238, 255)",
  });

  const sheer = plain(6, 4, PAPER);
  sheer.data[4 * (0 * 6 + 5) + 3] = 254; // the same colour, not quite opaque
  sheer.data[4 * (3 * 6 + 0) + 3] = 254;
  expect(difference(encodePng(sheer), encodePng(paper))).toMatchObject({ pixels: 2, within: { x0: 0, y0: 0, x1: 6, y1: 4 } });
});

test("the comparison takes a picture of another size for different in every pixel", () => {
  const found = difference(encodePng(plain(6, 5, PAPER)), encodePng(plain(6, 4, PAPER)));
  expect(found).toEqual({ pixels: 30, within: null, first: "6 x 5 pixels against the reference's 6 x 4" });
});

test("the reference screenshots are the files their record names, and the browser reads the same pixels from them", async ({ page }) => {
  for (const shot of ["marks_shown", "marks_hidden"] as const) {
    const png = fs.readFileSync(path.join(REFERENCE, RECORD.images[shot].file));
    expect(createHash("sha256").update(png).digest("hex")).toBe(RECORD.images[shot].sha256);
    const ours = decodePng(png);
    expect({ width: ours.width, height: ours.height }).toEqual({ width: ROW.width, height: ROW.height });
    // the browser's own decoder, as a second reading of the file
    const theirs = await page.evaluate(async (base64) => {
      const bytes = Uint8Array.from(atob(base64), (c) => c.charCodeAt(0));
      const bitmap = await createImageBitmap(new Blob([bytes], { type: "image/png" }), { colorSpaceConversion: "none" });
      const canvas = new OffscreenCanvas(bitmap.width, bitmap.height);
      const context = canvas.getContext("2d")!;
      context.drawImage(bitmap, 0, 0);
      return Array.from(context.getImageData(0, 0, bitmap.width, bitmap.height).data);
    }, png.toString("base64"));
    expect(Buffer.from(theirs).equals(ours.data), `${shot}: decoded as the browser decodes it`).toBe(true);
  }
});

test("the pinned browser is the build the reference screenshots were made with", async ({ browser }) => {
  expect(
    browser.version(),
    "another Chromium draws other pixels: the live check now refuses every page until a curator remakes the reference screenshots on this build (e2e-live/reference/README.md)",
  ).toBe(RECORD.renderer.chromium);
});

// --------------------------------------------------------------------------- //
// The page
// --------------------------------------------------------------------------- //

test("negative control: a white 1 x 1 page image fails the visual check", async ({ page }, testInfo) => {
  await page.route(IMAGE, (route) => route.fulfill({ contentType: "image/png", body: PLACEHOLDER }));
  const viewer = await openPage25(page);
  // marks included: the console lays its three marks on a page that shows nothing
  const reading = await readDisplayedPage(page, viewer);
  const differences = differencesFromReference(reading);
  await attach(testInfo, reading, differences);
  // without the marks the row is white in every pixel. The reference is white only below the
  // table and left of it: it differs in every other pixel, most of the row
  const blank = decodePng(reading.marks_hidden);
  const white = encodePng(plain(blank.width, blank.height, [255, 255, 255]));
  expect(difference(reading.marks_hidden, white).pixels).toBe(0);
  const notWhite = difference(fs.readFileSync(path.join(REFERENCE, RECORD.images.marks_hidden.file)), white).pixels;
  expect(notWhite).toBeGreaterThan((blank.width * blank.height) / 2);
  expect(differences.marks_hidden.pixels).toBe(notWhite);
  expect(differences.marks_shown.pixels).toBeGreaterThan(0);
  expect(() => expectAuthenticRow(reading)).toThrow();
});

test("negative control: the white 1 x 1 page image fails the visual check although the original's hash passes", async ({ page, browser }, testInfo) => {
  onTheReferenceRenderer(browser);
  const pdf = original();
  const viewer = await openWith(page, PLACEHOLDER, pdf);
  const served = await followLocalOriginal(page, viewer);
  expect(served.sha256, "the drawer's link returns the pinned original").toBe(AMENDMENT_SHA256);
  const reading = await readDisplayedPage(page, viewer);
  await attach(testInfo, reading, differencesFromReference(reading));
  // on the references' own renderer the square placeholder is refused as a page of another size
  expect(() => expectAuthenticRow(reading)).toThrow(/the page is not displayed as in the reference screenshots/);
});

test("positive control: page 25 rendered from the pinned original is the reference, pixel for pixel, also from a PNG of other bytes", async ({ page, browser }, testInfo) => {
  onTheReferenceRenderer(browser);
  const pdf = original();
  const authentic = page25(pdf, testInfo);
  const viewer = await openWith(page, authentic, pdf);
  const reading = await readDisplayedPage(page, viewer);
  const differences = differencesFromReference(reading);
  await attach(testInfo, reading, differences);
  expect(reading.renderer).toEqual(RECORD.renderer);
  expect([differences.marks_shown.pixels, differences.marks_hidden.pixels]).toEqual([0, 0]);
  expectAuthenticRow(reading);

  // the same pixels in a file of other bytes: what is compared is what the page shows
  const again = repainted(authentic, () => {});
  expect(again.equals(authentic)).toBe(false);
  expect(difference(again, authentic).pixels).toBe(0);
  await page.unroute(IMAGE);
  expectAuthenticRow(await readDisplayedPage(page, await openWith(page, again, pdf)));
});

for (const [reads, at, digit] of [
  ["18.6", FIRST_SIX_INK, EIGHT],
  ["16.8", LAST_SIX_INK, EIGHT],
  ["10.6", FIRST_SIX_INK, ZERO],
  ["16.0", LAST_SIX_INK, ZERO],
] as const) {
  test(`negative control: page 25 with one digit of «16.6» replaced (it reads ${reads}) fails the visual check`, async ({ page, browser }, testInfo) => {
    onTheReferenceRenderer(browser);
    const pdf = original();
    const authentic = page25(pdf, testInfo);
    const staged = withDigit(authentic, digit.page === 25 ? authentic : rendered(pdf, testInfo, digit.page), digit.ink, at);
    await testInfo.attach("page-25.png", { body: staged.png, contentType: "image/png" });
    const where = inTheRow(staged.changed);
    await expectRefused(page, await openWith(page, staged.png, pdf), testInfo, { marks_shown: where, marks_hidden: where });
  });
}

test("negative control: page 25 with the decimal point of «16.6» erased (it reads 166) fails the visual check", async ({ page, browser }, testInfo) => {
  onTheReferenceRenderer(browser);
  const pdf = original();
  const erased = repainted(page25(pdf, testInfo), (picture) => {
    for (let y = POINT.y0 - 1; y < POINT.y1 + 1; y++) {
      for (let x = POINT.x0 - 1; x < POINT.x1 + 1; x++) paint(picture, x, y, PAPER);
    }
  });
  await testInfo.attach("page-25.png", { body: erased, contentType: "image/png" });
  const where = inTheRow(POINT);
  await expectRefused(page, await openWith(page, erased, pdf), testInfo, { marks_shown: where, marks_hidden: where });
});

test("finding h: the decimal point of «16.6» faded to almost the paper's colour fails the visual check", async ({ page, browser }, testInfo) => {
  onTheReferenceRenderer(browser);
  const pdf = original();
  // each pixel of the point keeps a thirtieth of what tells it from the paper: displayed, the
  // point is one or two grey levels from the paper (208 and 209 of 255 against 210)
  const faded = repainted(page25(pdf, testInfo), (picture) => {
    for (let y = POINT.y0; y < POINT.y1; y++) {
      for (let x = POINT.x0; x < POINT.x1; x++) {
        const ink = pixel(picture, x, y);
        paint(picture, x, y, PAPER.map((paper, k) => paper + (ink[k] - paper) / 30) as Colour);
      }
    }
  });
  await testInfo.attach("page-25.png", { body: faded, contentType: "image/png" });
  const where = inTheRow(POINT);
  await expectRefused(page, await openWith(page, faded, pdf), testInfo, { marks_shown: where, marks_hidden: where });
});

test("finding i: one pixel that closes the opening of the first «6» (it reads 18.6) fails the visual check", async ({ page, browser }, testInfo) => {
  onTheReferenceRenderer(browser);
  const pdf = original();
  const closed = repainted(page25(pdf, testInfo), (picture) => {
    expect(pixel(picture, OPENING.x, OPENING.y), "the opening is blank on the authentic page").toEqual(PAPER);
    paint(picture, OPENING.x, OPENING.y, pixel(picture, STEM.x, STEM.y));
  });
  await testInfo.attach("page-25.png", { body: closed, contentType: "image/png" });
  const where = inTheRow({ x0: OPENING.x, y0: OPENING.y, x1: OPENING.x + 1, y1: OPENING.y + 1 });
  await expectRefused(page, await openWith(page, closed, pdf), testInfo, { marks_shown: where, marks_hidden: where });
});

test("finding m: a faint point between the «1» and the «6» on the page (it reads 1.6.6) fails the visual check", async ({ page, browser }, testInfo) => {
  onTheReferenceRenderer(browser);
  const pdf = original();
  const dotted = repainted(page25(pdf, testInfo), (picture) => {
    for (let y = GAP.y0; y < GAP.y1; y++) {
      for (let x = GAP.x0; x < GAP.x1; x++) {
        expect(pixel(picture, x, y), "blank on the authentic page").toEqual(PAPER);
        paint(picture, x, y, PAPER.map((paper) => (paper * 175) / 210) as Colour); // luminance 175, the paper's is 210
      }
    }
  });
  await testInfo.attach("page-25.png", { body: dotted, contentType: "image/png" });
  const where = inTheRow(GAP);
  await expectRefused(page, await openWith(page, dotted, pdf), testInfo, { marks_shown: where, marks_hidden: where });
});

test("finding m: one more «6» after the value, lighter than the row's paper (it reads 16.66), fails the visual check", async ({ page, browser }, testInfo) => {
  onTheReferenceRenderer(browser);
  const pdf = original();
  const lighter = repainted(page25(pdf, testInfo), (picture) => {
    const ink = luminance(pixel(picture, STEM.x, STEM.y));
    for (let y = LAST_SIX.y0; y < LAST_SIX.y1; y++) {
      for (let x = LAST_SIX.x0; x < LAST_SIX.x1; x++) {
        expect(pixel(picture, x + ADVANCE, y), "blank on the authentic page").toEqual(PAPER);
        // as much of white as the «6» has of ink there
        const share = Math.max(0, (luminance(PAPER) - luminance(pixel(picture, x, y))) / (luminance(PAPER) - ink));
        paint(picture, x + ADVANCE, y, PAPER.map((paper) => paper + (255 - paper) * share) as Colour);
      }
    }
  });
  await testInfo.attach("page-25.png", { body: lighter, contentType: "image/png" });
  const where = inTheRow({ x0: LAST_SIX.x0 + ADVANCE, y0: LAST_SIX.y0, x1: LAST_SIX.x1 + ADVANCE, y1: LAST_SIX.y1 });
  await expectRefused(page, await openWith(page, lighter, pdf), testInfo, { marks_shown: where, marks_hidden: where });
});

// --------------------------------------------------------------------------- //
// The marks
// --------------------------------------------------------------------------- //

/** The authentic page in the drawer, accepted by the check before the control changes its marks. */
async function openAuthentic(page: Page, testInfo: TestInfo): Promise<Locator> {
  const pdf = original();
  const viewer = await openWith(page, page25(pdf, testInfo), pdf);
  expectAuthenticRow(await readDisplayedPage(page, viewer));
  return viewer;
}

test("finding j: a mark in the shape of a digit after «16.6» (with the marks shown it reads 16.66) fails the visual check", async ({ page, browser }, testInfo) => {
  onTheReferenceRenderer(browser);
  const viewer = await openAuthentic(page, testInfo);
  // the last «6» as the page shows it under the console's tint, drawn once more a digit further
  const at = (await viewer.getByTestId("viewer-image").locator("img").boundingBox())!;
  const six = { x: 173, y: 105, width: 7, height: 10 }; // CSS pixels from the page image's corner
  const digit = await page.screenshot({ clip: { x: at.x + six.x, y: at.y + six.y, width: six.width, height: six.height } });
  const further = { ...six, x: six.x + six.width };
  await addMark(viewer, further, `url(data:image/png;base64,${digit.toString("base64")})`);
  await expectRefused(page, viewer, testInfo, { marks_shown: cssInTheRow(further), marks_hidden: "same" });
});

test("finding k: a dark bar of a mark on the first row of the «1», under the frame of the value's mark, fails the visual check", async ({ page, browser }, testInfo) => {
  onTheReferenceRenderer(browser);
  const viewer = await openAuthentic(page, testInfo);
  const bar = { x: 158, y: 105, width: 6, height: 1 };
  await addMark(viewer, bar, "rgb(12, 74, 110)"); // the brand's navy
  await expectRefused(page, viewer, testInfo, { marks_shown: cssInTheRow(bar), marks_hidden: "same" });
});

test("finding l: an amber point of a mark between the «1» and the «6», as bright as the tinted paper, fails the visual check", async ({ page, browser }, testInfo) => {
  onTheReferenceRenderer(browser);
  const viewer = await openAuthentic(page, testInfo);
  const point = { x: 163, y: 112, width: 1, height: 2 };
  await addMark(viewer, point, "rgb(255, 198, 0)");
  await expectRefused(page, viewer, testInfo, { marks_shown: cssInTheRow(point), marks_hidden: "same" });
});

test("negative control: a mark of one pixel in the tint's own colour, a level lighter, fails the visual check in that one pixel", async ({ page, browser }, testInfo) => {
  onTheReferenceRenderer(browser);
  const viewer = await openAuthentic(page, testInfo);
  // blank paper under the value's mark, right of the last «6»: the reference's own colour there, one level off
  const at = { x: 178, y: 110 };
  const [column, row] = [at.x - ROW.x, at.y - ROW.y];
  const reference = decodePng(fs.readFileSync(path.join(REFERENCE, RECORD.images.marks_shown.file)));
  const [red, green, blue] = pixel(reference, column, row);
  await addMark(viewer, { ...at, width: 1, height: 1 }, `rgb(${red}, ${green}, ${blue + 1})`);
  const differences = await expectRefused(page, viewer, testInfo, { marks_shown: cssInTheRow({ ...at, width: 1, height: 1 }), marks_hidden: "same" });
  expect(differences.marks_shown).toEqual({
    pixels: 1,
    within: { x0: column, y0: row, x1: column + 1, y1: row + 1 },
    first: `the first in column ${column}, row ${row}: rgba(${red}, ${green}, ${blue + 1}, 255) against the reference's rgba(${red}, ${green}, ${blue}, 255)`,
  });
});

test("negative control: the mark over the value not painted, its neighbours painted, fails the visual check", async ({ page, browser }, testInfo) => {
  onTheReferenceRenderer(browser);
  const viewer = await openAuthentic(page, testInfo);
  const own = await valueMark(viewer);
  const at = (await viewer.getByTestId("viewer-image").locator("img").boundingBox())!;
  const box = (await own.boundingBox())!;
  await own.evaluate((mark) => mark.style.setProperty("visibility", "hidden", "important"));
  // the mark and its frame of two pixels around it
  const frame = { x: box.x - at.x - 2, y: box.y - at.y - 2, width: box.width + 4, height: box.height + 4 };
  await expectRefused(page, viewer, testInfo, { marks_shown: cssInTheRow(frame), marks_hidden: "same" });
});

test("negative control: marks that are not painted fail the visual check", async ({ page, browser }, testInfo) => {
  onTheReferenceRenderer(browser);
  const viewer = await openAuthentic(page, testInfo);
  await page.addStyleTag({ content: '[data-testid="viewer-mark"] { background: transparent !important; outline: 0 !important; }' });
  await expectRefused(page, viewer, testInfo, { marks_shown: { x0: 0, y0: 0, x1: ROW.width, y1: ROW.height }, marks_hidden: "same" });
});

test("negative control: a mark that paints the reference over a page without its decimal point is the reference with the marks, and fails without them", async ({ page, browser }, testInfo) => {
  onTheReferenceRenderer(browser);
  const pdf = original();
  const erased = repainted(page25(pdf, testInfo), (picture) => {
    for (let y = POINT.y0 - 1; y < POINT.y1 + 1; y++) {
      for (let x = POINT.x0 - 1; x < POINT.x1 + 1; x++) paint(picture, x, y, PAPER);
    }
  });
  const viewer = await openWith(page, erased, pdf);
  // what a mark could do at worst: show a person exactly the reference's row, over a page that says 166
  const reference = fs.readFileSync(path.join(REFERENCE, RECORD.images.marks_shown.file));
  await addMark(viewer, ROW, `url(data:image/png;base64,${reference.toString("base64")})`);
  await expectRefused(page, viewer, testInfo, { marks_shown: "same", marks_hidden: inTheRow(POINT) });
});

// --------------------------------------------------------------------------- //
// The renderer
// --------------------------------------------------------------------------- //

test("control: the authentic page is the reference again after each of 32 repaints, a mark added and removed", async ({ page, browser }, testInfo) => {
  onTheReferenceRenderer(browser);
  test.setTimeout(180_000);
  expect(await expectSameAfterRepaints(page, await openAuthentic(page, testInfo))).toBe(32);
});

test("negative control: the authentic page displayed a quarter of a pixel narrower is refused for its size, before any pixel is compared", async ({ page, browser }, testInfo) => {
  onTheReferenceRenderer(browser);
  const viewer = await openAuthentic(page, testInfo);
  // the frame around the page image has a border: the image is as much narrower as the frame is made
  await viewer
    .getByTestId("viewer-image")
    .evaluate((frame) => frame.style.setProperty("width", frame.getBoundingClientRect().width - 0.25 + "px", "important"));
  const reading = await readDisplayedPage(page, viewer);
  await attach(testInfo, reading, differencesFromReference(reading));
  expect(reading.page.width).toBe(725.75);
  expect(reading.renderer).toEqual(RECORD.renderer);
  expect(() => expectAuthenticRow(reading)).toThrow(/the page is not displayed as in the reference screenshots/);
});

test("negative control: page 25 rendered at another resolution, displayed at the same size, fails the visual check", async ({ page, browser }, testInfo) => {
  onTheReferenceRenderer(browser);
  const pdf = original();
  // twice as many pixels each way as the API's page image: displayed at the same size, every
  // character is where it was and reads the same, drawn with other pixels
  const served = decodePng(page25(pdf, testInfo));
  const finer = rendered(pdf, testInfo, 25, { width: 2 * served.width, height: 2 * served.height });
  expect([decodePng(finer).width, decodePng(finer).height]).toEqual([2 * served.width, 2 * served.height]);
  const viewer = await openWith(page, finer, pdf);
  const reading = await readDisplayedPage(page, viewer);
  const differences = differencesFromReference(reading);
  await attach(testInfo, reading, differences);
  expect({ width: reading.page.width, height: reading.page.height }).toEqual(RECORD.page_css);
  expect(differences.marks_shown.pixels).toBeGreaterThan(0);
  expect(differences.marks_hidden.pixels).toBeGreaterThan(0);
  expect(() => expectAuthenticRow(reading)).toThrow(/is not the reference screenshot/);
});

test.describe("on another viewport", () => {
  test.use({ viewport: { width: 1280, height: 901 } });

  test("negative control: the same pixels on a viewport one pixel higher are refused: the renderer is not the references'", async ({ page, browser }, testInfo) => {
    onTheReferenceRenderer(browser);
    const pdf = original();
    const viewer = await openWith(page, page25(pdf, testInfo), pdf);
    const reading = await readDisplayedPage(page, viewer);
    const differences = differencesFromReference(reading);
    await attach(testInfo, reading, differences);
    // nothing to tolerate and nothing tolerated: the row is the reference in every pixel, and is refused
    expect([differences.marks_shown.pixels, differences.marks_hidden.pixels]).toEqual([0, 0]);
    expect(() => expectAuthenticRow(reading)).toThrow(/this renderer is not the one the reference screenshots were made with: no pixel is compared and nothing is accepted/);
  });
});

test.describe("at another device pixel ratio", () => {
  test.use({ deviceScaleFactor: 2 });

  test("negative control: the authentic page at two device pixels a CSS pixel is refused: the renderer is not the references'", async ({ page, browser }, testInfo) => {
    onTheReferenceRenderer(browser);
    const pdf = original();
    const viewer = await openWith(page, page25(pdf, testInfo), pdf);
    const reading = await readDisplayedPage(page, viewer);
    await attach(testInfo, reading, differencesFromReference(reading));
    expect(reading.renderer.device_pixel_ratio).toBe(2);
    expect(() => expectAuthenticRow(reading)).toThrow(/this renderer is not the one the reference screenshots were made with/);
  });
});
