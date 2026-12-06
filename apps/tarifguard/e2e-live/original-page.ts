import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";

import { expect, type Locator, type Page } from "@playwright/test";

/**
 * What a person sees of page 25 of the amendment of 1 July 2026 in the Change Analyst's drawer,
 * measured against a trusted crop of the authentic BAG file, and the original the drawer links to,
 * hashed. Shared by the live journey (change-analyst-4700.live.spec.ts) and its controls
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
 * region with the reference at the displayed size, searching a few pixels for the best fit: a
 * tolerance for another poppler version, the browser's scaling and rounding. A word's picture
 * hardly changes when one character of it does (with the point erased, or with an 8 for a 6, the
 * word still fits at 0.94), so each character of the value is asked for by itself: its ink in its
 * own strip of the word, where the word was found. Nor does it change much when something is
 * added (a second point: 1.6.6; one more digit: 16.66), so where the reference prints nothing, in
 * the value's box and beside it, the page may show nothing either.
 *
 * The console's own marks are an overlay, not the original, so the page is compared with them
 * hidden. What they do to it is asked separately, on the page as a person sees it: their place,
 * the words of the row once more with them shown, each character of the value, the top of its
 * digits and the old value under them (a mark may tint what it lies on, evenly, and nothing more),
 * and that the value's own mark is painted, whatever its neighbours paint.
 *
 * Every threshold is measured at one display: the size the drawer shows the page at, at one device
 * pixel per CSS pixel (reference/README.md). At another the check refuses the size, not the page.
 */

export const AMENDMENT_SHA256 = "ea19b151280ec1e64c167491b6f331d3c05258729ac320bd4f768062113f8441";

type Box = { x0: number; y0: number; x1: number; y1: number };
/** A rectangle of whole pixels of a screenshot. */
type Pixels = { x: number; y: number; width: number; height: number };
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
  /** The characters of «16.6» one by one, with the ink of each as the crop prints it. */
  value_glyphs_pt: { of: string; glyphs: { reads: string; ink: Box }[] };
  /** Other digits the same file prints in the same type: where, and the top of their word's box. */
  other_digits_pt: Record<string, { page: number; of: string; word_y0: number; ink: Box }>;
};

const FOLDER = path.join(__dirname, "reference");
const REFERENCE: Reference = JSON.parse(
  fs.readFileSync(path.join(FOLDER, "amendment-2026-07-01-p25-band.json"), "utf8"),
);

/** The characters of «16.6» as the authentic page prints them, left to right, with the ink of
 * each (PDF points, from the reference). */
export const VALUE_GLYPHS = REFERENCE.value_glyphs_pt.glyphs;
/** Where the authentic page prints the decimal point of «16.6». */
export const DECIMAL_POINT = VALUE_GLYPHS.find((glyph) => glyph.reads === ".")!;
/** The box pdftotext gives the word «16.6» on the authentic page. */
export const VALUE_BOX = REFERENCE.words_pt["16.6"];
/** Digits the same file prints elsewhere in the same type: what a control puts in place of one. */
export const OTHER_DIGITS = REFERENCE.other_digits_pt;
/** The page's size in PDF points: what a mark's place on the page is a share of. */
export const PAGE_SIZE = REFERENCE.page_size_pt;

/** Luminance 0 to 255, row by row. */
export type Gray = { width: number; height: number; data: number[] };

/** The words the journey reads in the row of 4700.00, read once more with the console's marks
 * shown; the value first. The old value «21.6» is not among them: struck through, its word alone
 * fits the reference at 0.92 at the API's resolution, too near the least asked; what its mark does
 * to it is asked like a character of the value (``old_value``, reference/README.md). */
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

/** What the console's marks do to a patch of the page: the same pixels with the marks shown and
 * hidden. */
export type UnderMarks = {
  /** How alike the two pictures are (their correlation): 1 when the marks lay nothing on the
   * patch but an even tint, which changes every pixel alike; less for a fill, a frame or a line
   * that covers part of it. */
  same: number;
  /** The share of the patch's contrast the marks leave: 0.8 under the console's tint. */
  kept: number;
  /** The most the marks change one pixel beyond the tint that fits the patch best, as a share of
   * the patch's range from paper to ink: 0 under an even tint, however small what else lies on
   * the patch. */
  most: number;
};

/** One character of the value in its strip of the word: on the page itself (the console's marks
 * hidden) against the reference, what the marks do to the same pixels, and which pixels of the
 * band's screenshot those are. */
export type GlyphReading = { reads: string; plain: RegionReading; marked: UnderMarks; pixels: Pixels };

