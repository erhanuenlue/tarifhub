import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";

import { expect, type Locator, type Page } from "@playwright/test";

/**
 * What a person sees of page 25 of the amendment of 1 July 2026 in the Change Analyst's drawer,
 * measured against a trusted crop of the authentic BAG file, and the original the drawer links to,
 * hashed. Shared by the live journey (change-analyst-4700.live.spec.ts) and its negative control
 * (e2e/original-page-control.spec.ts): a page image that merely loads (the white 1 x 1 stand-in of
 * the mocked API) passed the earlier check and proves nothing about the page.
 *
 * The reference (reference/, with a note of how it was made) is the top band of page 25 rendered
 * by pdftoppm from the file whose SHA-256 the manifest pins: the edition header, the column heads
 * and the row of 4700.00 (compared whole, with its rules, and word by word: the position's number,
 * the value «16.6» and the designation). Its regions and word boxes are in PDF points as pdftotext
 * gives them, read at authoring time from that file, never from the code under test.
 *
 * The comparison takes the pixels the browser shows (a screenshot of the band) and correlates each
 * region with the reference scaled to the same size, searching a few pixels for the best fit: a
 * tolerance for another poppler version, the browser's scaling and rounding. A word's picture
 * hardly changes when its decimal point goes («166» fits «16.6» at 0.98), so the point is asked
 * for by itself: its ink in its strip between the digits, where the word was found. The console's
 * own marks are an overlay, not the original, so the page is compared with them hidden; their
 * place is checked separately, the words of the row are read once more with them shown, as a
 * person sees them, and the mark over the value must be painted.
 */

export const AMENDMENT_SHA256 = "ea19b151280ec1e64c167491b6f331d3c05258729ac320bd4f768062113f8441";

type Box = { x0: number; y0: number; x1: number; y1: number };
const REGIONS = ["row", "tax_points", "position", "designation", "edition"] as const;
type RegionName = (typeof REGIONS)[number];
type Reference = {
  source: { sha256: string };
  page: number;
  pages: number;
  page_size_pt: { width: number; height: number };
  render: { dpi: number; crop_px: { x: number; y: number; width: number; height: number } };
  image: { file: string; sha256: string; width: number; height: number };
  regions_pt: Record<RegionName, Box & { reads: string }>;
  words_pt: Record<string, Box>;
  /** The strip between the digits of «16.6» that holds its decimal point, and the point's ink. */
  decimal_point_pt: Box & { of: string; ink: Box };
};

const FOLDER = path.join(__dirname, "reference");
const REFERENCE: Reference = JSON.parse(
  fs.readFileSync(path.join(FOLDER, "amendment-2026-07-01-p25-band.json"), "utf8"),
);

/** Where the authentic page prints the decimal point of «16.6» (PDF points, from the reference). */
export const DECIMAL_POINT = REFERENCE.decimal_point_pt;

/** Luminance 0 to 255, row by row. */
export type Gray = { width: number; height: number; data: number[] };

/** The words the journey reads in the row of 4700.00, read once more with the console's marks
 * shown; the value first. The old value «21.6» is not among them: its word alone fits the
 * reference at 0.88 at the API's resolution, too near the least asked (reference/README.md). */
const WORDS = ["16.6", "4700.00", "Auftragstaxe"] as const;

/** One region of the page as displayed: how well it fits the reference and how much it shows. */
export type RegionReading = {
  reads: string;
  /** Best correlation with the reference region within the search margin (1 = the same picture). */
  match: number;
  /** Standard deviation of the displayed luminance: 0 on a blank area. */
  contrast: number;
  /** The same of the reference region at the displayed size. */
  reference_contrast: number;
};

