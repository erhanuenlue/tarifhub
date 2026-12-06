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
  OTHER_DIGITS,
  PAGE_SIZE,
  readDisplayedPage,
  VALUE_BOX,
  VALUE_GLYPHS,
} from "../e2e-live/original-page";

/**
 * Controls of the visual check of the live 4700.00 journey (e2e-live/original-page.ts), run on the
 * console with the MOCK Analyst API: no live stack, no model. The mock serves a white 1 x 1 PNG as
 * every page image, the stand-in the replay of 6 December 2026 showed as «page 25». The negative
 * controls prove that such a page fails the visual check, also when the original behind the
 * drawer's link has the pinned SHA-256; the positive control, that a page rendered from that
 * original passes it. The further negative controls alter that authentic page, or the marks on it,
 * in one thing each, and each must fail the check for that reason:
 *
 *   the page itself: the decimal point of «16.6» erased (the value reads 166); another digit of
 *   the same type in the place of one of its digits («18.6», «16.8», «10.6», «16.0»); a second
 *   point between the «1» and the «6» (1.6.6); one more digit after the value (16.66);
 *   the marks: the mark over the position's number opaque (the value without its row); a mark over
 *   the decimal point alone, white, in the tint's own colour and in the tinted paper's; a mark
 *   over one digit or the lower half of the value; a dark dot of a mark between the «1» and the
 *   «6»; a mark of one displayed pixel, white in a digit or grey between two; a mark on the top
 *   rows of one digit alone; the old value «21.6» covered by its mark or by a border inside it;
 *   the highlight: no mark painted; the value's own mark not painted while its neighbours are.
 *
 * Two controls keep the check from refusing the authentic page: the cell of the value composed
 * again from the original as the digit controls compose it, without another digit, passes; and at
 * another display size the decimal point is still found, the size being what is refused. None is
 * the live run, and none is reported as it.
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

/** The verified bytes of the original as a file of this test's own, for pdftoppm to read: handed
 * over its standard input, pdftoppm once waited for them without end (2026-12-06). */
function onDisk(pdf: Buffer, testInfo: TestInfo): string {
  const file = testInfo.outputPath("amendment.pdf");
  if (!fs.existsSync(file)) fs.writeFileSync(file, pdf);
  return file;
}

/** pdftoppm on one page of the original, to ``prefix``.png; it fails rather than waits. */
function render(pdf: Buffer, testInfo: TestInfo, pageNo: number, dpi: number, options: string[], prefix: string): Buffer {
  const pages = ["-f", String(pageNo), "-l", String(pageNo), "-r", String(dpi)];
  execFileSync("pdftoppm", [...pages, ...options, "-png", "-singlefile", onDisk(pdf, testInfo), prefix], { timeout: 60_000 });
  return fs.readFileSync(prefix + ".png");
}

/** Page 25 of the pinned original as the Analyst API renders it: pdftoppm at its resolution. */
function rendered(pdf: Buffer, testInfo: TestInfo): Buffer {
  return render(pdf, testInfo, 25, RENDER_DPI, [], testInfo.outputPath("page-25"));
}

/** A part of a page of the pinned original at ``dpi``: ``crop`` in pixels of that resolution. */
function cropped(
  pdf: Buffer,
  testInfo: TestInfo,
  pageNo: number,
  dpi: number,
  crop: { x: number; y: number; width: number; height: number },
): Buffer {
  const window = ["-x", String(crop.x), "-y", String(crop.y), "-W", String(crop.width), "-H", String(crop.height)];
  return render(pdf, testInfo, pageNo, dpi, window, testInfo.outputPath(`page-${pageNo}-${dpi}-${crop.x}-${crop.y}`));
}

const FINE = 8; // the cell of the value is composed at 8 times the API's resolution

/**
 * Page 25 as the API renders it, with character ``at`` of «16.6» replaced by ``digit``, another
 * digit the same file prints in the same type (``OTHER_DIGITS``, or "6": the value's own last
 * character). The cell of the value is rendered from the original at 8 times the resolution, the
 * digit's crop (its ink with a quarter of a point of its own row's paper around it) replaces the
 * character's (centred on it, on its own baseline) and the cell is averaged down 8 x 8 onto the
 * page's pixels: nothing else of the page changes. Without ``digit`` the cell is only composed
 * again, which shows what the method itself does to it.
 */