export type PageReading = {
  /** Displayed CSS pixels per PDF point: 1 is the page at its nominal size (72 per inch). */
  scale: number;
  /** Device pixels per CSS pixel of the screenshots. */
  device_pixels: number;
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
  /** The characters of «16.6» one by one («1», «6», the decimal point, «6»): each in its strip of
   * the word, where the word was found. */
  value_glyphs: GlyphReading[];
  /** The darkest the page is, the console's marks hidden, where the reference prints nothing: in
   * the box of «16.6», before it back to the old value and one digit's width after it, as a share
   * of the range from paper to ink there. 0 on the authentic page but for the soft edges of its
   * characters; a point or a digit more is as dark as the value's own. */
  added: number;
  /** Each word of the row as a person sees it, the console's marks shown: its whole box on the
   * page, so a frame or a fill a mark lays on the word counts against what can be read. */
  marked: Record<string, RegionReading>;
  /** The top of the value under the marks: the first row of its box, which the strips of the
   * characters begin below, between the rounded corners of a mark's frame. The digits begin at
   * the box's edge, so the row above this one is where the frame of the value's own mark lies.
   * Null where the strips begin in the box's first row themselves. */
  value_top: UnderMarks | null;
  /** The old value «21.6», struck through on the page and marked by the console: what its mark
   * does to the word. */
  old_value: UnderMarks;
  /** How much the value's own mark paints at the value: the mean difference in grey levels
   * between all marks shown and all but that one, over the box of «16.6» and the two pixels
   * around it where a frame lies; 0 when it paints nothing there, whatever its neighbours do. */
  highlight: number;
  /** The band as displayed (PNG, marks hidden): evidence. */
  displayed: Buffer;
};