export type PageReading = {
  /** Displayed CSS pixels per PDF point: 1 is the page at its nominal size (72 per inch). */
  scale: number;
  /** Displayed height over width, and the page's own. */
  aspect: number;
  page_aspect: number;
  /** Pixels of the served image itself. */
  natural: { width: number; height: number };
  /** Whether the image is the topmost element at the centre of the value (nothing covers it). */
  uncovered: boolean;
  /** Distance in PDF points of the console's nearest mark from the reference box of «16.6». */
  mark_offset_pt: number | null;
  regions: Record<RegionName, RegionReading>;
  /** The decimal point of «16.6»: its strip between the digits, where the word was found. */
  decimal_point: RegionReading;
  /** Each word of the row as a person sees it, the console's marks shown: its whole box on the
   * page, so a frame or a fill a mark lays on the word counts against what can be read. */
  marked: Record<string, RegionReading>;
  /** How much the console paints at the value: the mean difference in grey levels between the
   * marks shown and hidden, over the box of «16.6» and the two pixels around it where a frame
   * lies; 0 when nothing is painted there. */
  highlight: number;
  /** The band as displayed (PNG, marks hidden): evidence. */
  displayed: Buffer;
};

const SEARCH = 3; // pixels searched around the expected place of a region
const FRACTIONS = [-0.5, -0.25, 0, 0.25]; // and parts of a pixel: thin strokes fall between two pixels
// Least correlation of a displayed region with its reference, calibrated on renderings of the
// pinned file (reference/README.md): the authentic page reaches 0.85 in the row and 0.95 in each
// word; another page of the same file, or the page too coarse to read, stays below 0.75.
const LEAST: Record<RegionName, number> = { row: 0.75, tax_points: 0.85, position: 0.85, designation: 0.85, edition: 0.85 };
// A word in its whole box with the marks shown, as a person sees it: 0.93 under a translucent mark
// framed around the box, 0.62 under one whose frame lies on the digits (reference/README.md).
const LEAST_MARKED = 0.85;
// The decimal point in its strip: 0.93 and more on the authentic page from 90 dpi up, 0 with the
// point erased, 0.39 at most on another page (reference/README.md).
const LEAST_POINT = 0.8;
// What a mark paints at the value, in grey levels: 32 for the console's mark, 7 for its tint alone,
// 25 for its frame alone, 0 for a mark that is not painted (reference/README.md).
const LEAST_HIGHLIGHT = 2;
const FRAME = 2; // CSS pixels around a word in which a mark's frame lies
const MIN_SCALE = 1; // the page at least at its nominal size: the row's 8-point digits at 8 px or more
const MARK_TOLERANCE_PT = 2;

