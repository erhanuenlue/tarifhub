import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import zlib from "node:zlib";

import { type Browser, expect, type Locator, type Page } from "@playwright/test";

/**
 * What a person sees of the row of 4700.00 «Auftragstaxe» on page 25 of the amendment of 1 July
 * 2026 in the Change Analyst's drawer, held against two curated reference screenshots, and the
 * original the drawer links to, hashed. Shared by the live journey
 * (change-analyst-4700.live.spec.ts) and its controls (e2e/original-page-control.spec.ts).
 *
 * The comparison is exact. The row is screenshot with the console's marks as a person sees them
 * and with the marks hidden, and each screenshot must equal its reference (reference/) in every
 * channel of every pixel. Nothing is scored and nothing is tolerated: a pixel that is fainter,
 * darker, lighter or of another hue than the reference's fails like a missing digit.
 *
 * A screenshot is of one moment. The row is taken as the browser paints it, with nothing stopped
 * or hidden for the picture, and it is read three times: with the marks, without them, with them
 * again. Where an animation is in effect before the first screenshot or after the last, where the
 * document changes in between or where the third picture is not the first, the page was not at
 * rest, and nothing is accepted. What a page shows at another time, no reading says, and between
 * two screenshots the reading knows only what the document's changes and the next one tell it.
 *
 * Pixels are only the same on the same renderer, so the references carry the renderer they were
 * made with (browser build, the system and the processor the browser says it runs on, viewport,
 * device pixel ratio, the console's fonts). On any other the check refuses to compare and accepts
 * nothing.
 *
 * What the check is for: the console as committed and the installation as provisioned
 * (tarifhub-4700), not a page written to deceive the test and not events between two screenshots.
 * What follows from that for the reading (a stylesheet rule keyed on the reading's own, an
 * animation that begins and ends between two screenshots, a change of the reading's own
 * stylesheet) is stated as limits, with the reasons, in reference/README.md.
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
/**
 * The two reference screenshots (reference/), by the names this check gives them. A file is
 * opened under these names alone, here and in the controls: the record must name the same two,
 * and no name is taken from it.
 */
export const REFERENCE_FILES: Record<Shot, string> = {
  marks_shown: "page-25-row-4700-marks-shown.png",
  marks_hidden: "page-25-row-4700-marks-hidden.png",
};
// what hides the console's marks for the second screenshot, in a stylesheet of the reading's own
const HIDE = '[data-testid="viewer-mark"] { visibility: hidden !important; }';
// how long what moves on the page is given to come to rest before the row is read
const SETTLE_MS = 3_000;

/** What draws the pixels: a screenshot equals a reference only where all of this is the same. */
export type Renderer = {
  chromium: string;
  /** The system and the processor the browser runs on, in the browser's own words (``platformOf``). */
  platform: string;
  architecture: string;
  bitness: string;
  viewport: { width: number; height: number };
  device_pixel_ratio: number;
  /** The font families the page has loaded: they set where the drawer lays the page out. */
  fonts: string[];
};

/** The row as displayed now, and what displayed it. */
export type RowReading = {
  renderer: Renderer;
  /** The page image in the viewport, CSS pixels. */
  page: { x: number; y: number; width: number; height: number };
  /** The row as PNG, as the browser painted it, with the console's marks and with them hidden. */
  marks_shown: Buffer;
  marks_hidden: Buffer;
  /**
   * What was not at rest while the row was read: animations in effect, changes of the document,
   * a page that reports another state after the screenshots than before them, a row that was not
   * the same once its marks had been hidden and shown again. Empty for a reading of one state.
   */
  unsettled: string[];
};