async function withDigit(page: Page, pdf: Buffer, testInfo: TestInfo, at: number, digit?: string): Promise<Buffer> {
  const coarse = RENDER_DPI / 72; // pixels of the page image per PDF point
  const fine = coarse * FINE;
  const cell = {
    x0: Math.floor((VALUE_BOX.x0 - 1) * coarse),
    y0: Math.floor((VALUE_BOX.y0 - 1.5) * coarse),
    x1: Math.ceil((VALUE_BOX.x1 + 1) * coarse),
    y1: Math.ceil((VALUE_BOX.y1 + 1) * coarse),
  };
  const window = { x: cell.x0 * FINE, y: cell.y0 * FINE, width: (cell.x1 - cell.x0) * FINE, height: (cell.y1 - cell.y0) * FINE };
  const drawn = cropped(pdf, testInfo, 25, RENDER_DPI * FINE, window);
  let swap: { digit: string; clear: number[]; at: number[] } | null = null;
  if (digit) {
    const to = VALUE_GLYPHS[at].ink;
    const from = digit === "6" ? { page: 25, word_y0: VALUE_BOX.y0, ink: VALUE_GLYPHS[3].ink } : OTHER_DIGITS[digit];
    const margin = 0.25; // points around the ink
    const source = {
      x: Math.round((from.ink.x0 - margin) * fine),
      y: Math.round((from.ink.y0 - margin) * fine),
      width: Math.round((from.ink.x1 - from.ink.x0 + 2 * margin) * fine),
      height: Math.round((from.ink.y1 - from.ink.y0 + 2 * margin) * fine),
    };
    const dx = (to.x0 + to.x1) / 2 - (from.ink.x0 + from.ink.x1) / 2;
    const dy = VALUE_BOX.y0 - from.word_y0;
    // the digits of this type have one width and one height: the digit's crop, with the paper of
    // its own row around its ink, covers the character it replaces and its margin exactly
    expect(Math.abs(to.x1 - to.x0 - (from.ink.x1 - from.ink.x0)), "the digit is as wide as the character").toBeLessThan(0.01);
    expect(Math.abs(to.y0 - from.ink.y0 - dy) + Math.abs(to.y1 - from.ink.y1 - dy), "and as high, on its line").toBeLessThan(0.01);
    const place = [Math.round(source.x + dx * fine - window.x), Math.round(source.y + dy * fine - window.y)];
    swap = {
      digit: cropped(pdf, testInfo, from.page, RENDER_DPI * FINE, source).toString("base64"),
      // the character's place, cleared: exactly the rectangle the digit's crop is drawn into
      clear: [place[0], place[1], source.width, source.height],
      at: place,
    };
  }
  const blank = await page.context().newPage();
  try {
    const encoded = await blank.evaluate(
      async ({ base, drawn, swap, cell, fine }) => {
        const load = (base64: string) =>
          createImageBitmap(new Blob([Uint8Array.from(atob(base64), (c) => c.charCodeAt(0))], { type: "image/png" }));
        const [whole, part] = [await load(base), await load(drawn)];
        const large = new OffscreenCanvas(part.width, part.height);
        const pen = large.getContext("2d")!;
        pen.drawImage(part, 0, 0);
        if (swap) {
          pen.clearRect(swap.clear[0], swap.clear[1], swap.clear[2], swap.clear[3]);
          pen.drawImage(await load(swap.digit), swap.at[0], swap.at[1]);
        }
        const pixels = pen.getImageData(0, 0, large.width, large.height).data;
        const canvas = new OffscreenCanvas(whole.width, whole.height);
        const context = canvas.getContext("2d")!;
        context.drawImage(whole, 0, 0);
        const width = cell.x1 - cell.x0;
        const height = cell.y1 - cell.y0;
        const out = context.createImageData(width, height);
        for (let y = 0; y < height; y++) {
          for (let x = 0; x < width; x++) {
            for (let channel = 0; channel < 4; channel++) {
              let sum = 0;
              for (let j = 0; j < fine; j++) {
                for (let i = 0; i < fine; i++) sum += pixels[4 * ((y * fine + j) * large.width + x * fine + i) + channel];
              }
              out.data[4 * (y * width + x) + channel] = channel === 3 ? 255 : Math.round(sum / (fine * fine));
            }
          }
        }
        context.putImageData(out, cell.x0, cell.y0);
        const bytes = new Uint8Array(await (await canvas.convertToBlob({ type: "image/png" })).arrayBuffer());
        let binary = "";
        for (let i = 0; i < bytes.length; i += 0x8000) binary += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
        return btoa(binary);
      },
      { base: rendered(pdf, testInfo).toString("base64"), drawn: drawn.toString("base64"), swap, cell, fine: FINE },
    );
    return Buffer.from(encoded, "base64");
  } finally {
    await blank.close();
  }
}