/** The reading of the page the drawer shows now. The drawer must show page 25 with its image. */
export async function readDisplayedPage(page: Page, viewer: Locator): Promise<PageReading> {
  const image = viewer.getByTestId("viewer-image").locator("img");
  await expect(image).toBeVisible();
  await expect
    .poll(() => image.evaluate((img: HTMLImageElement) => img.complete && img.naturalWidth > 0), { timeout: 30_000 })
    .toBe(true);
  const { page_size_pt: size, regions_pt: regions, words_pt: words, render } = REFERENCE;
  const png = fs.readFileSync(path.join(FOLDER, REFERENCE.image.file));
  // the reference is the crop its note describes, of the file the manifest pins
  expect(createHash("sha256").update(png).digest("hex")).toBe(REFERENCE.image.sha256);
  expect(REFERENCE.source.sha256).toBe(AMENDMENT_SHA256);
  const value = words["16.6"];
  const at = (await image.boundingBox())!;
  const scale = at.width / size.width;
  const natural = await image.evaluate((img: HTMLImageElement) => ({ width: img.naturalWidth, height: img.naturalHeight }));
  const centre = { x: at.x + ((value.x0 + value.x1) / 2) * scale, y: at.y + ((value.y0 + value.y1) / 2) * scale };
  const uncovered = await image.evaluate(
    (img, point) => document.elementFromPoint(point.x, point.y) === img,
    centre,
  );
  const marks = await viewer.getByTestId("viewer-mark").evaluateAll((els) =>
    els.map((el) => {
      const r = el.getBoundingClientRect();
      return { x0: r.left, y0: r.top, x1: r.right, y1: r.bottom };
    }),
  );
  const offsets = marks.map((m) =>
    Math.max(
      Math.abs((m.x0 - at.x) / scale - value.x0),
      Math.abs((m.y0 - at.y) / scale - value.y0),
      Math.abs((m.x1 - at.x) / scale - value.x1),
      Math.abs((m.y1 - at.y) / scale - value.y1),
    ),
  );

  // the band of the reference crop, where the browser shows it
  const pt = 72 / render.dpi; // points per reference pixel
  const band = {
    x0: render.crop_px.x * pt,
    y0: render.crop_px.y * pt,
    x1: (render.crop_px.x + render.crop_px.width) * pt,
    y1: (render.crop_px.y + render.crop_px.height) * pt,
  };
  const clip = {
    x: Math.floor(at.x + band.x0 * scale),
    y: Math.floor(at.y + band.y0 * scale),
    width: Math.ceil((band.x1 - band.x0) * scale) + 1,
    height: Math.ceil((band.y1 - band.y0) * scale) + 1,
  };
  const viewport = page.viewportSize() ?? { width: 0, height: 0 };
  expect(
    clip.x >= 0 && clip.y >= 0 && clip.x + clip.width <= viewport.width && clip.y + clip.height <= viewport.height,
    "the top band of the page is not in view",
  ).toBe(true);
  const displayed = await page.screenshot({
    clip,
    animations: "disabled",
    style: '[data-testid="viewer-mark"] { visibility: hidden !important; }',
  });
  const seen = await page.screenshot({ clip, animations: "disabled" }); // with the console's marks
  const [shot, marked, reference] = await decode(page, [displayed, seen, png]);
  const zoom = shot.width / clip.width; // device pixels per CSS pixel

  const step = 1 / (scale * zoom) / pt; // reference pixels per displayed pixel
  // where a place of the page lies in the screenshot (its pixels, fractions kept), nominally
  const across = (x: number) => (at.x + x * scale - clip.x) * zoom;
  const down = (y: number) => (at.y + y * scale - clip.y) * zoom;

  /** A region of ``shot`` against the reference, searched around its nominal place; ``moved`` is
   * how far from that place the reference was found (pixels of the screenshot). */
  const read = (region: Box & { reads: string }, shot: Gray): RegionReading & { moved: { x: number; y: number } } => {
    const x = Math.round(across(region.x0));
    const y = Math.round(down(region.y0));
    const width = Math.round((region.x1 - region.x0) * scale * zoom);
    const height = Math.round((region.y1 - region.y0) * scale * zoom);
    // the reference region at the displayed size, moved by ``dx``, ``dy`` displayed pixels
    const template = (dx: number, dy: number) =>
      sample(
        reference,
        {
          x0: (region.x0 - band.x0) / pt + dx * step,
          y0: (region.y0 - band.y0) / pt + dy * step,
          x1: (region.x1 - band.x0) / pt + dx * step,
          y1: (region.y1 - band.y0) / pt + dy * step,
        },
        width,
        height,
      );
    const left = Math.max(0, x - SEARCH);
    const top = Math.max(0, y - SEARCH);
    const around = crop(shot, x - SEARCH, y - SEARCH, width + 2 * SEARCH, height + 2 * SEARCH);
    let match = 0;
    let moved = { x: 0, y: 0 };
    for (const dy of FRACTIONS) {
      for (const dx of FRACTIONS) {
        const found = bestPlace(around, template(dx, dy));
        if (found.match > match) {
          match = found.match;
          // the window at ``left + found.x`` shows what the reference has ``dx`` after the region's edge
          moved = { x: left + found.x - dx - across(region.x0), y: top + found.y - dy - down(region.y0) };
        }
      }
    }
    return {
      reads: region.reads,
      match,
      contrast: deviation(crop(shot, x, y, width, height)),
      reference_contrast: deviation(template(0, 0)),
      moved,
    };
  };

  /** A region of ``shot`` against the reference without a search: the whole pixels it lies in,
   * where a region found before says the page is (``moved``), each pixel against exactly the part
   * of the reference it shows. For a region too small to be searched for by itself. */
  const readAt = (region: Box & { reads: string }, shot: Gray, moved: { x: number; y: number }): RegionReading => {
    const x = Math.floor(across(region.x0) + moved.x);
    const y = Math.floor(down(region.y0) + moved.y);
    const width = Math.ceil(across(region.x1) + moved.x) - x;
    const height = Math.ceil(down(region.y1) + moved.y) - y;
    const from = { x: (x - moved.x) / zoom, y: (y - moved.y) / zoom }; // CSS pixels of the clip
    const origin = {
      x: ((clip.x + from.x - at.x) / scale - band.x0) / pt,
      y: ((clip.y + from.y - at.y) / scale - band.y0) / pt,
    };
    const template = sample(
      reference,
      { x0: origin.x, y0: origin.y, x1: origin.x + width * step, y1: origin.y + height * step },
      width,
      height,
    );
    const shown = crop(shot, x, y, width, height);
    return {
      reads: region.reads,
      match: bestPlace(shown, template).match,
      contrast: deviation(shown),
      reference_contrast: deviation(template),
    };
  };

  const found = Object.fromEntries(REGIONS.map((name) => [name, read(regions[name], shot)])) as Record<
    RegionName,
    ReturnType<typeof read>
  >;
  const point = REFERENCE.decimal_point_pt;
  const word = (name: string) => ({ ...words[name], reads: name });
  // the box of the value with the frame's width around it, in both screenshots: the same pixels
  const around = (image: Gray) =>
    crop(
      image,
      Math.round(across(value.x0) - FRAME * zoom),
      Math.round(down(value.y0) - FRAME * zoom),
      Math.round((value.x1 - value.x0) * scale * zoom + 2 * FRAME * zoom),
      Math.round((value.y1 - value.y0) * scale * zoom + 2 * FRAME * zoom),
    );
  const plain = around(shot).data;
  const painted = around(marked).data;
  const highlight = plain.length ? plain.reduce((sum, v, i) => sum + Math.abs(v - painted[i]), 0) / plain.length : 0;
  const strip = ({ moved: _, ...reading }: ReturnType<typeof read>): RegionReading => reading;
  return {
    scale,
    aspect: at.height / at.width,
    page_aspect: size.height / size.width,
    natural,
    uncovered,
    mark_offset_pt: offsets.length ? Math.min(...offsets) : null,
    regions: Object.fromEntries(REGIONS.map((name) => [name, strip(found[name])])) as Record<RegionName, RegionReading>,
    decimal_point: readAt({ ...point, reads: "the decimal point of " + point.of }, shot, found.tax_points.moved),
    marked: Object.fromEntries(WORDS.map((name) => [name, strip(read(word(name), marked))])),
    highlight,
    displayed,
  };
}

