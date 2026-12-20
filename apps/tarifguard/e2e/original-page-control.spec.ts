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
  loadedFonts,
  type Picture,
  platformOf,
  readDisplayedPage,
  REFERENCE_FILES,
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
 *   the comparison itself, without a browser page: one channel of one pixel, another size, a PNG
 *   that tells beside its pixels how they are to be shown (transparency, colour), is damaged, or
 *   holds a part that PNG does not have that way (no size, a pixel density misplaced or miswritten,
 *   an end that holds bytes, bytes after its packed pixels);
 *   the record of the references: both screenshots one file, another original, another row, and
 *   a file named elsewhere, which is not opened;
 *   the page: a white placeholder; another digit in the place of one of the value's («18.6»,
 *   «16.8», «10.6», «16.0»), the decimal point erased (166) or faded to almost the paper's colour,
 *   one pixel that closes the first «6», a faint point between the «1» and the «6» (1.6.6), one
 *   more «6» after the value, lighter than the paper (16.66);
 *   the marks: a mark in the shape of a digit after the value (16.66), a dark bar on the first row
 *   of the «1», a point of another hue as bright as the tinted paper, a mark of one pixel, the
 *   value's own mark not painted while its neighbours are, no mark painted (the row is then the
 *   reference without marks, pixel for pixel), and a mark that paints the reference over a page
 *   without its decimal point;
 *   a page that is not at rest: a cover over the value that an animation fades out or holds
 *   opaque, and a page that changes once its marks are shown again;
 *   the renderer: the same pixels on another viewport, another device pixel ratio, the page
 *   displayed a quarter of a pixel narrower, the page rendered at another resolution, and the
 *   console without its fonts;
 *   and the authentic page once more after each of 32 repaints, which it has to survive unchanged,
 *   with repaints whose mark is not painted refused.
 *
 * None is the live run, and none is reported as it.
 *
 * Pixels are the same only on the renderer of the reference screenshots (reference/README.md), so
 * the controls that compare pixels run on that renderer alone and need the authentic amendment PDF
 * of 1 July 2026 (public, pinned by data/manifests/bag-al.json, never committed): at the manifest's
 * path under the repository, or where ANALYST_E2E_AMENDMENT_PDF names it, with poppler's pdftoppm.
 * Elsewhere they are skipped by name, also where the console's fonts are not loaded. These run
 * everywhere, CI included: the comparison itself, the record and the reference files, the white
 * placeholder, the console without its fonts, what the browser says of its own platform, and the
 * browser build, which must be the one the references were made with.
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
// tarifhub-4700, 2026-12-06): what this machine's pdftoppm must render for a control to say
// anything. Its size and the SHA-256 of its pixels, decoded (red, green, blue and opacity, row by
// row), not of its file: the same picture stored in other bytes is the same page.
const PAGE_25 = { width: 910, height: 1287, pixels_sha256: "260df9bc091cc6645203b2042fbb2b2b615bd8f4ae819087908ec0cb9a13126e" };
// The two screenshots the curator approved (Erhan Ünlü, 2026-12-06, reference/README.md). A
// reference that is replaced is replaced here too, by hand.
const APPROVED = {
  marks_shown: "ac22e69e9aab2c0874c2d0c1a2814cd48b86eda9044c521c768a6b1e0b92521d",
  marks_hidden: "17e9644286add6d1bfff896e00865c1f43d25a7b54ce9fd4b4b4ca88e61bc8e1",
};
// In how many pixels of the row the two differ: the console's three marks and their frames
// (counted from the two files on 2026-12-06, with another decoder than the check's).
const MARKED_PIXELS = 1316;
const PLACEHOLDER = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGP4//8/AAX+Av4N70a4AAAAAElFTkSuQmCC",
  "base64",
);

/** Skips the test unless it runs where a pixel means something: the references' browser, on the
 * system and the processor the browser itself names, with the original. The console's fonts are
 * asked for once the drawer is open (``openWith``). */
async function onTheReferenceRenderer(browser: Browser): Promise<void> {
  test.skip(!fs.existsSync(ORIGINAL), "the authentic amendment PDF is not on this machine (ANALYST_E2E_AMENDMENT_PDF)");
  const here = { chromium: browser.version(), ...(await platformOf(browser)) };
  const { chromium, platform, architecture, bitness } = RECORD.renderer;
  test.skip(
    JSON.stringify(here) !== JSON.stringify({ chromium, platform, architecture, bitness }),
    "this is not the renderer of the reference screenshots: pixels are compared on that one alone",
  );
}