/** The drawer on page 25 with ``image`` as the page image and the pinned original behind its link. */
async function openWith(page: Page, image: Buffer, pdf: Buffer): Promise<Locator> {
  await page.route(IMAGE, (route) => route.fulfill({ contentType: "image/png", body: image }));
  await page.route(SOURCE, (route) => route.fulfill({ contentType: "application/pdf", body: pdf }));
  return openPage25(page);
}

/** ``png`` with a rectangle painted over ``box`` (pixels of the image), white unless ``paint`` is given. */
async function whitened(
  page: Page,
  png: Buffer,
  box: { x: number; y: number; width: number; height: number },
  paint = "#fff",
): Promise<Buffer> {
  const blank = await page.context().newPage();
  try {
    const encoded = await blank.evaluate(
      async ({ base64, rect, paint }) => {
        const bytes = Uint8Array.from(atob(base64), (c) => c.charCodeAt(0));
        const bitmap = await createImageBitmap(new Blob([bytes], { type: "image/png" }));
        const canvas = new OffscreenCanvas(bitmap.width, bitmap.height);
        const context = canvas.getContext("2d")!;
        context.drawImage(bitmap, 0, 0);
        context.fillStyle = paint;
        context.fillRect(rect.x, rect.y, rect.width, rect.height);
        const out = new Uint8Array(await (await canvas.convertToBlob({ type: "image/png" })).arrayBuffer());
        let binary = "";
        for (let i = 0; i < out.length; i += 0x8000) binary += String.fromCharCode(...out.subarray(i, i + 0x8000));
        return btoa(binary);
      },
      { base64: png.toString("base64"), rect: box, paint },
    );
    return Buffer.from(encoded, "base64");
  } finally {
    await blank.close();
  }
}

/** ``png`` with its part ``box`` (pixels of the image) drawn once more ``dx`` pixels to the right:
 * its ink, never its paper over what stands there. */
async function repeated(page: Page, png: Buffer, box: { x: number; y: number; width: number; height: number }, dx: number): Promise<Buffer> {
  const blank = await page.context().newPage();
  try {
    const encoded = await blank.evaluate(
      async ({ base64, rect, dx }) => {
        const bytes = Uint8Array.from(atob(base64), (c) => c.charCodeAt(0));
        const bitmap = await createImageBitmap(new Blob([bytes], { type: "image/png" }));
        const canvas = new OffscreenCanvas(bitmap.width, bitmap.height);
        const context = canvas.getContext("2d")!;
        context.drawImage(bitmap, 0, 0);
        context.globalCompositeOperation = "darken";
        context.drawImage(bitmap, rect.x, rect.y, rect.width, rect.height, rect.x + dx, rect.y, rect.width, rect.height);
        const out = new Uint8Array(await (await canvas.convertToBlob({ type: "image/png" })).arrayBuffer());
        let binary = "";
        for (let i = 0; i < out.length; i += 0x8000) binary += String.fromCharCode(...out.subarray(i, i + 0x8000));
        return btoa(binary);
      },
      { base64: png.toString("base64"), rect: box, dx },
    );
    return Buffer.from(encoded, "base64");
  } finally {
    await blank.close();
  }
}

/** One more mark of the console's, opaque (``paint``, white unless given), over ``area`` of the
 * page (PDF points): what a mark laid on the wrong place covers. A mark like the others, so it goes
 * when they are hidden. */
async function coverWithMark(
  viewer: Locator,
  area: { x0: number; y0: number; x1: number; y1: number },
  paint = "#fff",
): Promise<void> {
  await viewer.getByTestId("viewer-image").evaluate(
    (frame, { area, size, paint }) => {
      const mark = frame.querySelector('[data-testid="viewer-mark"]')!.cloneNode() as HTMLElement;
      const share = (part: number, whole: number) => (part / whole) * 100 + "%";
      mark.style.left = share(area.x0, size.width);
      mark.style.top = share(area.y0, size.height);
      mark.style.width = share(area.x1 - area.x0, size.width);
      mark.style.height = share(area.y1 - area.y0, size.height);
      for (const [property, value] of [["background", paint], ["outline", "0"], ["border-radius", "0"]]) {
        mark.style.setProperty(property, value, "important");
      }
      frame.append(mark);
    },
    { area, size: PAGE_SIZE, paint },
  );
}

