import { createHash } from "node:crypto";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import zlib from "node:zlib";

import { expect, type Locator, type Page } from "@playwright/test";

/**
 * What a person sees of the row of 4700.00 «Auftragstaxe» on page 25 of the amendment of 1 July
 * 2026 in the Change Analyst's drawer, held against two curated reference screenshots, and the
 * original the drawer links to, hashed. Shared by the live journey
 * (change-analyst-4700.live.spec.ts) and its controls (e2e/original-page-control.spec.ts).
 *
 * The comparison is exact. The row is screenshot twice, with the console's marks as a person sees
 * them and with the marks hidden, and each screenshot must equal its reference (reference/) in
 * every channel of every pixel. Nothing is scored and nothing is tolerated: a pixel that is
 * fainter, darker, lighter or of another hue than the reference's fails like a missing digit.
 *
 * Pixels are only the same on the same renderer, so the references carry the renderer they were
 * made with (browser build, viewport, device pixel ratio, operating system and processor, the
 * console's fonts). On any other the check refuses to compare and accepts nothing.
 */

export const AMENDMENT_SHA256 = "ea19b151280ec1e64c167491b6f331d3c05258729ac320bd4f768062113f8441";

/**
 * The row on the displayed page, in CSS pixels from the corner of the page image (726 pixels
 * wide in the drawer): the whole table row with three pixels around its rules. The console's
 * three marks and their frames lie inside it.
 */
export const ROW = { x: 63, y: 100, width: 594, height: 22 };

const FOLDER = path.join(__dirname, "reference");
const RECORD = "page-25-row-4700.json";
const SHOTS = ["marks_shown", "marks_hidden"] as const;
type Shot = (typeof SHOTS)[number];
const TOLD: Record<Shot, string> = { marks_shown: "with the console's marks", marks_hidden: "without the console's marks" };

/** What draws the pixels: a screenshot equals a reference only where all of this is the same. */
export type Renderer = {
  chromium: string;
  viewport: { width: number; height: number };
  device_pixel_ratio: number;
  os: string;
  arch: string;
  /** The font families the page has loaded: they set where the drawer lays the page out. */
  fonts: string[];
};

/** The row as displayed now, and what displayed it. */
export type RowReading = {
  renderer: Renderer;
  /** The page image in the viewport, CSS pixels. */
  page: { x: number; y: number; width: number; height: number };
  /** The row as PNG, with the console's marks and with them hidden. */
  marks_shown: Buffer;
  marks_hidden: Buffer;
};

/** The reference screenshots' record (reference/page-25-row-4700.json). */
type Reference = {
  renderer: Renderer;
  page_css: { width: number; height: number };
  images: Record<Shot, { file: string; sha256: string }>;
};

/** Where a screenshot differs from its reference. */
export type Difference = {
  /** How many pixels differ in any channel; every pixel when the two are not of one size. */
  pixels: number;
  /** The smallest rectangle that holds them (end exclusive); null when none differs or the sizes do. */
  within: { x0: number; y0: number; x1: number; y1: number } | null;
  /** The first of them, for a person. */
  first: string;
};