/**
 * The displayed page is the authentic page 25 and its row of 4700.00 can be read: not blank, the
 * picture of the reference in the row, its number, the value «16.6» with its decimal point, its
 * designation and the edition header, at least at the page's nominal size, undistorted, uncovered,
 * marked where the original prints the value with a mark that is painted, and no word of the row
 * covered by a mark, its frame included.
 */
export function expectAuthenticRow(reading: PageReading): void {
  const { regions } = reading;
  for (const name of REGIONS) {
    const region = regions[name];
    expect(
      region.contrast,
      `the displayed page is blank where the original prints «${region.reads}» (no contrast)`,
    ).toBeGreaterThan(region.reference_contrast / 2);
    expect(
      region.match,
      `the displayed page does not show «${region.reads}» as the authentic page 25 prints it`,
    ).toBeGreaterThanOrEqual(LEAST[name]);
  }
  // the point's strip also holds the edges of the digits beside it, so its contrast says nothing:
  // the point is there when the strip's picture is the reference's (0 without the point)
  expect(
    reading.decimal_point.match,
    "the displayed page shows no decimal point in «16.6» where the authentic page prints it: the value reads 166",
  ).toBeGreaterThanOrEqual(LEAST_POINT);
  expect(reading.scale, "the page is shown smaller than its nominal size: the row cannot be read").toBeGreaterThanOrEqual(MIN_SCALE);
  expect(
    Math.abs(reading.aspect / reading.page_aspect - 1),
    "the displayed image has not the proportions of the page",
  ).toBeLessThan(0.01);
  expect(reading.uncovered, "another element covers the value on the page").toBe(true);
  expect(reading.mark_offset_pt, "no mark of the console lies on the page").not.toBeNull();
  expect(
    reading.mark_offset_pt!,
    "the console marks another place than where the original prints «16.6»",
  ).toBeLessThanOrEqual(MARK_TOLERANCE_PT);
  for (const [word, seen] of Object.entries(reading.marked)) {
    expect(seen.contrast, `the console's mark hides «${word}» on the page (no contrast)`).toBeGreaterThan(
      seen.reference_contrast / 2,
    );
    expect(seen.match, `the console's mark hides «${word}» on the page`).toBeGreaterThanOrEqual(LEAST_MARKED);
  }
  expect(
    reading.highlight,
    "the console does not highlight «16.6» on the page: its mark is not painted",
  ).toBeGreaterThanOrEqual(LEAST_HIGHLIGHT);
}