const SEARCH = 3; // pixels searched around the expected place of a region
const FRACTIONS = [-0.5, -0.25, 0, 0.25]; // and parts of a pixel: thin strokes fall between two pixels
// Least correlation of a displayed region with its reference, calibrated on renderings of the
// pinned file (reference/README.md): the authentic page reaches 0.84 in the row and 0.97 in each
// word; another page of the same file, or the page at 72 dpi and coarser, stays below 0.75.
const LEAST: Record<RegionName, number> = { row: 0.75, tax_points: 0.85, position: 0.85, designation: 0.85, edition: 0.85 };
// A word in its whole box with the marks shown, as a person sees it: 0.92 under a translucent mark
// framed around the box, 0.64 under one whose frame lies on the digits (reference/README.md).
const LEAST_MARKED = 0.85;
// The decimal point in its strip: 0.91 and more on the authentic page from 90 dpi up (0.98 as the
// API renders it), 0 with the point erased, 0.60 at most on another page (reference/README.md).
const LEAST_POINT = 0.8;
// A digit of the value in its strip, at the calibrated display: 0.956 and more on the authentic
// page as the API renders it, 0.879 at most with another digit of the same type in its place
// («18.6», «16.8»; «10.6», «16.0», «15.6», «16.5» and «13.6» stay under 0.78) (reference/README.md).
const LEAST_DIGIT = 0.92;
// What the marks may do to a character of the value, to the top row of its box or to the old
// value, under them: tint it evenly. Against the same pixels without the marks the console's tint
// gives 1.000 and leaves 0.8 of the contrast; a square in the tint's colour over the decimal point
// gives 0.84, a frame inside the box 0.77 and less, an opaque fill 0 (reference/README.md).
const LEAST_SAME = 0.95;
const LEAST_KEPT = 0.5;
// And no pixel of it may change by more than this share of the patch's range beyond that tint:
// 0.01 under the console's tint (rounding), 0.3 and more for one displayed pixel a mark paints
// white, grey or dark, which the patch as a whole hardly shows (reference/README.md).
const MOST_CHANGED = 0.1;
// Where the reference prints nothing (less than BLANK of the range from paper to ink) the page may
// show nothing either, in the value's box and beside it: what stands between or after its
// characters is read with them (1.6.6, 16.66). The soft edges of the characters reach 0.13 on the
// authentic page as the API renders it; a second point of one pixel of the page image is displayed
// at 0.35, the decimal point itself at 0.46, one more digit at 0.99 (reference/README.md).
const BLANK = 0.05;
const MOST_ADDED = 0.25;
const AFTER_VALUE_PT = 5; // one digit's advance in the row's type; the table's rule stands 5.6 after the box
// What the value's own mark paints at the value, in grey levels: 30 for the console's mark, 7 for
// its tint alone, 23 for its frame alone, 0 for a mark that is not painted, also when the marks
// beside it are (reference/README.md).
const LEAST_HIGHLIGHT = 2;
const FRAME = 2; // CSS pixels around a word in which a mark's frame lies
const GLYPH_MARGIN_PT = 0.25; // beside a character's ink, in its strip
// The display every threshold here is measured at (reference/README.md): the drawer shows the page
// 726 CSS pixels wide, 1.22 per PDF point (the row's digits about 8 pixels high), at one device
// pixel per CSS pixel. At another size the same page gives other scores, because a mark's
// frame and the table's thin rules fall differently on the pixels: of 67 widths from 596 to 728
// pixels 8 refuse the authentic page. So the check judges the size it is measured at and no other.
const CALIBRATED = { width: 726, device_pixels: 1 };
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
      // its place among the children of the page's frame: how a style names this mark alone
      const nth = Array.prototype.indexOf.call(el.parentElement?.children ?? [], el) + 1;
      return { x0: r.left, y0: r.top, x1: r.right, y1: r.bottom, nth, framed: el.parentElement?.dataset.testid === "viewer-image" };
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
  // and with every mark but the value's own (the nearest to where the original prints «16.6»):
  // what that one mark paints is the difference to ``seen``, its neighbours being in both
  const own = marks[offsets.indexOf(Math.min(...offsets))];
  const others =
    own && own.framed
      ? await page.screenshot({
          clip,
          animations: "disabled",
          style: `[data-testid="viewer-image"] > :nth-child(${own.nth}) { visibility: hidden !important; }`,
        })
      : seen;
  const [shot, marked, unmarked, reference] = await decode(page, [displayed, seen, others, png]);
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
    // the reference from the region's corner on, moved by ``dx``, ``dy`` displayed pixels, at the
    // displayed size: each of its ``width`` x ``height`` cells is one displayed pixel of the
    // reference (``step``). The region's own extent is not stretched onto the whole pixels, or the
    // best fit would be a stretch and ``moved`` no longer a shift of the page.
    const template = (dx: number, dy: number) => {
      const x0 = (region.x0 - band.x0) / pt + dx * step;
      const y0 = (region.y0 - band.y0) / pt + dy * step;
      return sample(reference, { x0, y0, x1: x0 + width * step, y1: y0 + height * step }, width, height);
    };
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

  /** The whole pixels of a screenshot a region lies in, where a region found before says the page
   * is (``moved``), and the reference at those pixels: each cell exactly the part of the reference
   * that pixel shows. Of those pixels only the ones ``within`` are taken, where a limit is given;
   * ``reach`` names columns the region is taken out to on either side, where it ends before them. */
  const placed = (
    region: Box,
    moved: { x: number; y: number },
    within?: Box,
    reach?: { x0: number; x1: number },
  ): { pixels: Pixels; template: Gray } => {
    const left = Math.min(Math.floor(across(region.x0) + moved.x), reach?.x0 ?? Infinity);
    const right = Math.max(Math.ceil(across(region.x1) + moved.x), reach?.x1 ?? -Infinity);
    const x = Math.max(left, within?.x0 ?? 0);
    const y = Math.max(Math.floor(down(region.y0) + moved.y), within?.y0 ?? 0);
    const width = Math.min(right, within?.x1 ?? shot.width) - x;
    const height = Math.min(Math.ceil(down(region.y1) + moved.y), within?.y1 ?? shot.height) - y;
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
    return { pixels: { x, y, width, height }, template };
  };

  /** A region of ``shot`` against the reference without a search, on the pixels ``placed`` gives
   * it. For a region too small to be searched for by itself. */
  const readAt = (
    region: Box & { reads: string },
    shot: Gray,
    moved: { x: number; y: number },
    within?: Box,
    reach?: { x0: number; x1: number },
  ): RegionReading & { pixels: Pixels } => {
    const { pixels, template } = placed(region, moved, within, reach);
    const shown = crop(shot, pixels.x, pixels.y, pixels.width, pixels.height);
    return {
      reads: region.reads,
      match: bestPlace(shown, template).match,
      contrast: deviation(shown),
      reference_contrast: deviation(template),
      pixels,
    };
  };

  /** What the marks do to ``pixels``: the screenshot with them against the one without. */
  const underMarks = ({ x, y, width, height }: Pixels): UnderMarks => {
    const page = crop(shot, x, y, width, height);
    const seen = crop(marked, x, y, width, height);
    const contrast = deviation(page);
    // the tint that fits the patch best turns a pixel ``v`` of the page into ``gain * v + offset``
    const mean = (data: number[]) => data.reduce((a, b) => a + b, 0) / (data.length || 1);
    const [of, to] = [mean(page.data), mean(seen.data)];
    const spread = page.data.reduce((sum, v) => sum + (v - of) ** 2, 0);
    const gain = spread ? page.data.reduce((sum, v, i) => sum + (v - of) * (seen.data[i] - to), 0) / spread : 0;
    const range = Math.max(...page.data) - Math.min(...page.data);
    const most = range
      ? Math.max(...page.data.map((v, i) => Math.abs(seen.data[i] - (to + gain * (v - of))))) / range
      : 1;
    return { same: bestPlace(seen, page).match, kept: contrast ? deviation(seen) / contrast : 0, most };
  };

  const found = Object.fromEntries(REGIONS.map((name) => [name, read(regions[name], shot)])) as Record<
    RegionName,
    ReturnType<typeof read>
  >;
  const word = (name: string) => ({ ...words[name], reads: name });
  // The characters of the value one by one: the ink of each with a quarter of a point beside it,
  // over the height of the word, placed where the word was found on the page itself (the marks
  // move nothing of the page). Read in both screenshots on the same pixels: those at least half a
  // CSS pixel inside the word's box, because a mark's frame lies around that box and the browser
  // paints it on whole pixels, up to half a pixel from where the box is laid out. Between two
  // characters no column is left out: a strip is read out to where the next begins, the first
  // from the left edge of those pixels and the last to their right edge. What stands between two
  // characters belongs to the value (with a second point it reads 1.6.6).
  const inside = (box: Box): Box => ({
    x0: Math.ceil(across(box.x0) + zoom / 2),
    y0: Math.ceil(down(box.y0) + zoom / 2),
    x1: Math.floor(across(box.x1) - zoom / 2),
    y1: Math.floor(down(box.y1) - zoom / 2),
  });
  const within = inside(value);
  const where = found.tax_points.moved;
  const strips = VALUE_GLYPHS.map(({ reads, ink }) => ({
    x0: ink.x0 - GLYPH_MARGIN_PT,
    y0: value.y0,
    x1: ink.x1 + GLYPH_MARGIN_PT,
    y1: value.y1,
    reads,
  }));
  const glyphs = strips.map((strip, index) => {
    const next = strips[index + 1];
    const reach = {
      x0: index ? Infinity : within.x0,
      x1: next ? Math.floor(across(next.x0) + where.x) : within.x1,
    };
    const { pixels, ...plain } = readAt(strip, shot, where, within, reach);
    return { reads: strip.reads, plain, marked: underMarks(pixels), pixels };
  });
  // The top of the digits. They begin at the edge of the word's box, and the strips a row or more
  // below it: under the marks the row above the box's first is the frame of the value's own mark,
  // and that first row is the page's own again, evenly tinted, between the frame's rounded corners
  // (they reach one CSS pixel into it from either side). A mark that lies on the top of a digit
  // alone (a bar on the «1»: it reads 7) changes that row.
  const first = Math.round(down(value.y0));
  const corner = Math.ceil(zoom);
  const top = { x: within.x0 + corner, y: first, width: within.x1 - within.x0 - 2 * corner, height: within.y0 - first };
  // Nothing more than the value: its box, the space before it back to the old value and one
  // digit's width after it, the marks hidden. How dark is the page where the reference is blank?
  const cell = placed({ x0: words["21.6"].x1, y0: value.y0, x1: value.x1 + AFTER_VALUE_PT, y1: value.y1 }, where);
  // (paper is what most of the cell shows, its median; ink the darkest of it)
  const darkness = (image: Gray) => {
    const paper = [...image.data].sort((a, b) => a - b)[image.data.length >> 1] ?? 0;
    const ink = Math.min(...image.data);
    return image.data.map((v) => (paper > ink ? (paper - v) / (paper - ink) : 1));
  };
  const printed = darkness(cell.template);
  const shown = darkness(crop(shot, cell.pixels.x, cell.pixels.y, cell.pixels.width, cell.pixels.height));
  const added = shown.length === printed.length ? Math.max(0, ...shown.filter((_, i) => printed[i] <= BLANK)) : 1;
  // the old value, struck through and marked: what its mark does to the word, in the same way
  const struck = inside(words["21.6"]);
  // the box of the value with the frame's width around it, in both screenshots: the same pixels
  const around = (image: Gray) =>
    crop(
      image,
      Math.round(across(value.x0) - FRAME * zoom),
      Math.round(down(value.y0) - FRAME * zoom),
      Math.round((value.x1 - value.x0) * scale * zoom + 2 * FRAME * zoom),
      Math.round((value.y1 - value.y0) * scale * zoom + 2 * FRAME * zoom),
    );
  const without = around(unmarked).data;
  const painted = around(marked).data;
  const highlight = without.length ? without.reduce((sum, v, i) => sum + Math.abs(v - painted[i]), 0) / without.length : 0;
  const strip = ({ moved: _, ...reading }: ReturnType<typeof read>): RegionReading => reading;
  return {
    scale,
    device_pixels: zoom,
    aspect: at.height / at.width,
    page_aspect: size.height / size.width,
    natural,
    uncovered,
    mark_offset_pt: offsets.length ? Math.min(...offsets) : null,
    regions: Object.fromEntries(REGIONS.map((name) => [name, strip(found[name])])) as Record<RegionName, RegionReading>,
    value_glyphs: glyphs,
    added,
    marked: Object.fromEntries(WORDS.map((name) => [name, strip(read(word(name), marked))])),
    value_top: top.height > 0 && top.width > 0 ? underMarks(top) : null,
    old_value: underMarks({ x: struck.x0, y: struck.y0, width: struck.x1 - struck.x0, height: struck.y1 - struck.y0 }),
    highlight,
    displayed,
  };
}