/** The row of 4700.00 the drawer shows now. The drawer must show the page with its image. */
export async function readDisplayedPage(page: Page, viewer: Locator): Promise<RowReading> {
  const image = viewer.getByTestId("viewer-image").locator("img");
  await expect(image).toBeVisible();
  const seen = await image.evaluate(async (img: HTMLImageElement) => {
    await img.decode();
    await document.fonts.ready;
    const families = [...document.fonts].filter((face) => face.status === "loaded").map((face) => face.family.replace(/["']/g, ""));
    return {
      viewport: { width: window.innerWidth, height: window.innerHeight },
      device_pixel_ratio: window.devicePixelRatio,
      fonts: [...new Set(families)].sort(),
    };
  });
  const at = (await image.boundingBox())!;
  const { viewport } = seen;
  const clip = { x: at.x + ROW.x, y: at.y + ROW.y, width: ROW.width, height: ROW.height };
  expect(
    clip.x >= 0 && clip.y >= 0 && clip.x + clip.width <= viewport.width && clip.y + clip.height <= viewport.height,
    "the row of 4700.00 is not in view",
  ).toBe(true);
  const marks_shown = await page.screenshot({ clip, animations: "disabled" });
  const marks_hidden = await page.screenshot({
    clip,
    animations: "disabled",
    style: '[data-testid="viewer-mark"] { visibility: hidden !important; }',
  });
  const renderer = {
    chromium: page.context().browser()?.version() ?? "",
    viewport,
    device_pixel_ratio: seen.device_pixel_ratio,
    os: os.platform(),
    arch: os.arch(),
    fonts: seen.fonts,
  };
  return { renderer, page: at, marks_shown, marks_hidden };
}

/**
 * The displayed row is the reference row, pixel for pixel, with the console's marks and without
 * them. Refused before any pixel is compared: a renderer other than the references', a page
 * displayed at another size or off the pixel grid, and a reference that is not the file its
 * record names.
 */
export function expectAuthenticRow(reading: RowReading): void {
  const reference = record();
  expect(
    reading.renderer,
    "this renderer is not the one the reference screenshots were made with: no pixel is compared and nothing is accepted. " +
      "The references hold for that renderer alone and are remade only by the curator (reference/README.md)",
  ).toEqual(reference.renderer);
  const { x, y, width, height } = reading.page;
  expect(
    { on_whole_pixels: Number.isInteger(x) && Number.isInteger(y), width, height },
    "the page is not displayed as in the reference screenshots (CSS pixels): at another size, or off the pixel grid, the row is drawn with other pixels",
  ).toEqual({ on_whole_pixels: true, ...reference.page_css });
  const differences = differencesFromReference(reading);
  for (const shot of SHOTS) {
    const { pixels, within, first } = differences[shot];
    const where = within ? `, in columns ${within.x0} to ${within.x1 - 1} and rows ${within.y0} to ${within.y1 - 1} of the row` : "";
    expect(
      pixels,
      `the row of 4700.00 ${TOLD[shot]} is not the reference screenshot: ${pixels} of ${ROW.width * ROW.height} pixels differ${where} (${first})`,
    ).toBe(0);
  }
}

/** Each screenshot of the row against its reference, whatever the renderer: what a control asks. */
export function differencesFromReference(reading: RowReading): Record<Shot, Difference> {
  const reference = record();
  const against = (shot: Shot) => {
    const png = fs.readFileSync(path.join(FOLDER, reference.images[shot].file));
    expect(
      createHash("sha256").update(png).digest("hex"),
      `the reference screenshot ${reference.images[shot].file} is not the file its record names`,
    ).toBe(reference.images[shot].sha256);
    return difference(reading[shot], png);
  };
  return { marks_shown: against("marks_shown"), marks_hidden: against("marks_hidden") };
}

// Where a mark is added to the page and removed again, in CSS pixels from the corner of the page
// image (left, top, width, height): on the value, on the other marks, on blank paper and on the
// rules, in and around the row.
const REPAINTS: number[][] = [
  [158, 105, 6, 1],
  [300, 112, 1, 1],
  [300, 114, 1, 1],
  [80, 110, 1, 1],
  [163, 112, 1, 2],
  [300, 105, 1, 1],
  [400, 110, 1, 1],
  [178, 110, 1, 1],
  ...Array.from({ length: 24 }, (_, i) => [70 + ((i * 97) % 580), 101 + ((i * 7) % 20), 1 + (i % 3), 1 + (i % 2)]),
];

/**
 * The row is drawn the same after a repaint. A mark of the console's is added to the page, the
 * row is read, the mark is removed and the row is read again: the page is then what it was, and
 * must be the reference again in every pixel, at each of the places of ``REPAINTS``. Returns how
 * many repaints were checked.
 *
 * A browser smooths a curve differently when it repaints a part of a page than when it paints
 * the page first: with rounded frames around the marks, two pixels of one corner came out
 * otherwise after 31 of these 32 repaints (2026-12-06). So everything the console draws on the
 * row has straight edges, and this check fails the day it does not.
 */
export async function expectSameAfterRepaints(page: Page, viewer: Locator): Promise<number> {
  expectAuthenticRow(await readDisplayedPage(page, viewer));
  const frame = viewer.getByTestId("viewer-image");
  const changed: string[] = [];
  for (const [left, top, width, height] of REPAINTS) {
    await frame.evaluate(
      (element, place) => {
        const mark = element.querySelector('[data-testid="viewer-mark"]')!.cloneNode() as HTMLElement;
        mark.id = "repaint";
        for (const [property, value] of Object.entries({ ...place, background: "rgb(12, 74, 110)", outline: "0", "border-radius": "0" })) {
          mark.style.setProperty(property, value, "important");
        }
        element.append(mark);
      },
      { left: left + "px", top: top + "px", width: width + "px", height: height + "px" },
    );
    await readDisplayedPage(page, viewer);
    await frame.evaluate((element) => element.querySelector("#repaint")!.remove());
    const reading = await readDisplayedPage(page, viewer);
    for (const [shot, found] of Object.entries(differencesFromReference(reading))) {
      if (found.pixels) changed.push(`after the mark at (${left}, ${top}): ${found.pixels} pixels ${TOLD[shot as Shot]}, ${found.first}`);
    }
  }
  expect(changed, `the page as it was is not the reference after ${changed.length} repaints of ${REPAINTS.length}`).toEqual([]);
  return REPAINTS.length;
}

function record(): Reference {
  const file = path.join(FOLDER, RECORD);
  expect(fs.existsSync(file), `no reference screenshots are recorded (reference/${RECORD}): nothing is accepted without them`).toBe(true);
  return JSON.parse(fs.readFileSync(file, "utf8"));
}

/**
 * What the reading shows, written to ``folder`` as candidates for the references: the two
 * screenshots and their record. Candidates become references when the curator has compared them
 * with page 25 of the pinned original and commits them (reference/README.md). Nothing is written
 * over a file: references are replaced by a person who removes the old ones first.
 */
export function saveCandidates(reading: RowReading, folder: string): void {
  fs.mkdirSync(folder, { recursive: true });
  const write = (name: string, content: Buffer | string) => fs.writeFileSync(path.join(folder, name), content, { flag: "wx" });
  const images = Object.fromEntries(
    SHOTS.map((shot) => {
      const file = `page-25-row-4700-${shot.replace("_", "-")}.png`;
      write(file, reading[shot]);
      return [shot, { file, sha256: createHash("sha256").update(reading[shot]).digest("hex") }];
    }),
  );
  const candidate = {
    shows: "the row of 4700.00 «Auftragstaxe» on page 25 of the amendment of 1 July 2026, as the Change Analyst's drawer displays it",
    source_sha256: AMENDMENT_SHA256,
    renderer: reading.renderer,
    page_css: { width: reading.page.width, height: reading.page.height },
    row_css: ROW,
    images,
  };
  write(RECORD, JSON.stringify(candidate, null, 2) + "\n");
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

/** Red, green, blue and opacity of every pixel, row by row. */
export type Picture = { width: number; height: number; data: Buffer };

/** Two PNGs compared as what they show: every channel of every pixel, decoded. */
export function difference(displayed: Buffer, reference: Buffer): Difference {
  const [a, b] = [decodePng(displayed), decodePng(reference)];
  if (a.width !== b.width || a.height !== b.height) {
    const first = `${a.width} x ${a.height} pixels against the reference's ${b.width} x ${b.height}`;
    return { pixels: Math.max(a.width * a.height, b.width * b.height), within: null, first };
  }
  const colour = (picture: Picture, i: number) => `rgba(${[...picture.data.subarray(4 * i, 4 * i + 4)].join(", ")})`;
  const within = { x0: a.width, y0: a.height, x1: 0, y1: 0 };
  let pixels = 0;
  let first = "none";
  for (let i = 0; i < a.width * a.height; i++) {
    if (a.data.compare(b.data, 4 * i, 4 * i + 4, 4 * i, 4 * i + 4) === 0) continue;
    const [x, y] = [i % a.width, Math.floor(i / a.width)];
    if (!pixels) first = `the first in column ${x}, row ${y}: ${colour(a, i)} against the reference's ${colour(b, i)}`;
    pixels += 1;
    [within.x0, within.y0, within.x1, within.y1] = [Math.min(within.x0, x), Math.min(within.y0, y), Math.max(within.x1, x + 1), Math.max(within.y1, y + 1)];
  }
  return { pixels, within: pixels ? within : null, first };
}

/** A PNG of 8 bits a channel, RGB or RGBA, not interlaced (what a screenshot and pdftoppm write). */
export function decodePng(png: Buffer): Picture {
  let width = 0;
  let height = 0;
  let channels = 0;
  const packed: Buffer[] = [];
  for (let at = 8; at < png.length; ) {
    const length = png.readUInt32BE(at);
    const type = png.toString("latin1", at + 4, at + 8);
    const body = png.subarray(at + 8, at + 8 + length);
    if (type === "IHDR") {
      [width, height] = [body.readUInt32BE(0), body.readUInt32BE(4)];
      const [depth, kind, interlaced] = [body[8], body[9], body[12]];
      if (depth !== 8 || (kind !== 2 && kind !== 6) || interlaced) throw new Error("a PNG of another kind than 8-bit RGB or RGBA: not read");
      channels = kind === 6 ? 4 : 3;
    }
    if (type === "IDAT") packed.push(body);
    at += 12 + length;
  }
  const raw = zlib.inflateSync(Buffer.concat(packed));
  const stride = width * channels;
  if (!channels || raw.length !== height * (stride + 1)) throw new Error("a PNG whose pixels are not all there: not read");
  const data = Buffer.alloc(width * height * 4, 255);
  let above = Buffer.alloc(stride);
  for (let y = 0; y < height; y++) {
    // each row is stored as the difference to a prediction from its left and upper neighbours
    const filter = raw[y * (stride + 1)];
    const line = Buffer.from(raw.subarray(y * (stride + 1) + 1, (y + 1) * (stride + 1)));
    for (let i = 0; i < stride; i++) {
      const a = i >= channels ? line[i - channels] : 0;
      const b = above[i];
      const c = i >= channels ? above[i - channels] : 0;
      let predicted = 0;
      if (filter === 1) predicted = a;
      else if (filter === 2) predicted = b;
      else if (filter === 3) predicted = (a + b) >> 1;
      else if (filter === 4) {
        const [pa, pb, pc] = [Math.abs(b - c), Math.abs(a - c), Math.abs(a + b - 2 * c)];
        predicted = pa <= pb && pa <= pc ? a : pb <= pc ? b : c;
      } else if (filter !== 0) throw new Error("a PNG with an unknown row filter: not read");
      line[i] = (line[i] + predicted) & 255;
    }
    for (let x = 0; x < width; x++) line.copy(data, 4 * (y * width + x), x * channels, (x + 1) * channels);
    above = line;
  }
  return { width, height, data };
}