/** What the drawer's «Original öffnen (lokal, hash-geprüft)» link returns, followed from the page. */
export async function followLocalOriginal(page: Page, viewer: Locator) {
  const link = viewer.getByRole("link", { name: "Original öffnen (lokal, hash-geprüft)" });
  const href = (await link.getAttribute("href")) ?? "";
  expect(href).toMatch(/^\/api\/analyst\/sources\/[0-9a-f]{64}#page=\d+$/);
  // the link's target, requested by the page itself (same origin, as a click would), and its bytes
  const got = await page.evaluate(async (url) => {
    const response = await fetch(url);
    const bytes = new Uint8Array(await response.arrayBuffer());
    let binary = "";
    for (let i = 0; i < bytes.length; i += 0x8000) {
      binary += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
    }
    return { status: response.status, content_type: response.headers.get("content-type"), body: btoa(binary) };
  }, href.split("#")[0]);
  const body = Buffer.from(got.body, "base64");
  return {
    href,
    status: got.status,
    content_type: got.content_type,
    bytes: body.length,
    sha256: createHash("sha256").update(body).digest("hex"),
  };
}

// --------------------------------------------------------------------------- //
// Pictures as numbers
// --------------------------------------------------------------------------- //

/** PNGs as luminance, decoded by the browser on a blank page of the same context. */
async function decode(page: Page, images: Buffer[]): Promise<Gray[]> {
  const blank = await page.context().newPage();
  try {
    return await blank.evaluate(
      async (encoded) =>
        Promise.all(
          encoded.map(async (base64) => {
            const bytes = Uint8Array.from(atob(base64), (c) => c.charCodeAt(0));
            const bitmap = await createImageBitmap(new Blob([bytes], { type: "image/png" }));
            const canvas = new OffscreenCanvas(bitmap.width, bitmap.height);
            const context = canvas.getContext("2d")!;
            context.drawImage(bitmap, 0, 0);
            const rgba = context.getImageData(0, 0, bitmap.width, bitmap.height).data;
            const data: number[] = new Array(bitmap.width * bitmap.height);
            for (let i = 0; i < data.length; i++) {
              data[i] = 0.2126 * rgba[4 * i] + 0.7152 * rgba[4 * i + 1] + 0.0722 * rgba[4 * i + 2];
            }
            return { width: bitmap.width, height: bitmap.height, data };
          }),
        ),
      images.map((image) => image.toString("base64")),
    );
  } finally {
    await blank.close();
  }
}

/** The rectangle of ``image`` (whole pixels, clamped to it). */
export function crop(image: Gray, x: number, y: number, width: number, height: number): Gray {
  const x0 = Math.max(0, x);
  const y0 = Math.max(0, y);
  const x1 = Math.min(image.width, x + width);
  const y1 = Math.min(image.height, y + height);
  const data: number[] = [];
  for (let row = y0; row < y1; row++) {
    for (let column = x0; column < x1; column++) data.push(image.data[row * image.width + column]);
  }
  return { width: Math.max(0, x1 - x0), height: Math.max(0, y1 - y0), data };
}

/** The rectangle ``from`` of ``image`` (its pixels, fractions allowed) averaged onto a grid of
 * ``width`` x ``height``: each cell is the mean of what it covers (a box filter). */
export function sample(image: Gray, from: Box, width: number, height: number): Gray {
  const weights = (start: number, end: number, cells: number, limit: number) => {
    const step = (end - start) / cells;
    return Array.from({ length: cells }, (_, cell) => {
      const a = start + cell * step;
      const b = a + step;
      const parts: [number, number][] = [];
      for (let i = Math.floor(a); i < Math.ceil(b); i++) {
        const share = Math.min(b, i + 1) - Math.max(a, i);
        if (share > 0) parts.push([Math.min(limit - 1, Math.max(0, i)), share / step]);
      }
      return parts;
    });
  };
  const columns = weights(from.x0, from.x1, width, image.width);
  const rows = weights(from.y0, from.y1, height, image.height);
  const data: number[] = [];
  for (const row of rows) {
    for (const column of columns) {
      let sum = 0;
      for (const [y, wy] of row) for (const [x, wx] of column) sum += image.data[y * image.width + x] * wy * wx;
      data.push(sum);
    }
  }
  return { width, height, data };
}

/** Standard deviation of the luminance: 0 for a blank picture. */
export function deviation(image: Gray): number {
  if (!image.data.length) return 0;
  const mean = image.data.reduce((a, b) => a + b, 0) / image.data.length;
  return Math.sqrt(image.data.reduce((a, b) => a + (b - mean) ** 2, 0) / image.data.length);
}

/** The best Pearson correlation of ``template`` with a window of ``image`` of its size, over every
 * place it fits; 0 when it fits nowhere or a picture is flat (nothing to compare). */
export function bestMatch(image: Gray, template: Gray): number {
  return bestPlace(image, template).match;
}

/** The same, with the place of the best window in ``image`` (its left upper corner). */
export function bestPlace(image: Gray, template: Gray): { match: number; x: number; y: number } {
  const n = template.data.length;
  const none = { match: 0, x: 0, y: 0 };
  if (!n) return none;
  const mean = template.data.reduce((a, b) => a + b, 0) / n;
  const centred = template.data.map((v) => v - mean);
  const norm = Math.sqrt(centred.reduce((a, b) => a + b * b, 0));
  if (norm === 0) return none;
  let best = none;
  for (let dy = 0; dy + template.height <= image.height; dy++) {
    for (let dx = 0; dx + template.width <= image.width; dx++) {
      let sum = 0;
      let squares = 0;
      let product = 0;
      for (let y = 0; y < template.height; y++) {
        for (let x = 0; x < template.width; x++) {
          const v = image.data[(dy + y) * image.width + dx + x];
          sum += v;
          squares += v * v;
          product += v * centred[y * template.width + x];
        }
      }
      const spread = Math.sqrt(Math.max(0, squares - (sum * sum) / n));
      // a flat window (rounding leaves a spread of a millionth of a grey level) matches nothing
      if (spread > 1e-3 * Math.sqrt(n) && product / (spread * norm) > best.match) {
        best = { match: product / (spread * norm), x: dx, y: dy };
      }
    }
  }
  return best;
}