/** Why a control that compares pixels says nothing with these fonts loaded; null with the references'. */
function withoutTheFonts(fonts: string[]): string | null {
  const wanted: string[] = RECORD.renderer.fonts;
  if (JSON.stringify(fonts) === JSON.stringify(wanted)) return null;
  return `the console's fonts are not loaded here (${fonts.join(", ") || "none"} of ${wanted.join(", ")}): the drawer is laid out with them, and pixels are compared on the references' renderer alone`;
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

/** ``png`` shows page 25 as the Analyst API serves it, whatever bytes store it. */
function expectPage25(png: Buffer): void {
  const picture = decodePng(png);
  expect(
    { width: picture.width, height: picture.height, pixels_sha256: createHash("sha256").update(picture.data).digest("hex") },
    "this machine's pdftoppm does not render page 25 as the installation of the reference screenshots serves it: the controls say nothing here",
  ).toEqual(PAGE_25);
}

/** Page 25 as the Analyst API serves it. */
function page25(pdf: Buffer, testInfo: TestInfo): Buffer {
  const png = rendered(pdf, testInfo);
  expectPage25(png);
  return png;
}

async function openPage25(page: Page): Promise<Locator> {
  await page.goto("/change-analyst/vergleichsarm");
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

/** The drawer on page 25 with ``image`` as the page image and the pinned original behind its link.
 * Skips the test, by name, where the console's fonts are not the references': a control that
 * compares pixels says nothing there. */
async function openWith(page: Page, image: Buffer, pdf: Buffer): Promise<Locator> {
  await page.route(IMAGE, (route) => route.fulfill({ contentType: "image/png", body: image }));
  await page.route(SOURCE, (route) => route.fulfill({ contentType: "application/pdf", body: pdf }));
  const viewer = await openPage25(page);
  const reason = withoutTheFonts(await loadedFonts(page));
  test.skip(reason !== null, reason ?? "");
  return viewer;
}

// --------------------------------------------------------------------------- //
// Staging: the page image as numbers, and one more mark
// --------------------------------------------------------------------------- //

/** One part of a PNG: its length, its name, its content and their checksum. */
function chunk(type: string, body: Buffer): Buffer {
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
}

function encodePng({ width, height, data }: Picture): Buffer {
  const header = Buffer.alloc(13);
  header.writeUInt32BE(width, 0);
  header.writeUInt32BE(height, 4);
  header.set([8, 6, 0, 0, 0], 8);
  const raw = Buffer.alloc(height * (width * 4 + 1));
  for (let y = 0; y < height; y++) data.copy(raw, y * (width * 4 + 1) + 1, y * width * 4, (y + 1) * width * 4);
  return Buffer.concat([Buffer.from("89504e470d0a1a0a", "hex"), chunk("IHDR", header), chunk("IDAT", zlib.deflateSync(raw)), chunk("IEND", Buffer.alloc(0))]);
}

/** ``png`` with one more part between its header and its pixels. */
const withPart = (png: Buffer, type: string, body: number[] | Buffer) => Buffer.concat([png.subarray(0, 33), chunk(type, Buffer.from(body)), png.subarray(33)]);

type Shot = "marks_shown" | "marks_hidden";
const SHOTS: Shot[] = ["marks_shown", "marks_hidden"];
/** A reference screenshot, as committed: opened under the check's own name for it, never under one a record gives. */
const referenceFile = (shot: Shot): Buffer => fs.readFileSync(path.join(REFERENCE, REFERENCE_FILES[shot]));
/** A reading as the references' renderer gives it of the authentic page, at rest. */
const authenticReading = (): RowReading => ({
  renderer: RECORD.renderer,
  page: { x: 533, y: 208, ...RECORD.page_css },
  marks_shown: referenceFile("marks_shown"),
  marks_hidden: referenceFile("marks_hidden"),
  unsettled: [],
});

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

/**
 * A cover over the value «16.6», in the paper's colour: an element of the page, not one of the
 * console's marks, so it stays when they are hidden. ``style`` says how it is painted. Returns
 * where it is, in pixels of the row.
 */
async function addCover(viewer: Locator, style: string, keyframes = ""): Promise<Box> {
  const at = (await viewer.getByTestId("viewer-image").locator("img").boundingBox())!;
  const box = (await (await valueMark(viewer)).boundingBox())!;
  const rect = { x: box.x - at.x, y: box.y - at.y, width: box.width, height: box.height };
  await viewer.getByTestId("viewer-image").evaluate(
    (frame, { rect, style, keyframes, paper }) => {
      const sheet = document.createElement("style");
      sheet.textContent = keyframes;
      document.head.append(sheet);
      const cover = document.createElement("div");
      cover.style.cssText = `position: absolute; left: ${rect.x}px; top: ${rect.y}px; width: ${rect.width}px; height: ${rect.height}px; background: rgb(${paper}); ${style}`;
      frame.append(cover);
    },
    { rect, style, keyframes, paper: PAPER.join(", ") },
  );
  return cssInTheRow(rect);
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

/** In how many pixels of ``box`` (of the row) the two reference screenshots differ: what the console's marks paint there. */
function markedWithin(box: Box): number {
  const [shown, hidden] = SHOTS.map((shot) => decodePng(referenceFile(shot)));
  let marked = 0;
  for (let y = Math.max(0, box.y0); y < Math.min(ROW.height, box.y1); y++) {
    for (let x = Math.max(0, box.x0); x < Math.min(ROW.width, box.x1); x++) {
      if (pixel(shown, x, y).join() !== pixel(hidden, x, y).join()) marked += 1;
    }
  }
  return marked;
}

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
  expect(reading.unsettled, "the staged page is at rest: it is refused for its pixels").toEqual([]);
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
    ["reading.json", JSON.stringify({ renderer: reading.renderer, page: reading.page, unsettled: reading.unsettled, differences }, null, 1)],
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

test("a PNG is read whole or not at all: one that says how its pixels are to be shown, is damaged, breaks off, goes on or holds a part PNG does not have that way is refused", () => {
  const paper = encodePng(plain(6, 4, PAPER));
  const refused = (png: Buffer, why: string) => expect(() => difference(png, paper), why).toThrow(`a PNG ${why}: not read`);
  const [header, pixels] = [paper.subarray(16, 29), paper.subarray(41, 41 + paper.readUInt32BE(33))];
  const built = (...parts: Buffer[]) => Buffer.concat([paper.subarray(0, 8), ...parts, chunk("IEND", Buffer.alloc(0))]);
  expect(difference(built(chunk("IHDR", header), chunk("IDAT", pixels)), paper).pixels, "the staging builds the same file").toBe(0);

  // beside the pixels: which colour is transparent, which gamma or colour profile applies, further frames
  const besides: [string, number[]][] = [
    ["tRNS", [0, 189, 0, 214, 0, 238]],
    ["gAMA", [0, 0, 0x7a, 0x12]],
    ["sRGB", [0]],
    ["cHRM", Array(32).fill(1)],
    ["iCCP", [...Buffer.from("x\0\0"), ...zlib.deflateSync(Buffer.alloc(8))]],
    ["acTL", [0, 0, 0, 2, 0, 0, 0, 0]],
  ];
  for (const [type, body] of besides) refused(withPart(paper, type, body), `with a part that is not read (${type}): it may say how the pixels are to be shown`);
  // the pixel density changes no pixel, and pdftoppm writes it
  expect(difference(withPart(paper, "pHYs", [0, 0, 0x10, 0xea, 0, 0, 0x10, 0xea, 1]), paper).pixels).toBe(0);

  const damaged = Buffer.from(paper);
  damaged[45] ^= 1; // one bit of the packed pixels
  refused(damaged, "with a damaged part (IDAT)");
  refused(Buffer.concat([paper, Buffer.from([0])]), "with bytes after its end");
  refused(Buffer.concat([paper, chunk("IDAT", pixels)]), "with bytes after its end");
  refused(paper.subarray(0, paper.length - 5), "that breaks off");
  refused(paper.subarray(0, paper.length - 12), "without its end");
  refused(Buffer.from("GIF89a, and nothing of a PNG"), "that does not begin as one");
  refused(withPart(paper, "IHDR", header), "that does not begin with its one header");
  refused(built(chunk("IDAT", pixels)), "that does not begin with its one header");

  // the pixels in two parts are the same pixels, as long as nothing stands between the parts
  const [first, second] = [pixels.subarray(0, 7), pixels.subarray(7)];
  expect(difference(built(chunk("IHDR", header), chunk("IDAT", first), chunk("IDAT", second)), paper).pixels).toBe(0);
  const density = [0, 0, 0x10, 0xea, 0, 0, 0x10, 0xea, 1]; // 4330 pixels a metre each way
  const between = built(chunk("IHDR", header), chunk("IDAT", first), chunk("pHYs", Buffer.from(density)), chunk("IDAT", second));
  refused(between, "that states its pixel density after its pixels");

  const kind = (change: (header: Buffer) => void) => {
    const other = Buffer.from(header);
    change(other);
    return built(chunk("IHDR", other), chunk("IDAT", pixels));
  };
  for (const [index, value] of [[8, 16], [9, 3], [9, 0], [12, 1]]) {
    refused(kind((other) => void (other[index] = value)), "of another kind than 8-bit RGB or RGBA"); // 16 bits, a palette, grey, interlaced
  }
  refused(kind((other) => void other.writeUInt32BE(5, 4)), "whose pixels are not all there"); // one row more than the file holds

  // An undamaged part is not yet a part as PNG has it. A picture of no size, with the packed
  // pixels such a picture would have (a filter byte a row and nothing else):
  const sized = (width: number, height: number) => {
    const other = Buffer.from(header);
    other.writeUInt32BE(width, 0);
    other.writeUInt32BE(height, 4);
    return built(chunk("IHDR", other), chunk("IDAT", zlib.deflateSync(Buffer.alloc(height * (width * 4 + 1)))));
  };
  expect(decodePng(sized(1, 1)), "the staging builds a picture that is read").toMatchObject({ width: 1, height: 1 });
  refused(sized(0, 4), "of no size");
  refused(sized(4, 0), "of no size");
  // an end that holds a byte
  refused(Buffer.concat([paper.subarray(0, paper.length - 12), chunk("IEND", Buffer.from([0]))]), "whose end holds bytes");
  // the pixel density: nine bytes, in pixels a metre or in no unit, once, before the pixels
  expect(difference(withPart(paper, "pHYs", [...density.slice(0, 8), 0]), paper).pixels, "in no unit, which PNG has too").toBe(0);
  // Two densities that differ name pixels that are not square: a viewer that follows them shows
  // the row in other proportions than its samples have, which no comparison of samples sees.
  for (const unit of [0, 1]) refused(withPart(paper, "pHYs", [...density.slice(0, 4), 0, 0, 0x21, 0xd4, unit]), "whose pixels are not square");
  refused(withPart(paper, "pHYs", [0]), "whose pixel density is not written as PNG writes it");
  refused(withPart(paper, "pHYs", [...density, 0]), "whose pixel density is not written as PNG writes it");
  refused(withPart(paper, "pHYs", [...density.slice(0, 8), 2]), "whose pixel density is not written as PNG writes it");
  refused(withPart(withPart(paper, "pHYs", density), "pHYs", density), "that states its pixel density twice");
  refused(built(chunk("IHDR", header), chunk("IDAT", pixels), chunk("pHYs", Buffer.from(density))), "that states its pixel density after its pixels");
  refused(built(chunk("IHDR", header), chunk("IDAT", pixels), chunk("pHYs", Buffer.from([0]))), "that states its pixel density after its pixels");
  // The packed pixels end where their parts end. Unpacking stops at the end of the packed
  // stream, so what follows it in the same part, or in a part of its own, would not be read
  const after = (...more: Buffer[]) => built(chunk("IHDR", header), ...more);
  refused(after(chunk("IDAT", Buffer.concat([pixels, Buffer.from([1, 2, 3])]))), "with bytes after its packed pixels");
  refused(after(chunk("IDAT", Buffer.concat([pixels, pixels]))), "with bytes after its packed pixels"); // the pixels once more
  refused(after(chunk("IDAT", pixels), chunk("IDAT", Buffer.from([1, 2, 3]))), "with bytes after its packed pixels");
});

/** The pixels the browser's own decoder reads from ``png``: red, green, blue and opacity, row by row. */
async function browserReads(page: Page, png: Buffer): Promise<Buffer> {
  const read = await page.evaluate(async (base64) => {
    const bytes = Uint8Array.from(atob(base64), (c) => c.charCodeAt(0));
    const bitmap = await createImageBitmap(new Blob([bytes], { type: "image/png" }), { colorSpaceConversion: "none", premultiplyAlpha: "none" });
    const canvas = new OffscreenCanvas(bitmap.width, bitmap.height);
    const context = canvas.getContext("2d")!;
    context.drawImage(bitmap, 0, 0);
    return Array.from(context.getImageData(0, 0, bitmap.width, bitmap.height).data);
  }, png.toString("base64"));
  return Buffer.from(read);
}

test("the reference screenshots are the two the curator approved, the files their record names, and the browser reads the same pixels from them", async ({ page }) => {
  for (const shot of SHOTS) {
    const png = referenceFile(shot);
    expect(RECORD.images[shot].file, `${shot}: the record names the file by the check's name for it`).toBe(REFERENCE_FILES[shot]);
    expect(RECORD.images[shot].sha256, `${shot}: the record names the approved screenshot`).toBe(APPROVED[shot]);
    expect(createHash("sha256").update(png).digest("hex")).toBe(RECORD.images[shot].sha256);
    const ours = decodePng(png);
    expect({ width: ours.width, height: ours.height }).toEqual({ width: ROW.width, height: ROW.height });
    // the browser's own decoder, as a second reading of the file
    expect((await browserReads(page, png)).equals(ours.data), `${shot}: decoded as the browser decodes it`).toBe(true);
  }
  // what the console's marks paint: the pixels in which the two differ
  expect(markedWithin({ x0: 0, y0: 0, x1: ROW.width, y1: ROW.height })).toBe(MARKED_PIXELS);
});

test("a PNG that names a transparent colour beside its pixels is two pictures: the browser shows one, its pixels are the other, and the comparison reads neither", async ({ page }) => {
  // the reference without marks, and beside its pixels the paper's colour named as transparent
  const reference = referenceFile("marks_hidden");
  const crafted = withPart(reference, "tRNS", [0, PAPER[0], 0, PAPER[1], 0, PAPER[2]]);
  const pixels = decodePng(reference);
  let ofPaper = 0;
  for (let i = 0; i < pixels.width * pixels.height; i++) if (pixels.data.subarray(4 * i, 4 * i + 3).equals(Buffer.from(PAPER))) ofPaper += 1;
  expect(ofPaper).toBeGreaterThan(1000);
  // a browser shows no paper where the file says the paper's colour is transparent
  const shown = await browserReads(page, crafted);
  let transparent = 0;
  for (let i = 0; i < pixels.width * pixels.height; i++) if (shown[4 * i + 3] === 0) transparent += 1;
  expect(transparent).toBe(ofPaper);
  // packed, the pixels are the reference's own: a reading of the pixels alone would call the two files one picture
  expect(crafted.subarray(33 + 18).equals(reference.subarray(33))).toBe(true);
  expect(() => difference(crafted, reference)).toThrow("a PNG with a part that is not read (tRNS): it may say how the pixels are to be shown: not read");
  expect(() => difference(reference, crafted)).toThrow("a PNG with a part that is not read (tRNS)");
});

/** The reference folder as a control forges it: the committed record and files, changed by ``forge``. */
function forgedFolder(name: string, forge: (record: typeof RECORD, files: Record<string, Buffer>) => void): string {
  const record = JSON.parse(JSON.stringify(RECORD));
  const files: Record<string, Buffer> = {};
  for (const shot of SHOTS) files[REFERENCE_FILES[shot]] = referenceFile(shot);
  forge(record, files);
  const folder = test.info().outputPath(name);
  fs.mkdirSync(folder, { recursive: true });
  fs.writeFileSync(path.join(folder, "page-25-row-4700.json"), JSON.stringify(record));
  for (const [file, content] of Object.entries(files)) fs.writeFileSync(path.join(folder, file), content);
  return folder;
}

test("the record of the reference screenshots is read only where it is of this check: a forged one accepts no row, with marks or without", () => {
  // a reading as the references' renderer gives it of the authentic page, and one of a row on which no mark is painted
  const authentic = authenticReading();
  const [shown, hidden] = [authentic.marks_shown, authentic.marks_hidden];
  const unmarked: RowReading = { ...authentic, marks_shown: hidden };
  expectAuthenticRow(authentic);
  expectAuthenticRow(authentic, forgedFolder("untouched", () => {}));
  expect(() => expectAuthenticRow(unmarked)).toThrow(`with the console's marks is not the reference screenshot: ${MARKED_PIXELS} of ${ROW.width * ROW.height} pixels differ`);
  // every pixel the reference's, and the page moved meanwhile
  const moving = { ...authentic, unsettled: ["an animation is in effect (fade, running) on <div>"] };
  expect(() => expectAuthenticRow(moving)).toThrow(/the page was not at rest while the row was read/);

  const [shownName, sha256] = [REFERENCE_FILES.marks_shown, (bytes: Buffer) => createHash("sha256").update(bytes).digest("hex")];
  const notOfThisCheck = /the record of the reference screenshots \(page-25-row-4700\.json\) is not of this check/;
  const forgeries: [string, RegExp, Parameters<typeof forgedFolder>[1]][] = [
    // the record names the screenshot without marks for both
    ["one-file-twice", notOfThisCheck, (record) => void (record.images.marks_shown = record.images.marks_hidden)],
    // the screenshot without marks, stored under the other's name too
    ["one-hash-twice", notOfThisCheck, (record, files) => void ((files[shownName] = hidden), (record.images.marks_shown.sha256 = record.images.marks_hidden.sha256))],
    ["another-original", notOfThisCheck, (record) => void (record.source_sha256 = "0".repeat(64))],
    ["another-row", notOfThisCheck, (record) => void (record.row_css = { ...record.row_css, y: record.row_css.y + ROW.height })],
    ["a-third-screenshot", notOfThisCheck, (record) => void (record.images.marks_blurred = record.images.marks_hidden)],
    ["another-file-name", notOfThisCheck, (record, files) => void ((files["row.png"] = shown), (record.images.marks_shown.file = "row.png"))],
    ["no-hash", notOfThisCheck, (record) => void delete record.images.marks_hidden.sha256],
    // the row without marks under the other's name, in other bytes and with their own hash
    [
      "one-row-in-other-bytes",
      /the two reference screenshots show the same row/,
      (record, files) => void ((files[shownName] = encodePng(decodePng(hidden))), (record.images.marks_shown.sha256 = sha256(files[shownName]))),
    ],
    ["a-file-its-record-does-not-name", /is not the file its record names/, (_record, files) => void (files[shownName] = hidden)],
  ];
  for (const [name, why, forge] of forgeries) {
    const folder = forgedFolder(name, forge);
    for (const reading of [authentic, unmarked]) expect(() => expectAuthenticRow(reading, folder), name).toThrow(why);
  }
});

test("a reference screenshot is opened under the check's own two names alone: a file a forged record names elsewhere is refused and not opened", () => {
  const authentic = authenticReading();
  // the record names a file outside its folder for the row with marks. That file is there and is
  // the authentic screenshot, so its hash is the record's: only its name and its place are wrong
  const folder = forgedFolder("names-a-file-elsewhere", (record, files) => {
    delete files[REFERENCE_FILES.marks_shown];
    record.images.marks_shown.file = "../elsewhere.png";
  });
  const elsewhere = path.join(path.dirname(folder), "elsewhere.png");
  fs.writeFileSync(elsewhere, authentic.marks_shown);

  // every file the check opens while it is asked, by the path it opens it under
  const itself = fs as unknown as { readFileSync: (...given: unknown[]) => unknown };
  const real = itself.readFileSync;
  const opened: string[] = [];
  itself.readFileSync = (...given: unknown[]) => {
    opened.push(path.resolve(String(given[0])));
    return real(...given);
  };
  const notOfThisCheck = /the record of the reference screenshots \(page-25-row-4700\.json\) is not of this check/;
  try {
    expect(() => expectAuthenticRow(authentic, folder)).toThrow(notOfThisCheck);
    expect(() => differencesFromReference(authentic, folder)).toThrow(notOfThisCheck);
  } finally {
    itself.readFileSync = real;
  }
  expect(opened, "the record itself was opened: the list is of what the check opens").toContain(path.join(folder, "page-25-row-4700.json"));
  expect(opened, "the file the record names elsewhere was not opened").not.toContain(elsewhere);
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
  const notWhite = difference(referenceFile("marks_hidden"), white).pixels;
  expect(notWhite).toBeGreaterThan((blank.width * blank.height) / 2);
  expect(differences.marks_hidden.pixels).toBe(notWhite);
  expect(differences.marks_shown.pixels).toBeGreaterThan(0);
  expect(() => expectAuthenticRow(reading)).toThrow();
});

test("negative control: the white 1 x 1 page image fails the visual check although the original's hash passes", async ({ page, browser }, testInfo) => {
  await onTheReferenceRenderer(browser);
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
  await onTheReferenceRenderer(browser);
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
  expectPage25(again); // and it is page 25 for the controls: a pdftoppm that packs the page otherwise renders the same page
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
    await onTheReferenceRenderer(browser);
    const pdf = original();
    const authentic = page25(pdf, testInfo);
    const staged = withDigit(authentic, digit.page === 25 ? authentic : rendered(pdf, testInfo, digit.page), digit.ink, at);
    await testInfo.attach("page-25.png", { body: staged.png, contentType: "image/png" });
    const where = inTheRow(staged.changed);
    await expectRefused(page, await openWith(page, staged.png, pdf), testInfo, { marks_shown: where, marks_hidden: where });
  });
}

test("negative control: page 25 with the decimal point of «16.6» erased (it reads 166) fails the visual check", async ({ page, browser }, testInfo) => {
  await onTheReferenceRenderer(browser);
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
  await onTheReferenceRenderer(browser);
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
  await onTheReferenceRenderer(browser);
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
  await onTheReferenceRenderer(browser);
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
  await onTheReferenceRenderer(browser);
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
  await onTheReferenceRenderer(browser);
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
  await onTheReferenceRenderer(browser);
  const viewer = await openAuthentic(page, testInfo);
  const bar = { x: 158, y: 105, width: 6, height: 1 };
  await addMark(viewer, bar, "rgb(12, 74, 110)"); // the brand's navy
  await expectRefused(page, viewer, testInfo, { marks_shown: cssInTheRow(bar), marks_hidden: "same" });
});

test("finding l: an amber point of a mark between the «1» and the «6», as bright as the tinted paper, fails the visual check", async ({ page, browser }, testInfo) => {
  await onTheReferenceRenderer(browser);
  const viewer = await openAuthentic(page, testInfo);
  const point = { x: 163, y: 112, width: 1, height: 2 };
  await addMark(viewer, point, "rgb(255, 198, 0)");
  await expectRefused(page, viewer, testInfo, { marks_shown: cssInTheRow(point), marks_hidden: "same" });
});

test("negative control: a mark of one pixel in the tint's own colour, a level lighter, fails the visual check in that one pixel", async ({ page, browser }, testInfo) => {
  await onTheReferenceRenderer(browser);
  const viewer = await openAuthentic(page, testInfo);
  // blank paper under one of the console's marks: without the marks the paper's own colour, with them
  // the tint laid on it, and no ink of a character or of the line through the old value
  const at = { x: 159, y: 110 };
  const [column, row] = [at.x - ROW.x, at.y - ROW.y];
  expect(pixel(decodePng(referenceFile("marks_hidden")), column, row), "the paper, blank").toEqual(PAPER);
  const [red, green, blue] = pixel(decodePng(referenceFile("marks_shown")), column, row);
  expect([red, green, blue], "under a mark: the mark's tint on the paper").toEqual([154, 204, 237]);
  await addMark(viewer, { ...at, width: 1, height: 1 }, `rgb(${red}, ${green}, ${blue + 1})`);
  const differences = await expectRefused(page, viewer, testInfo, { marks_shown: cssInTheRow({ ...at, width: 1, height: 1 }), marks_hidden: "same" });
  expect(differences.marks_shown).toEqual({
    pixels: 1,
    within: { x0: column, y0: row, x1: column + 1, y1: row + 1 },
    first: `the first in column ${column}, row ${row}: rgba(${red}, ${green}, ${blue + 1}, 255) against the reference's rgba(${red}, ${green}, ${blue}, 255)`,
  });
});

test("negative control: the mark over the value not painted, its neighbours painted, fails the visual check", async ({ page, browser }, testInfo) => {
  await onTheReferenceRenderer(browser);
  const viewer = await openAuthentic(page, testInfo);
  const own = await valueMark(viewer);
  const at = (await viewer.getByTestId("viewer-image").locator("img").boundingBox())!;
  const box = (await own.boundingBox())!;
  await own.evaluate((mark) => mark.style.setProperty("visibility", "hidden", "important"));
  // the mark and its frame of two pixels around it
  const frame = { x: box.x - at.x - 2, y: box.y - at.y - 2, width: box.width + 4, height: box.height + 4 };
  const differences = await expectRefused(page, viewer, testInfo, { marks_shown: cssInTheRow(frame), marks_hidden: "same" });
  // that mark is gone and nothing is painted in its place: where the row is not the reference with
  // the marks it is the reference without them, pixel for pixel, and the other two marks are still there
  const [row, shown, hidden] = [(await readDisplayedPage(page, viewer)).marks_shown, ...SHOTS.map(referenceFile)].map(decodePng);
  const counted = { as_without_marks: 0, as_neither: 0 };
  for (let y = 0; y < ROW.height; y++) {
    for (let x = 0; x < ROW.width; x++) {
      const here = pixel(row, x, y).join();
      if (here !== pixel(shown, x, y).join()) counted[here === pixel(hidden, x, y).join() ? "as_without_marks" : "as_neither"] += 1;
    }
  }
  expect(counted).toEqual({ as_without_marks: differences.marks_shown.pixels, as_neither: 0 });
  expect(differences.marks_shown.pixels).toBeLessThan(markedWithin(cssInTheRow(frame)) + 1);
  expect(differences.marks_shown.pixels).toBeLessThan(MARKED_PIXELS);
});

test("negative control: marks that are not painted fail the visual check: the row is then the reference without marks, in every pixel", async ({ page, browser }, testInfo) => {
  await onTheReferenceRenderer(browser);
  const viewer = await openAuthentic(page, testInfo);
  await page.addStyleTag({ content: '[data-testid="viewer-mark"] { background: transparent !important; outline: 0 !important; }' });
  const differences = await expectRefused(page, viewer, testInfo, { marks_shown: { x0: 0, y0: 0, x1: ROW.width, y1: ROW.height }, marks_hidden: "same" });
  // none of the three marks is left, not one or two of them: the row with the marks "shown" is the
  // reference without marks, and differs from the one with marks in every pixel the marks paint
  expect(differences.marks_shown.pixels).toBe(MARKED_PIXELS);
  expect(difference((await readDisplayedPage(page, viewer)).marks_shown, referenceFile("marks_hidden")).pixels).toBe(0);
});

test("negative control: a mark that paints the reference over a page without its decimal point is the reference with the marks, and fails without them", async ({ page, browser }, testInfo) => {
  await onTheReferenceRenderer(browser);
  const pdf = original();
  const erased = repainted(page25(pdf, testInfo), (picture) => {
    for (let y = POINT.y0 - 1; y < POINT.y1 + 1; y++) {
      for (let x = POINT.x0 - 1; x < POINT.x1 + 1; x++) paint(picture, x, y, PAPER);
    }
  });
  const viewer = await openWith(page, erased, pdf);
  // what a mark could do at worst: show a person exactly the reference's row, over a page that says 166
  const reference = referenceFile("marks_shown");
  await addMark(viewer, ROW, `url(data:image/png;base64,${reference.toString("base64")})`);
  await expectRefused(page, viewer, testInfo, { marks_shown: "same", marks_hidden: inTheRow(POINT) });
});

// --------------------------------------------------------------------------- //
// A page that is not at rest
// --------------------------------------------------------------------------- //

for (const [told, name, keyframes, style] of [
  ["that an animation fades out over ten minutes", "cover-fades", "@keyframes cover-fades { from { opacity: 1; } to { opacity: 0; } }", "animation: cover-fades 600s linear forwards;"],
  ["transparent by its own style, that an endless animation holds opaque", "cover-holds", "@keyframes cover-holds { from { opacity: 1; } to { opacity: 1; } }", "opacity: 0; animation: cover-holds 1s linear infinite;"],
] as const) {
  test(`negative control: a cover over the value ${told} is read as it is painted, and the page is refused as not at rest`, async ({ page, browser }, testInfo) => {
    await onTheReferenceRenderer(browser);
    test.setTimeout(60_000);
    const viewer = await openAuthentic(page, testInfo);
    const cover = await addCover(viewer, style, keyframes);
    const reading = await readDisplayedPage(page, viewer);
    const differences = differencesFromReference(reading);
    await attach(testInfo, reading, differences);
    // a person sees the cover and not the value, and so does the reading: nothing is wound on or set back for it
    for (const shot of SHOTS) {
      expect(differences[shot].pixels, `${shot}: the cover is in the screenshot`).toBeGreaterThan(0);
      expect(inside(differences[shot].within!, cover), `${shot}: and nothing else differs`).toBe(true);
    }
    expect(reading.unsettled).toContain(`an animation is in effect (${name}, running) on <div>`);
    expect(() => expectAuthenticRow(reading)).toThrow(/the page was not at rest while the row was read/);
  });
}

test("negative control: a page that covers the value once its marks are shown again is the reference in both screenshots, and is refused for what it did meanwhile", async ({ page, browser }, testInfo) => {
  await onTheReferenceRenderer(browser);
  const viewer = await openAuthentic(page, testInfo);
  const at = (await viewer.getByTestId("viewer-image").locator("img").boundingBox())!;
  const box = (await (await valueMark(viewer)).boundingBox())!;
  // the page watches for a stylesheet that is taken out of it, and then covers the value
  await viewer.getByTestId("viewer-image").evaluate(
    (frame, { rect, paper }) => {
      new MutationObserver((records) => {
        if (!records.some((record) => [...record.removedNodes].some((node) => node.nodeName === "STYLE"))) return;
        const cover = document.createElement("div");
        cover.style.cssText = `position: absolute; left: ${rect.x}px; top: ${rect.y}px; width: ${rect.width}px; height: ${rect.height}px; background: rgb(${paper});`;
        frame.append(cover);
      }).observe(document.documentElement, { childList: true });
    },
    { rect: { x: box.x - at.x, y: box.y - at.y, width: box.width, height: box.height }, paper: PAPER.join(", ") },
  );
  const reading = await readDisplayedPage(page, viewer);
  const differences = differencesFromReference(reading);
  await attach(testInfo, reading, differences);
  expect([differences.marks_shown.pixels, differences.marks_hidden.pixels], "the two screenshots are the references").toEqual([0, 0]);
  expect(reading.unsettled).toEqual([
    expect.stringMatching(/^the document changed \(childList of <div>\)$/),
    expect.stringMatching(/^with its marks shown again the row is not what it was before they were hidden: \d+ pixels differ /),
  ]);
  expect(() => expectAuthenticRow(reading)).toThrow(/the page was not at rest while the row was read/);
  // and what a person sees from then on is not the reference
  const afterwards = differencesFromReference(await readDisplayedPage(page, viewer));
  expect(afterwards.marks_shown.pixels).toBeGreaterThan(0);
});

// --------------------------------------------------------------------------- //
// The renderer
// --------------------------------------------------------------------------- //

test("the check names the system and the processor in the browser's own words, whatever node:os says of this process, also of a browser it is asked of for the first time", async ({ page, browser }) => {
  const itself = os as unknown as { platform: () => string; arch: () => string };
  const real = { platform: itself.platform, arch: itself.arch };
  await page.route(IMAGE, (route) => route.fulfill({ contentType: "image/png", body: PLACEHOLDER }));
  const viewer = await openPage25(page);
  // a page of the test's own context names the system of the project's device descriptor: no fact about the renderer
  const descriptor = await page.evaluate(async () => {
    const hints = (navigator as Navigator & { userAgentData: { getHighEntropyValues(wanted: string[]): Promise<{ platform: string }> } }).userAgentData;
    return { user_agent: navigator.userAgent, platform: (await hints.getHighEntropyValues(["platform"])).platform };
  });
  expect(descriptor.user_agent).toContain("Windows NT");
  expect(descriptor.platform).toBe("Windows");

  // A browser of its own, which the check has not been asked of: what the check says of it is
  // not an answer it kept from an earlier control. Launched before node:os is made to lie. The
  // lie changes the module's own functions: a copy of them taken earlier is not reached by it.
  const fresh = await browser.browserType().launch();
  Object.assign(itself, { platform: () => "plan9", arch: () => "vax" });
  try {
    // What that browser says of itself, read here apart from the check. Its own user agent, asked
    // of the browser and of no page, so no context's setting is in it:
    const session = await fresh.newBrowserCDPSession();
    const own: string = (await session.send("Browser.getVersion")).userAgent;
    await session.detach();
    // and its hints, on a page of a context whose user agent is explicitly unset
    const context = await fresh.newContext({ userAgent: undefined });
    await context.route("https://asked-by-the-control.invalid/", (route) => route.fulfill({ contentType: "text/html", body: "<!doctype html><title>control</title>" }));
    const asked = await context.newPage();
    await asked.goto("https://asked-by-the-control.invalid/");
    const said = await asked.evaluate(async () => {
      const hints = (navigator as Navigator & { userAgentData: { getHighEntropyValues(wanted: string[]): Promise<Record<string, string>> } }).userAgentData;
      const { platform, architecture, bitness } = await hints.getHighEntropyValues(["platform", "architecture", "bitness"]);
      return { user_agent: navigator.userAgent, hints: { platform, architecture, bitness } };
    });
    await context.close();
    expect(said.user_agent, "the context asked has the browser's own user agent").toBe(own);
    // the two agree on the system, each in its own words
    const inUserAgent = ({ macOS: "Macintosh", Linux: "Linux", Windows: "Windows NT" } as Record<string, string>)[said.hints.platform];
    expect(inUserAgent, `the browser names a system this control knows (${said.hints.platform})`).toBeDefined();
    expect(own).toContain(inUserAgent);
    expect(said.hints.architecture).toMatch(/^(arm|x86)$/);
    expect(said.hints.bitness).toMatch(/^(32|64)$/);

    expect(await platformOf(fresh), "of a browser asked for the first time, while node:os says plan9 on a vax").toEqual(said.hints);
    // the reading of the page names the same, and what the record of the references names
    const { renderer } = await readDisplayedPage(page, viewer);
    expect(renderer).toMatchObject(said.hints);
    expect(Object.keys(renderer).sort(), "and names what the record of the references names").toEqual(Object.keys(RECORD.renderer).sort());
  } finally {
    Object.assign(itself, real);
    await fresh.close();
  }
});

test("the console without its fonts is another renderer: the reading says so, the check refuses it for the fonts alone, and the controls that compare pixels are skipped by name", async ({ page }) => {
  // The fonts alone: a reading that is the references' in every pixel and in everything else it
  // says of its renderer is accepted, and refused once it names other fonts. Staged from the
  // record and the reference files, so it is the same on every machine.
  const authentic = authenticReading();
  expectAuthenticRow(authentic);
  for (const fonts of [[], ["Inter"], ["Inter", "JetBrains Mono", "Times New Roman"]]) {
    const reading = { ...authentic, renderer: { ...RECORD.renderer, fonts } };
    expect(() => expectAuthenticRow(reading), `with the fonts ${fonts.join(", ") || "none"}`).toThrow(/this renderer is not the one the reference screenshots were made with/);
  }

  await page.route(/fonts\.(googleapis|gstatic)\.com/, (route) => route.abort());
  await page.route(IMAGE, (route) => route.fulfill({ contentType: "image/png", body: PLACEHOLDER }));
  const viewer = await openPage25(page);
  expect(await loadedFonts(page)).toEqual([]);
  const reading = await readDisplayedPage(page, viewer);
  expect(reading.renderer.fonts).toEqual([]);
  expect(() => expectAuthenticRow(reading)).toThrow(/this renderer is not the one the reference screenshots were made with/);
  // what the controls are skipped with, and when
  expect(withoutTheFonts([])).toContain("the console's fonts are not loaded here (none of Inter, JetBrains Mono)");
  expect(withoutTheFonts(["Inter"])).toContain("the console's fonts are not loaded here (Inter of Inter, JetBrains Mono)");
  expect(withoutTheFonts(["Inter", "JetBrains Mono"])).toBeNull();
});

test("control: the authentic page is the reference again after each of 32 repaints, a mark added and removed", async ({ page, browser }, testInfo) => {
  await onTheReferenceRenderer(browser);
  test.setTimeout(180_000);
  expect(await expectSameAfterRepaints(page, await openAuthentic(page, testInfo))).toBe(32);
});

test("negative control: a repaint whose mark is not painted, or not where it was put, repaints nothing: the check of the repaints refuses it", async ({ page, browser }, testInfo) => {
  await onTheReferenceRenderer(browser);
  const viewer = await openAuthentic(page, testInfo);
  for (const rule of ["display: none", "visibility: hidden", "opacity: 0", "transform: translate(40px, 0)"]) {
    const sheet = await page.addStyleTag({ content: `#repaint { ${rule} !important; }` });
    await expect(expectSameAfterRepaints(page, viewer), rule).rejects.toThrow(/the mark added at \(\d+, \d+\) for a repaint is not painted as it was added, so nothing was repainted/);
    await sheet.evaluate((element) => (element as Element).remove());
  }
  // the page itself is as it was
  expectAuthenticRow(await readDisplayedPage(page, viewer));
});

test("negative control: the authentic page displayed a quarter of a pixel narrower is refused for its size, before any pixel is compared", async ({ page, browser }, testInfo) => {
  await onTheReferenceRenderer(browser);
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
  await onTheReferenceRenderer(browser);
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
    await onTheReferenceRenderer(browser);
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
    await onTheReferenceRenderer(browser);
    const pdf = original();
    const viewer = await openWith(page, page25(pdf, testInfo), pdf);
    const reading = await readDisplayedPage(page, viewer);
    await attach(testInfo, reading, differencesFromReference(reading));
    expect(reading.renderer.device_pixel_ratio).toBe(2);
    expect(() => expectAuthenticRow(reading)).toThrow(/this renderer is not the one the reference screenshots were made with/);
  });
});
