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
 * tolerance for another poppler version, the browser's scaling and rounding. The console's own
 * marks are an overlay, not the original, so the page is compared with them hidden; their place is
 * checked separately, and the value is read once more with them shown, as a person sees it.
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
};

const FOLDER = path.join(__dirname, "reference");
const REFERENCE: Reference = JSON.parse(
  fs.readFileSync(path.join(FOLDER, "amendment-2026-07-01-p25-band.json"), "utf8"),
);

/** Luminance 0 to 255, row by row. */
export type Gray = { width: number; height: number; data: number[] };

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
  /** The value «16.6» as a person sees it, inside the console's nearest mark (null: no mark). */
  marked_value: RegionReading | null;
  /** The band as displayed (PNG, marks hidden): evidence. */
  displayed: Buffer;
};

const SEARCH = 3; // pixels searched around the expected place of a region
const FRACTIONS = [-0.5, -0.25, 0, 0.25]; // and parts of a pixel: thin strokes fall between two pixels
// Least correlation of a displayed region with its reference, calibrated on renderings of the
// pinned file (reference/README.md): the authentic page reaches 0.85 in the row and 0.95 in each
// word; another page of the same file, or the page too coarse to read, stays below 0.75.
const LEAST: Record<RegionName, number> = { row: 0.75, tax_points: 0.85, position: 0.85, designation: 0.85, edition: 0.85 };
const LEAST_MARKED = 0.75; // of the value inside the console's translucent mark (reference/README.md)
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
      const style = getComputedStyle(el);
      const border = (side: string) => parseFloat(style.getPropertyValue(`border-${side}-width`)) || 0;
      return {
        x0: r.left,
        y0: r.top,
        x1: r.right,
        y1: r.bottom,
        inside: { x0: r.left + border("left"), y0: r.top + border("top"), x1: r.right - border("right"), y1: r.bottom - border("bottom") },
      };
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

  // what the nearest mark leaves to see of the page: its inside, without its border, in points
  const nearest = marks[offsets.indexOf(Math.min(...offsets))];
  const inside = nearest
    ? {
        x0: (nearest.inside.x0 - at.x) / scale,
        y0: (nearest.inside.y0 - at.y) / scale,
        x1: (nearest.inside.x1 - at.x) / scale,
        y1: (nearest.inside.y1 - at.y) / scale,
      }
    : null;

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

  const read = (region: Box & { reads: string }, shot: Gray): RegionReading => {
    const x = Math.round((at.x + region.x0 * scale - clip.x) * zoom);
    const y = Math.round((at.y + region.y0 * scale - clip.y) * zoom);
    const width = Math.round((region.x1 - region.x0) * scale * zoom);
    const height = Math.round((region.y1 - region.y0) * scale * zoom);
    // the reference region at the displayed size, moved by ``dx``, ``dy`` displayed pixels
    const step = 1 / (scale * zoom) / pt; // reference pixels per displayed pixel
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
    const around = crop(shot, x - SEARCH, y - SEARCH, width + 2 * SEARCH, height + 2 * SEARCH);
    let match = 0;
    for (const dy of FRACTIONS) for (const dx of FRACTIONS) match = Math.max(match, bestMatch(around, template(dx, dy)));
    return {
      reads: region.reads,
      match,
      contrast: deviation(crop(shot, x, y, width, height)),
      reference_contrast: deviation(template(0, 0)),
    };
  };
  return {
    scale,
    aspect: at.height / at.width,
    page_aspect: size.height / size.width,
    natural,
    uncovered,
    mark_offset_pt: offsets.length ? Math.min(...offsets) : null,
    regions: Object.fromEntries(REGIONS.map((name) => [name, read(regions[name], shot)])) as Record<RegionName, RegionReading>,
    marked_value: inside && read({ ...inside, reads: "16.6" }, marked),
    displayed,
  };
}

/**
 * The displayed page is the authentic page 25 and its row of 4700.00 can be read: not blank, the
 * picture of the reference in the row, its number, the value «16.6», its designation and the
 * edition header, at least at the page's nominal size, undistorted, uncovered, marked where the
 * original prints the value, and the value still there under that mark.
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
  const marked = reading.marked_value!;
  expect(marked.contrast, "the console's mark hides «16.6» on the page (no contrast)").toBeGreaterThan(
    marked.reference_contrast / 2,
  );
  expect(marked.match, "the console's mark hides «16.6» on the page").toBeGreaterThanOrEqual(LEAST_MARKED);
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
  const n = template.data.length;
  if (!n) return 0;
  const mean = template.data.reduce((a, b) => a + b, 0) / n;
  const centred = template.data.map((v) => v - mean);
  const norm = Math.sqrt(centred.reduce((a, b) => a + b * b, 0));
  if (norm === 0) return 0;
  let best = 0;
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
      if (spread > 1e-3 * Math.sqrt(n)) best = Math.max(best, product / (spread * norm));
    }
  }
  return best;
}