/**
 * The displayed page is the authentic page 25 and its row of 4700.00 can be read: shown at the
 * size the check is calibrated for, not blank, the picture of the reference in the row, its
 * number, the value «16.6» character by character with nothing added between or beside its
 * characters, its designation and the edition header, undistorted, uncovered, marked where the
 * original prints the value with a mark of its own that is painted, and no word of the row, no
 * character of the value, not the top of its digits and not the old value covered by a mark, its
 * frame included: under the marks they are the page's own pixels, evenly tinted.
 */
export function expectAuthenticRow(reading: PageReading): void {
  const { regions } = reading;
  const width = reading.scale * PAGE_SIZE.width;
  expect(
    Math.abs(width - CALIBRATED.width) <= 0.5 && Math.abs(reading.device_pixels - CALIBRATED.device_pixels) < 0.01,
    "the page is displayed at another size than the check is calibrated for " +
      `(${width.toFixed(1)} CSS pixels wide at ${reading.device_pixels} device pixels each; ` +
      `calibrated: ${CALIBRATED.width} at ${CALIBRATED.device_pixels}): its scores say nothing here`,
  ).toBe(true);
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
  // a strip is too small for its contrast to say much against the reference's: the character is
  // there when the strip's picture is the reference's (0 without the point)
  reading.value_glyphs.forEach((glyph, index) => {
    if (glyph.reads === ".") {
      expect(
        glyph.plain.match,
        "the displayed page shows no decimal point in «16.6» where the authentic page prints it: the value reads 166",
      ).toBeGreaterThanOrEqual(LEAST_POINT);
    } else {
      expect(
        glyph.plain.match,
        `the displayed page does not show «${glyph.reads}», character ${index + 1} of «16.6», as the authentic page prints it: another digit stands there`,
      ).toBeGreaterThanOrEqual(LEAST_DIGIT);
    }
  });
  expect(
    reading.added,
    "the displayed page shows ink in or beside «16.6» where the authentic page prints none: the value reads otherwise",
  ).toBeLessThanOrEqual(MOST_ADDED);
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
  // each character of the value, and the old value, once more under the marks: the picture of the
  // page itself, evenly tinted and nothing else, whatever the word as a whole still fits
  const evenlyTinted = (under: UnderMarks, hidden: string) => {
    expect(under.same, `the console's mark hides ${hidden}`).toBeGreaterThanOrEqual(LEAST_SAME);
    expect(under.kept, `the console's mark hides ${hidden} (too little contrast left)`).toBeGreaterThanOrEqual(LEAST_KEPT);
    expect(under.most, `the console's mark hides ${hidden} (a pixel changed by more than a tint)`).toBeLessThanOrEqual(MOST_CHANGED);
  };
  reading.value_glyphs.forEach((glyph, index) =>
    evenlyTinted(
      glyph.marked,
      glyph.reads === "."
        ? "the decimal point of «16.6» on the page: with the marks shown the value reads 166"
        : `«${glyph.reads}», character ${index + 1} of «16.6», on the page`,
    ),
  );
  if (reading.value_top) evenlyTinted(reading.value_top, "the top of «16.6» on the page");
  evenlyTinted(reading.old_value, "the old value «21.6» on the page");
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