// What the console's tint (a fifth of sky, rgb(14, 165, 233)) makes of the paper of the row of
// 4700.00, which the original prints grey (rgb(210, 210, 210) in the API's page image).
const TINTED_PAPER = "rgb(171, 201, 215)";

/** The mark the console lays on the old value «21.6»: the middle one of the row's three. */
async function oldValueMark(viewer: Locator): Promise<Locator> {
  const marks = viewer.getByTestId("viewer-mark");
  await expect(marks).toHaveCount(3);
  const lefts = await marks.evaluateAll((els) => els.map((el) => el.getBoundingClientRect().left));
  return marks.nth(lefts.indexOf([...lefts].sort((a, b) => a - b)[1]));
}

/** The mark the console lays on the value: the rightmost of the row's three («4700.00», «21.6», «16.6»). */
async function valueMark(viewer: Locator): Promise<Locator> {
  const marks = viewer.getByTestId("viewer-mark");
  await expect(marks).toHaveCount(3);
  const lefts = await marks.evaluateAll((els) => els.map((el) => el.getBoundingClientRect().left));
  return marks.nth(lefts.indexOf(Math.max(...lefts)));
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

test("negative control: a mark that covers the decimal point of «16.6» alone (with the marks shown it reads 166) fails the visual check", async ({ page }, testInfo) => {
  test.skip(!fs.existsSync(ORIGINAL), WITHOUT);
  const pdf = original();
  const viewer = await openWith(page, rendered(pdf, testInfo), pdf);
  expectAuthenticRow(await readDisplayedPage(page, viewer));

  // the page itself is untouched: only a mark lies on the point's ink, a quarter of a point around
  const { ink } = DECIMAL_POINT;
  await coverWithMark(viewer, { x0: ink.x0 - 0.25, y0: ink.y0 - 0.25, x1: ink.x1 + 0.25, y1: ink.y1 + 0.25 });
  const covered = await readDisplayedPage(page, viewer);
  await testInfo.attach("reading-point-under-a-mark.json", {
    body: JSON.stringify({ ...covered, displayed: undefined }, null, 1),
    contentType: "application/json",
  });
  // with the marks hidden the point is there, and the word as a whole still fits under them
  expect(covered.value_glyphs.find((glyph) => glyph.reads === ".")!.plain.match).toBeGreaterThanOrEqual(0.8);
  expect(covered.marked["16.6"].match).toBeGreaterThanOrEqual(0.85);
  expect(() => expectAuthenticRow(covered)).toThrow(/the console's mark hides the decimal point of «16\.6»/);
});

test("negative control: the mark over the value not painted, its neighbours painted, fails the visual check", async ({ page }, testInfo) => {
  test.skip(!fs.existsSync(ORIGINAL), WITHOUT);
  const pdf = original();
  const viewer = await openWith(page, rendered(pdf, testInfo), pdf);
  expectAuthenticRow(await readDisplayedPage(page, viewer));

  // the marks over «4700.00» and «21.6» stay as the console draws them; the frame of «21.6» ends
  // a pixel from the value
  await (await valueMark(viewer)).evaluate((mark) => (mark as HTMLElement).style.setProperty("visibility", "hidden", "important"));
  const unpainted = await readDisplayedPage(page, viewer);
  await testInfo.attach("reading-value-mark-not-painted.json", {
    body: JSON.stringify({ ...unpainted, displayed: undefined }, null, 1),
    contentType: "application/json",
  });
  expect(() => expectAuthenticRow(unpainted)).toThrow(/does not highlight «16\.6»/);
});

test("control: at another display size the decimal point of the authentic page is found, and the check refuses the size, not the page", async ({ page }, testInfo) => {
  test.skip(!fs.existsSync(ORIGINAL), WITHOUT);
  const pdf = original();
  const viewer = await openWith(page, rendered(pdf, testInfo), pdf);

  // 596 px: the page at its nominal size; 618 and 676 px: where the check of 2026-12-06 found no
  // decimal point on this authentic page (0.795 and 0.733 of the 0.8 asked)
  for (const width of [596, 618, 676]) {
    await page.addStyleTag({ content: `[data-testid="viewer-image"] { width: ${width + 2}px !important; }` });
    const reading = await readDisplayedPage(page, viewer);
    await testInfo.attach(`reading-${width}-px.json`, {
      body: JSON.stringify({ ...reading, displayed: undefined }, null, 1),
      contentType: "application/json",
    });
    expect(Math.round(reading.scale * PAGE_SIZE.width), "the page is not displayed at the width asked").toBe(width);
    const point = reading.value_glyphs.find((glyph) => glyph.reads === ".")!;
    expect(point.plain.match, `the decimal point at ${width} px`).toBeGreaterThanOrEqual(0.8);
    // the thresholds are measured at the size the drawer shows the page at: another size is
    // refused as such, never as a page that reads 166
    expect(() => expectAuthenticRow(reading), `at ${width} px`).toThrow(/displayed at another size than the check is calibrated for/);
  }
});

test("positive control: the cell of «16.6» composed again from the original passes the visual check, also with a «6» in the place of the «6»", async ({ page }, testInfo) => {
  test.skip(!fs.existsSync(ORIGINAL), WITHOUT);
  const pdf = original();
  // what the digit controls below do to the page, without another digit: the method by itself
  for (const [name, digit] of [["composed again", undefined], ["its first 6 replaced by its last 6", "6"]] as const) {
    const image = await withDigit(page, pdf, testInfo, 1, digit);
    await page.unrouteAll({ behavior: "wait" });
    const viewer = await openWith(page, image, pdf);
    const reading = await readDisplayedPage(page, viewer);
    await testInfo.attach(`reading-${name}.json`, {
      body: JSON.stringify({ ...reading, displayed: undefined }, null, 1),
      contentType: "application/json",
    });
    expectAuthenticRow(reading);
  }
});

for (const [reads, at, digit] of [["18.6", 1, "8"], ["16.8", 3, "8"], ["10.6", 1, "0"], ["16.0", 3, "0"]] as const) {
  test(`negative control: page 25 with «${reads}» in the place of «16.6» fails the visual check`, async ({ page }, testInfo) => {
    test.skip(!fs.existsSync(ORIGINAL), WITHOUT);
    const pdf = original();
    const altered = await withDigit(page, pdf, testInfo, at, digit);
    await testInfo.attach(`page-25-with-${reads}.png`, { body: altered, contentType: "image/png" });
    const viewer = await openWith(page, altered, pdf);

    const reading = await readDisplayedPage(page, viewer);
    await testInfo.attach("band-displayed.png", { body: reading.displayed, contentType: "image/png" });
    await testInfo.attach("reading.json", {
      body: JSON.stringify({ ...reading, displayed: undefined }, null, 1),
      contentType: "application/json",
    });
    // the word as a whole still fits the reference: one digit of four changes its picture little
    expect(reading.regions.tax_points.match).toBeGreaterThanOrEqual(0.85);
    expect(() => expectAuthenticRow(reading)).toThrow(new RegExp(`does not show «6», character ${at + 1} of «16\\.6»`));
  });
}

test("negative control: a mark over the decimal point of «16.6» that a reader would not notice fails the visual check", async ({ page }, testInfo) => {
  test.skip(!fs.existsSync(ORIGINAL), WITHOUT);
  const pdf = original();
  const { ink } = DECIMAL_POINT;
  const around = { x0: ink.x0 - 0.25, y0: ink.y0 - 0.25, x1: ink.x1 + 0.25, y1: ink.y1 + 0.25 };
  const pixel = { x0: ink.x0, y0: ink.y0, x1: ink.x0 + 0.82, y1: ink.y0 + 0.82 }; // one displayed pixel
  // In the colour the console's tint gives the row's paper, the point is gone and nothing is seen
  // in its place: the value reads 166. In the tint's own colour (opaque sky) a square stands
  // there, dark where the point was, and against the reference the point's strip still fits at
  // 0.86. A single pixel is most of the point at this size.
  const covers: [string, { x0: number; y0: number; x1: number; y1: number }, string][] = [
    ["the-tinted-papers-colour", around, TINTED_PAPER],
    ["the-tints-own-colour", around, "rgb(14, 165, 233)"],
    ["one-pixel-of-the-tinted-papers-colour", pixel, TINTED_PAPER],
    ["one-white-pixel", pixel, "#fff"],
  ];
  for (const [name, area, paint] of covers) {
    await page.unrouteAll({ behavior: "wait" });
    const viewer = await openWith(page, rendered(pdf, testInfo), pdf);
    expectAuthenticRow(await readDisplayedPage(page, viewer));
    await coverWithMark(viewer, area, paint);
    const covered = await readDisplayedPage(page, viewer);
    await testInfo.attach(`reading-point-under-${name}.json`, {
      body: JSON.stringify({ ...covered, displayed: undefined }, null, 1),
      contentType: "application/json",
    });
    // the page itself is untouched, and the word as a whole still fits under the marks
    expect(covered.value_glyphs.find((glyph) => glyph.reads === ".")!.plain.match, name).toBeGreaterThanOrEqual(0.8);
    expect(covered.marked["16.6"].match, name).toBeGreaterThanOrEqual(0.85);
    expect(() => expectAuthenticRow(covered), name).toThrow(/the console's mark hides the decimal point of «16\.6»/);
  }
});

// Between the «1» and the «6» the authentic page is blank for 1.6 points, two displayed pixels. What
// stands there belongs to the value as much as its characters do: with a second point it reads
// 1.6.6, and the word as a whole still fits the reference.
const BETWEEN = { x0: 133.6, y0: 92.3, x1: 134.3, y1: 93.2 }; // PDF points, on the baseline

test("negative control: a second point between the «1» and the «6» of «16.6» on the page (it reads 1.6.6) fails the visual check", async ({ page }, testInfo) => {
  test.skip(!fs.existsSync(ORIGINAL), WITHOUT);
  const pdf = original();
  const authentic = rendered(pdf, testInfo);
  const px = RENDER_DPI / 72;
  // one pixel of the page image, black, on the baseline between the two characters
  const dot = { x: Math.floor(BETWEEN.x0 * px), y: Math.floor(BETWEEN.y0 * px), width: 1, height: 1 };
  expect((dot.x + 1) / px, "the dot lies between the two characters").toBeLessThan(VALUE_GLYPHS[1].ink.x0);
  expect(dot.x / px, "the dot lies between the two characters").toBeGreaterThan(VALUE_GLYPHS[0].ink.x1);
  const viewer = await openWith(page, await whitened(page, authentic, dot, "#000"), pdf);
  const reading = await readDisplayedPage(page, viewer);
  await testInfo.attach("reading-second-point.json", {
    body: JSON.stringify({ ...reading, displayed: undefined }, null, 1),
    contentType: "application/json",
  });
  await testInfo.attach("band-second-point.png", { body: reading.displayed, contentType: "image/png" });
  // the word as a whole still fits the reference, and so does each character in its strip
  expect(reading.regions.tax_points.match).toBeGreaterThanOrEqual(0.85);
  expect(reading.value_glyphs.map((glyph) => glyph.plain.match >= (glyph.reads === "." ? 0.8 : 0.92))).toEqual([true, true, true, true]);
  expect(() => expectAuthenticRow(reading)).toThrow(/the displayed page shows ink in or beside «16\.6» where the authentic page prints none/);
});

test("negative control: one more digit after «16.6» on the page (it reads 16.66) fails the visual check", async ({ page }, testInfo) => {
  test.skip(!fs.existsSync(ORIGINAL), WITHOUT);
  const pdf = original();
  const px = RENDER_DPI / 72;
  const { ink } = VALUE_GLYPHS[3];
  // the value's own last «6», drawn once more where the next digit would stand: one digit's
  // advance further (5 points in this type), 8 pixels of the page image
  const last = {
    x: Math.floor((ink.x0 - 0.3) * px),
    y: Math.floor((ink.y0 - 0.3) * px),
    width: Math.ceil((ink.x1 - ink.x0 + 0.6) * px),
    height: Math.ceil((ink.y1 - ink.y0 + 0.6) * px),
  };
  expect(last.x + 8, "the digit stands after the value").toBeGreaterThanOrEqual(Math.floor(ink.x1 * px));
  const viewer = await openWith(page, await repeated(page, rendered(pdf, testInfo), last, 8), pdf);
  const reading = await readDisplayedPage(page, viewer);
  await testInfo.attach("reading-one-more-digit.json", {
    body: JSON.stringify({ ...reading, displayed: undefined }, null, 1),
    contentType: "application/json",
  });
  await testInfo.attach("band-one-more-digit.png", { body: reading.displayed, contentType: "image/png" });
  // the row and the word still fit the reference, and so does each character in its strip
  expect(reading.regions.row.match).toBeGreaterThanOrEqual(0.75);
  expect(reading.regions.tax_points.match).toBeGreaterThanOrEqual(0.85);
  expect(reading.value_glyphs.map((glyph) => glyph.plain.match >= (glyph.reads === "." ? 0.8 : 0.92))).toEqual([true, true, true, true]);
  expect(() => expectAuthenticRow(reading)).toThrow(/the displayed page shows ink in or beside «16\.6» where the authentic page prints none/);
});

test("negative control: a dark dot of a mark between the «1» and the «6» of «16.6» (with the marks shown it reads 1.6.6) fails the visual check", async ({ page }, testInfo) => {
  test.skip(!fs.existsSync(ORIGINAL), WITHOUT);
  const pdf = original();
  const viewer = await openWith(page, rendered(pdf, testInfo), pdf);
  expectAuthenticRow(await readDisplayedPage(page, viewer));
  await coverWithMark(viewer, BETWEEN, "rgb(12, 74, 110)"); // the brand's navy
  const dotted = await readDisplayedPage(page, viewer);
  await testInfo.attach("reading-dot-between.json", {
    body: JSON.stringify({ ...dotted, displayed: undefined }, null, 1),
    contentType: "application/json",
  });
  // the page itself is untouched, and the word as a whole still fits under the marks
  expect(dotted.value_glyphs.map((glyph) => glyph.plain.match >= 0.92 || glyph.reads === ".")).toEqual([true, true, true, true]);
  expect(dotted.marked["16.6"].match).toBeGreaterThanOrEqual(0.85);
  expect(() => expectAuthenticRow(dotted)).toThrow(/the console's mark hides «1», character 1 of «16\.6», on the page/);
});

test("negative control: a mark that changes one pixel of «16.6» more than a tint does fails the visual check", async ({ page }, testInfo) => {
  test.skip(!fs.existsSync(ORIGINAL), WITHOUT);
  const pdf = original();
  // One displayed pixel is 0.82 points. A white one inside the first «6», where the digit's stroke
  // is; and a grey one between the «1» and the «6», as faint as the decimal point is displayed:
  // against the same pixels without the marks each strip still correlates at more than 0.95.
  const pixels: [string, { x0: number; y0: number; x1: number; y1: number }, string, RegExp][] = [
    ["a-white-pixel-in-the-6", { x0: 136.7, y0: 90.9, x1: 137.52, y1: 91.72 }, "#fff", /the console's mark hides «6», character 2 of «16\.6», on the page/],
    ["a-grey-point-between-1-and-6", BETWEEN, "rgb(150, 150, 150)", /the console's mark hides «1», character 1 of «16\.6», on the page/],
  ];
  for (const [name, area, paint, refusal] of pixels) {
    await page.unrouteAll({ behavior: "wait" });
    const viewer = await openWith(page, rendered(pdf, testInfo), pdf);
    expectAuthenticRow(await readDisplayedPage(page, viewer));
    await coverWithMark(viewer, area, paint);
    const changed = await readDisplayedPage(page, viewer);
    await testInfo.attach(`reading-${name}.json`, {
      body: JSON.stringify({ ...changed, displayed: undefined }, null, 1),
      contentType: "application/json",
    });
    expect(changed.marked["16.6"].match, name).toBeGreaterThanOrEqual(0.85);
    expect(() => expectAuthenticRow(changed), name).toThrow(refusal);
  }
});

test("negative control: a mark on the top rows of one digit of «16.6» alone fails the visual check", async ({ page }, testInfo) => {
  test.skip(!fs.existsSync(ORIGINAL), WITHOUT);
  const pdf = original();
  // The digits begin at the top edge of the word's box (pdftotext gives the box 0.1 points lower
  // than their ink begins), so their top two displayed rows lie under the frame of the value's
  // mark and in the first row of its box, above the strips the characters are read in. A navy bar
  // there on the «1» (with the marks shown it reads T6.6 or 76.6), and the top of the first «6»
  // under a patch in the tinted paper's colour (the 6 loses its arc): from above the box to 1.07
  // points into it. The word as a whole still fits under the marks.
  const [one, six] = [VALUE_GLYPHS[0].ink, VALUE_GLYPHS[1].ink];
  const tops: [string, { x0: number; y0: number; x1: number; y1: number }, string][] = [
    ["a-navy-bar-on-the-1", { x0: one.x0 - 0.25, y0: 86.0, x1: one.x1 + 0.25, y1: 87.9 }, "rgb(12, 74, 110)"],
    ["the-top-of-the-6-in-the-tinted-papers-colour", { x0: six.x0 - 0.25, y0: 86.0, x1: six.x1 + 0.25, y1: 87.9 }, TINTED_PAPER],
  ];
  for (const [name, area, paint] of tops) {
    await page.unrouteAll({ behavior: "wait" });
    const viewer = await openWith(page, rendered(pdf, testInfo), pdf);
    expectAuthenticRow(await readDisplayedPage(page, viewer));
    await coverWithMark(viewer, area, paint);
    const changed = await readDisplayedPage(page, viewer);
    await testInfo.attach(`reading-${name}.json`, {
      body: JSON.stringify({ ...changed, displayed: undefined }, null, 1),
      contentType: "application/json",
    });
    expect(changed.marked["16.6"].match, name).toBeGreaterThanOrEqual(0.85);
    expect(() => expectAuthenticRow(changed), name).toThrow(/the console's mark hides the top of «16\.6» on the page/);
  }
});

test("negative control: a mark that covers the old value «21.6» alone fails the visual check", async ({ page }, testInfo) => {
  test.skip(!fs.existsSync(ORIGINAL), WITHOUT);
  const pdf = original();
  // opaque, and with the 2 pixel border inside the box the console drew until 2026-12-06: the
  // marks over «4700.00» and over the value stay as the console draws them
  const covers: [string, [string, string][]][] = [
    ["opaque", [["background", "#fff"]]],
    ["border-inside", [["outline", "0"], ["border", "2px solid #0ea5e9"]]],
  ];
  for (const [name, properties] of covers) {
    await page.unrouteAll({ behavior: "wait" });
    const viewer = await openWith(page, rendered(pdf, testInfo), pdf);
    expectAuthenticRow(await readDisplayedPage(page, viewer));
    await (await oldValueMark(viewer)).evaluate((mark, properties) => {
      for (const [property, value] of properties) (mark as HTMLElement).style.setProperty(property, value, "important");
    }, properties);
    const covered = await readDisplayedPage(page, viewer);
    await testInfo.attach(`reading-old-value-${name}.json`, {
      body: JSON.stringify({ ...covered, displayed: undefined }, null, 1),
      contentType: "application/json",
    });
    expect(() => expectAuthenticRow(covered), name).toThrow(/the console's mark hides the old value «21\.6»/);
  }
});

test("negative control: a mark that covers one digit of «16.6», or its lower half, fails the visual check", async ({ page }, testInfo) => {
  test.skip(!fs.existsSync(ORIGINAL), WITHOUT);
  const pdf = original();
  // each of these the check of 2026-12-06 refused already, by the word as a whole: kept so that
  // the reading of each character under the marks does not come to stand in for it
  const pad = (box: { x0: number; y0: number; x1: number; y1: number }) => ({ x0: box.x0 - 0.25, y0: box.y0 - 0.25, x1: box.x1 + 0.25, y1: box.y1 + 0.25 });
  const covers: [string, { x0: number; y0: number; x1: number; y1: number }][] = [
    ["the-1", pad(VALUE_GLYPHS[0].ink)],
    ["the-first-6", pad(VALUE_GLYPHS[1].ink)],
    ["the-last-6", pad(VALUE_GLYPHS[3].ink)],
    ["the-lower-half", { ...VALUE_BOX, y0: (VALUE_BOX.y0 + VALUE_BOX.y1) / 2 }],
  ];
  for (const [name, area] of covers) {
    await page.unrouteAll({ behavior: "wait" });
    const viewer = await openWith(page, rendered(pdf, testInfo), pdf);
    await coverWithMark(viewer, area);
    const covered = await readDisplayedPage(page, viewer);
    await testInfo.attach(`reading-${name}-under-a-mark.json`, {
      body: JSON.stringify({ ...covered, displayed: undefined }, null, 1),
      contentType: "application/json",
    });
    expect(() => expectAuthenticRow(covered), name).toThrow(/the console's mark hides «16\.6» on the page/);
  }
});