/** The reference screenshots' record (reference/page-25-row-4700.json). */
type Reference = {
  source_sha256: string;
  row_css: typeof ROW;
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

const PLATFORMS = new WeakMap<Browser, Promise<Pick<Renderer, "platform" | "architecture" | "bitness">>>();
// a secure page that the asking context answers itself: the name exists nowhere
const ASKED = "https://renderer.invalid/";

/**
 * The system and the processor the browser runs on, in its own words (its user-agent client
 * hints), asked in a context of its own. Not what this process runs on: the browser may run on
 * another machine, or translated. And not what a page of the test's context says: a context with
 * a user agent set (a device descriptor sets one, and the test runner hands it to every context
 * made in a test) names the system that user agent names. So the context asked has its user agent
 * explicitly unset. A browser that does not say is no known renderer.
 */
export function platformOf(browser: Browser | null): Promise<Pick<Renderer, "platform" | "architecture" | "bitness">> {
  if (!browser) return Promise.resolve({ platform: "", architecture: "", bitness: "" });
  let said = PLATFORMS.get(browser);
  if (!said) {
    said = (async () => {
      // unset, not left out: left out, the test runner's default (the project's device descriptor) applies
      const context = await browser.newContext({ userAgent: undefined });
      try {
        await context.route(ASKED, (route) => route.fulfill({ contentType: "text/html", body: "<!doctype html><title>renderer</title>" }));
        const page = await context.newPage();
        await page.goto(ASKED);
        return await page.evaluate(async () => {
          const hints = (navigator as Navigator & { userAgentData?: { getHighEntropyValues(wanted: string[]): Promise<Record<string, unknown>> } }).userAgentData;
          const told = hints ? await hints.getHighEntropyValues(["platform", "architecture", "bitness"]) : {};
          return { platform: String(told.platform ?? ""), architecture: String(told.architecture ?? ""), bitness: String(told.bitness ?? "") };
        });
      } finally {
        await context.close();
      }
    })();
    PLATFORMS.set(browser, said);
  }
  return said;
}

/**
 * What the page says of itself where the row is read. Runs in the page, on the drawer or on the
 * whole document: it waits for the page image and the fonts, then tells the viewport, the fonts
 * loaded, where the image and the console's marks are, and every animation in effect.
 */
async function look(root: Element) {
  const image = root.querySelector<HTMLImageElement>('[data-testid="viewer-image"] img');
  if (image) await image.decode();
  await document.fonts.ready;
  const box = (element: Element) => {
    const { x, y, width, height } = element.getBoundingClientRect();
    return { x, y, width, height };
  };
  const families = [...document.fonts].filter((face) => face.status === "loaded").map((face) => face.family.replace(/["']/g, ""));
  return {
    viewport: { width: window.innerWidth, height: window.innerHeight },
    device_pixel_ratio: window.devicePixelRatio,
    fonts: [...new Set(families)].sort(),
    image: image && { source: image.currentSrc, pixels: [image.naturalWidth, image.naturalHeight], at: box(image) },
    marks: [...root.querySelectorAll('[data-testid="viewer-mark"]')].map(box),
    animations: document.getAnimations().map((animation) => {
      const named = animation as Animation & { animationName?: string; transitionProperty?: string };
      const on = (animation.effect as KeyframeEffect | null)?.target?.tagName.toLowerCase() ?? "?";
      return `an animation is in effect (${named.animationName ?? named.transitionProperty ?? "unnamed"}, ${animation.playState}) on <${on}>`;
    }),
  };
}

/** The font families the page has loaded: the console lays the drawer out with them. */
export async function loadedFonts(page: Page): Promise<string[]> {
  return (await page.locator("html").evaluate(look)).fonts;
}

type Box = { x: number; y: number; width: number; height: number };
const rowClip = (image: Box) => ({ x: image.x + ROW.x, y: image.y + ROW.y, width: ROW.width, height: ROW.height });
// A screenshot of what the browser paints at that moment: no animation is stopped, wound on or
// set back for it, and no caret hidden. The check asks itself whether anything moves.
const asPainted = (clip: Box) => ({ clip, animations: "allow" as const, caret: "initial" as const });

/**
 * The row of 4700.00 the drawer shows now. The drawer must show the page with its image.
 *
 * Three screenshots of the row, one after the other: with the console's marks, with the marks
 * hidden, with the marks again. While they are taken the document is watched, and the page is
 * asked what it shows, its animations included, before the first and after the last, not in
 * between. The reading says what was not at rest (``unsettled``); whether that is acceptable is
 * not decided here.
 */
export async function readDisplayedPage(page: Page, viewer: Locator): Promise<RowReading> {
  await expect(viewer.getByTestId("viewer-image").locator("img")).toBeVisible();
  // a drawer that slides in comes to rest: what still moves after this is told in the reading
  await page.waitForFunction(() => document.getAnimations().length === 0, null, { timeout: SETTLE_MS }).catch(() => undefined);
  const before = await viewer.evaluate(look);
  const at = before.image!.at;
  const { viewport } = before;
  const clip = rowClip(at);
  expect(
    clip.x >= 0 && clip.y >= 0 && clip.x + clip.width <= viewport.width && clip.y + clip.height <= viewport.height,
    "the row of 4700.00 is not in view",
  ).toBe(true);
  // every change of the document from here to the last screenshot, and the stylesheet that hides the marks
  const watch = await page.evaluateHandle((rule) => {
    const seen: MutationRecord[] = [];
    const observer = new MutationObserver((records) => void seen.push(...records));
    observer.observe(document, { subtree: true, childList: true, attributes: true, characterData: true });
    const hide = document.createElement("style");
    hide.textContent = rule;
    return { seen, observer, hide };
  }, HIDE);
  const marks_shown = await page.screenshot(asPainted(clip));
  await watch.evaluate(({ hide }) => void document.documentElement.append(hide));
  const marks_hidden = await page.screenshot(asPainted(clip));
  await watch.evaluate(({ hide }) => hide.remove());
  const again = await page.screenshot(asPainted(clip));
  const after = await viewer.evaluate(look);
  const changes = await watch.evaluate(({ seen, observer, hide }) => {
    seen.push(...observer.takeRecords());
    observer.disconnect();
    const counted = new Map<string, number>();
    for (const record of seen) {
      // A change that adds or removes nothing but the reading's own stylesheet is taken for the
      // reading's own, wherever it happens and however often (a stated limit: reference/README.md)
      if (record.type === "childList" && [...record.addedNodes, ...record.removedNodes].every((node) => node === hide)) continue;
      const what = `the document changed (${record.type} of <${record.target.nodeName.toLowerCase()}>${record.attributeName ? ", " + record.attributeName : ""})`;
      counted.set(what, (counted.get(what) ?? 0) + 1);
    }
    return [...counted].map(([what, times]) => (times > 1 ? `${what}, ${times} times` : what));
  });
  await watch.dispose();
  const told = (state: typeof before) => JSON.stringify({ ...state, animations: [] });
  const moved = difference(again, marks_shown, "the first screenshot's");
  const unsettled = [
    ...new Set([...before.animations, ...after.animations]),
    ...changes,
    ...(told(before) === told(after) ? [] : ["after the screenshots the page reports another viewport, other fonts, or its image or marks elsewhere than before them"]),
    ...(moved.pixels ? [`with its marks shown again the row is not what it was before they were hidden: ${moved.pixels} pixels differ (${moved.first})`] : []),
  ];
  const browser = page.context().browser();
  const renderer = {
    chromium: browser?.version() ?? "",
    ...(await platformOf(browser)),
    viewport,
    device_pixel_ratio: before.device_pixel_ratio,
    fonts: before.fonts,
  };
  return { renderer, page: at, marks_shown, marks_hidden, unsettled };
}

/**
 * The displayed row is the reference row, pixel for pixel, with the console's marks and without
 * them. Refused before any pixel is compared: a record that is not of this check, a renderer
 * other than the references', a page that was not at rest while it was read, a page displayed at
 * another size or off the pixel grid, and a reference that is not the file its record names.
 * ``folder`` holds the references: the committed ones, unless a control stages others.
 */
export function expectAuthenticRow(reading: RowReading, folder = FOLDER): void {
  const reference = record(folder);
  expect(
    reading.renderer,
    "this renderer is not the one the reference screenshots were made with: no pixel is compared and nothing is accepted. " +
      "The references hold for that renderer alone and are remade only by the curator (reference/README.md)",
  ).toEqual(reference.renderer);
  expectAtRest(reading);
  const { x, y, width, height } = reading.page;
  expect(
    { on_whole_pixels: Number.isInteger(x) && Number.isInteger(y), width, height },
    "the page is not displayed as in the reference screenshots (CSS pixels): at another size, or off the pixel grid, the row is drawn with other pixels",
  ).toEqual({ on_whole_pixels: true, ...reference.page_css });
  const differences = differencesFromReference(reading, folder);
  for (const shot of SHOTS) {
    const { pixels, within, first } = differences[shot];
    const where = within ? `, in columns ${within.x0} to ${within.x1 - 1} and rows ${within.y0} to ${within.y1 - 1} of the row` : "";
    expect(
      pixels,
      `the row of 4700.00 ${TOLD[shot]} is not the reference screenshot: ${pixels} of ${ROW.width * ROW.height} pixels differ${where} (${first})`,
    ).toBe(0);
  }
}

/** A reading of a page at rest: a screenshot of a page that moves says nothing of the moments beside it. */
function expectAtRest(reading: RowReading): void {
  expect(
    reading.unsettled,
    "the page was not at rest while the row was read: a screenshot is of one moment and says nothing of the others, so nothing is accepted",
  ).toEqual([]);
}

/** Each screenshot of the row against its reference, whatever the renderer: what a control asks. */
export function differencesFromReference(reading: RowReading, folder = FOLDER): Record<Shot, Difference> {
  const reference = record(folder);
  const [shown, hidden] = SHOTS.map((shot) => referencePng(reference, shot, folder));
  expect(
    difference(shown, hidden).pixels,
    "the two reference screenshots show the same row: the console's marks are in both or in neither, and one of the two is not what its name says",
  ).toBeGreaterThan(0);
  return { marks_shown: difference(reading.marks_shown, shown), marks_hidden: difference(reading.marks_hidden, hidden) };
}

/** A reference screenshot, opened under this check's name for it and read only where it is the file its record names. */
function referencePng(reference: Reference, shot: Shot, folder: string): Buffer {
  const png = fs.readFileSync(path.join(folder, REFERENCE_FILES[shot]));
  expect(
    createHash("sha256").update(png).digest("hex"),
    `the reference screenshot ${REFERENCE_FILES[shot]} is not the file its record names`,
  ).toBe(reference.images[shot].sha256);
  return png;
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

// the colour of the mark added for a repaint: the brand's navy
const PROBE = [12, 74, 110, 255];

/**
 * The row is drawn the same after a repaint. A mark of the console's is added to the page, the
 * mark is removed and the row is read again: the page is then what it was, and must be the
 * reference again in every pixel, at each of the places of ``REPAINTS``. Returns how many
 * repaints were checked.
 *
 * A mark that is not painted repaints nothing. So with the mark on the page the row is screenshot
 * once, as painted, and must be the reference with exactly the mark's rectangle in the mark's
 * colour: the mark was drawn, where it was put, and nothing else of the row changed.
 *
 * A browser smooths a curve differently when it repaints a part of a page than when it paints
 * the page first: with rounded frames around the marks, two pixels of one corner came out
 * otherwise after 31 of these 32 repaints (2026-12-06). So everything the console draws on the
 * row has straight edges, and this check fails the day it does not.
 */
export async function expectSameAfterRepaints(page: Page, viewer: Locator, folder = FOLDER): Promise<number> {
  const first = await readDisplayedPage(page, viewer);
  expectAuthenticRow(first, folder);
  const frame = viewer.getByTestId("viewer-image");
  const reference = decodePng(referencePng(record(folder), "marks_shown", folder));
  const changed: string[] = [];
  for (const [left, top, width, height] of REPAINTS) {
    await frame.evaluate(
      (element, place) => {
        const mark = element.querySelector('[data-testid="viewer-mark"]')!.cloneNode() as HTMLElement;
        mark.id = "repaint";
        for (const [property, value] of Object.entries({ ...place, outline: "0", "border-radius": "0" })) {
          mark.style.setProperty(property, value, "important");
        }
        element.append(mark);
      },
      { left: left + "px", top: top + "px", width: width + "px", height: height + "px", background: `rgb(${PROBE.slice(0, 3).join(", ")})` },
    );
    const marked = { ...reference, data: Buffer.from(reference.data) };
    for (let y = top - ROW.y; y < top - ROW.y + height; y++) {
      for (let x = left - ROW.x; x < left - ROW.x + width; x++) marked.data.set(PROBE, 4 * (y * marked.width + x));
    }
    const withTheMark = await page.screenshot(asPainted(rowClip(first.page)));
    await frame.evaluate((element) => element.querySelector("#repaint")!.remove());
    const painted = compare(decodePng(withTheMark), marked, "the reference's with the mark");
    expect(
      painted.pixels,
      `the mark added at (${left}, ${top}) for a repaint is not painted as it was added, so nothing was repainted and the check would say nothing: ` +
        `${painted.pixels} pixels of the row are not the reference with that mark (${painted.first})`,
    ).toBe(0);
    const reading = await readDisplayedPage(page, viewer);
    for (const [shot, found] of Object.entries(differencesFromReference(reading, folder))) {
      if (found.pixels) changed.push(`after the mark at (${left}, ${top}): ${found.pixels} pixels ${TOLD[shot as Shot]}, ${found.first}`);
    }
    changed.push(...reading.unsettled.map((what) => `after the mark at (${left}, ${top}): ${what}`));
  }
  expect(changed, `the page as it was is not the reference after ${changed.length} repaints of ${REPAINTS.length}`).toEqual([]);
  return REPAINTS.length;
}

/**
 * The record of the reference screenshots, read only where it is of this check: of the pinned
 * original, of the row this check cuts out, and naming the two files by their own names with two
 * hashes. A record that names one screenshot for both would hold a row without marks for one with
 * them; one of another original or another row is of another check.
 */
function record(folder: string): Reference {
  const file = path.join(folder, RECORD);
  expect(fs.existsSync(file), `no reference screenshots are recorded (reference/${RECORD}): nothing is accepted without them`).toBe(true);
  const read = JSON.parse(fs.readFileSync(file, "utf8"));
  const hashes = SHOTS.map((shot) => String(read.images?.[shot]?.sha256));
  expect(
    {
      source_sha256: read.source_sha256,
      row_css: read.row_css,
      screenshots: Object.keys(read.images ?? {}).sort(),
      files: SHOTS.map((shot) => read.images?.[shot]?.file),
      two_hashes: hashes.every((hash) => /^[0-9a-f]{64}$/.test(hash)) && new Set(hashes).size === SHOTS.length,
    },
    `the record of the reference screenshots (${RECORD}) is not of this check: another original, another row, or other files than the two this check compares. Nothing is accepted on it`,
  ).toEqual({ source_sha256: AMENDMENT_SHA256, row_css: ROW, screenshots: [...SHOTS].sort(), files: SHOTS.map((shot) => REFERENCE_FILES[shot]), two_hashes: true });
  return read;
}

/**
 * What the reading shows, written to ``folder`` as candidates for the references: the two
 * screenshots and their record. Candidates become references when the curator has compared them
 * with page 25 of the pinned original and commits them (reference/README.md). Nothing is written
 * over a file: references are replaced by a person who removes the old ones first. A reading of
 * a page that was not at rest is no candidate.
 */
export function saveCandidates(reading: RowReading, folder: string): void {
  expectAtRest(reading);
  fs.mkdirSync(folder, { recursive: true });
  const write = (name: string, content: Buffer | string) => fs.writeFileSync(path.join(folder, name), content, { flag: "wx" });
  const images = Object.fromEntries(
    SHOTS.map((shot) => {
      const file = REFERENCE_FILES[shot];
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
export function difference(displayed: Buffer, reference: Buffer, other = "the reference's"): Difference {
  return compare(decodePng(displayed), decodePng(reference), other);
}

/** Two pictures, pixel for pixel; ``other`` names the second of them for a person. */
function compare(a: Picture, b: Picture, other: string): Difference {
  if (a.width !== b.width || a.height !== b.height) {
    const first = `${a.width} x ${a.height} pixels against ${other} ${b.width} x ${b.height}`;
    return { pixels: Math.max(a.width * a.height, b.width * b.height), within: null, first };
  }
  const colour = (picture: Picture, i: number) => `rgba(${[...picture.data.subarray(4 * i, 4 * i + 4)].join(", ")})`;
  const within = { x0: a.width, y0: a.height, x1: 0, y1: 0 };
  let pixels = 0;
  let first = "none";
  for (let i = 0; i < a.width * a.height; i++) {
    if (a.data.compare(b.data, 4 * i, 4 * i + 4, 4 * i, 4 * i + 4) === 0) continue;
    const [x, y] = [i % a.width, Math.floor(i / a.width)];
    if (!pixels) first = `the first in column ${x}, row ${y}: ${colour(a, i)} against ${other} ${colour(b, i)}`;
    pixels += 1;
    [within.x0, within.y0, within.x1, within.y1] = [Math.min(within.x0, x), Math.min(within.y0, y), Math.max(within.x1, x + 1), Math.max(within.y1, y + 1)];
  }
  return { pixels, within: pixels ? within : null, first };
}

const CRC = Array.from({ length: 256 }, (_, n) => {
  let c = n;
  for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
  return c >>> 0;
});
function crc32(bytes: Buffer): number {
  let c = 0xffffffff;
  for (const byte of bytes) c = CRC[(c ^ byte) & 255] ^ (c >>> 8);
  return (c ^ 0xffffffff) >>> 0;
}

/**
 * A PNG of 8 bits a channel, RGB or RGBA, not interlaced (what a screenshot and pdftoppm write),
 * read whole or not at all. A file may say beside its pixels how they are to be shown: which
 * colour is transparent (tRNS), which gamma or colour profile applies (gAMA, iCCP, sRGB). A
 * viewer follows that and this reading would not, so the two would see two pictures in one file.
 * Every part but the header, the pixels, the pixel density (pHYs, which pdftoppm writes) and the
 * end is therefore refused, and so is a file that is damaged, breaks off or goes on after its
 * end. A part that is read is read only as PNG has it: a picture of at least one pixel, the pixel
 * density once, of nine bytes, in one of PNG's two units and before the pixels, an end that holds
 * nothing, and packed pixels that end where their parts end. The pixel density is read only where
 * it is one density for both directions, which changes no pixel and no proportion: two that
 * differ name pixels that are not square, and a viewer that follows them shows another picture.
 */
export function decodePng(png: Buffer): Picture {
  const refuse = (why: string): never => {
    throw new Error(`a PNG ${why}: not read`);
  };
  if (png.subarray(0, 8).toString("hex") !== "89504e470d0a1a0a") refuse("that does not begin as one");
  let width = 0;
  let height = 0;
  let channels = 0;
  const packed: Buffer[] = [];
  const parts: string[] = [];
  for (let at = 8; at < png.length; ) {
    if (parts[parts.length - 1] === "IEND") refuse("with bytes after its end");
    if (at + 12 > png.length || at + 12 + png.readUInt32BE(at) > png.length) refuse("that breaks off");
    const length = png.readUInt32BE(at);
    const type = png.toString("latin1", at + 4, at + 8);
    const body = png.subarray(at + 8, at + 8 + length);
    if (crc32(png.subarray(at + 4, at + 8 + length)) !== png.readUInt32BE(at + 8 + length)) refuse(`with a damaged part (${type})`);
    if ((type === "IHDR") !== (parts.length === 0)) refuse("that does not begin with its one header");
    if (type === "IHDR") {
      if (length !== 13) refuse("with a header of another length");
      [width, height] = [body.readUInt32BE(0), body.readUInt32BE(4)];
      if (!width || !height) refuse("of no size");
      const [depth, kind, packing, filtering, interlaced] = [body[8], body[9], body[10], body[11], body[12]];
      if (depth !== 8 || (kind !== 2 && kind !== 6) || packing || filtering || interlaced) refuse("of another kind than 8-bit RGB or RGBA");
      channels = kind === 6 ? 4 : 3;
    } else if (type === "IDAT") {
      packed.push(body);
    } else if (type === "pHYs") {
      // so the parts of the pixels follow one another: nothing else may stand after the first
      if (packed.length) refuse("that states its pixel density after its pixels");
      if (parts.includes("pHYs")) refuse("that states its pixel density twice");
      if (length !== 9 || body[8] > 1) refuse("whose pixel density is not written as PNG writes it");
      if (body.readUInt32BE(0) !== body.readUInt32BE(4)) refuse("whose pixels are not square");
    } else if (type === "IEND") {
      if (length) refuse("whose end holds bytes");
    } else {
      refuse(`with a part that is not read (${type}): it may say how the pixels are to be shown`);
    }
    parts.push(type);
    at += 12 + length;
  }
  if (parts[parts.length - 1] !== "IEND") refuse("without its end");
  // unpacking stops where the packed stream ends, and says how many bytes it took: all of them
  const stream = Buffer.concat(packed);
  const { buffer: raw, engine } = zlib.inflateSync(stream, { info: true }) as unknown as { buffer: Buffer; engine: { bytesWritten: number } };
  if (engine.bytesWritten !== stream.length) refuse("with bytes after its packed pixels");
  const stride = width * channels;
  if (!channels || raw.length !== height * (stride + 1)) refuse("whose pixels are not all there");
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
