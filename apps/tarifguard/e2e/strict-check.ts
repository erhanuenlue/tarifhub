import { expect, type Locator, type Page } from "@playwright/test";

import type { AgentRunResponse, Anchor, Evidence, PositionView } from "@/lib/analyst";

/**
 * The strict evidence check (S of the pair B ticket), beside the demo gate (demo-gate.ts, which
 * stays as it is and keeps running). The demo gate asks whether each released statement's place
 * opens and is marked; this check asks whether everything the console shows is the run record's
 * own, field by field, and whether the viewer marks exactly what the API marks for the record's
 * place:
 *
 * - every visible statement: the statements the console renders are the gate's released set in
 *   the record; each one's text and its ordered citation IDs are the record's; for each citation
 *   the passage the browser was given has the record's edition, section, page, document SHA-256
 *   and text; opened, the viewer asks for the record's document, page and whole text at the
 *   occurrence the console should ask for (none: the first), and draws exactly the boxes the API's
 *   own view of that place holds; each amendment anchor likewise against the record's anchor;
 * - every deterministic place of the pair: the official line's amendment row, and for each position
 *   whose brief says the question's evidence shows it (QuestionEvidence.tsx: a pair, a published
 *   text, no tax-point step), its remarks with their editions, its amendment row, its commentary
 *   sentences and its in-force line, against the stored brief as the API serves it and against the
 *   run record's own passage of each commentary sentence and of the position's validity: passage,
 *   edition, section with its heading, page, SHA-256, text, the occurrence the brief counted, the
 *   edition, page and section each line names, and the boxes the API marks there.
 *
 * `shownHonestly` then holds pair B's places against the lines its documents print (PRINTED_B).
 *
 * The record is the API's run record as written (analyst_api.runs_dir); the reference briefs and
 * page views come from `Reference`: offline the fixture's captures of the real API, LIVE the API
 * itself, never through the browser's own requests.
 */

export type RecordPassage = {
  passage_id: string;
  edition: string;
  page: number;
  section: string | null;
  section_title: string | null;
  document_sha256: string | null;
  text: string;
};

/** What the strict check reads of an API run record. */
export type RunRecord = {
  run_id: string;
  answer: { claims: { text: string; citations: string[] }[] };
  passages: RecordPassage[];
  evidence?: { validity?: { position: string; passage_id: string; way: string }[] };
  gate: { statements: { where: string; index: number; released: boolean }[] };
  shown: { answer: { claims: { index: number; name: string; text: string; citations: string[]; anchors: Anchor[] }[] } };
};

export type Box = { x0: number; y0: number; x1: number; y1: number };
export type PageView = { sha256: string; page: number; height: number; found: boolean; boxes: Box[] };
export type Place = { sha: string; page: number; mode: string; find: string[]; occurrence: number | null };

/** The API's own briefs and page views, read apart from the browser. */
export type Reference = {
  brief(code: string): Promise<PositionView>;
  view(place: Place): Promise<PageView>;
};

/** One place as the strict check verified it. */
export type Strict = {
  what: string;
  passage_id: string | null;
  edition: string | null;
  section: string | null;
  sha256: string;
  page: number;
  mode: string;
  occurrence: number | null;
  /** the top of each marked line, in points of the page */
  lines: number[];
};

const plain = (text: string | null | undefined) => (text ?? "").replace(/\s+/g, " ").trim();
const lines = (boxes: Box[], height: number) =>
  [...new Set(boxes.map((b) => Math.round(b.y0 * height * 10) / 10))].sort((a, b) => a - b);
/** Boxes as the viewer draws them (left, top, width, height of the page); equal within 1e-6. */
const drawnAs = (boxes: Box[]) => boxes.map((b) => [b.x0, b.y0, b.x1 - b.x0, b.y1 - b.y0]);
const same = (a: number[][], b: number[][]) => a.length === b.length && a.every((x, i) => x.every((v, j) => Math.abs(v - b[i][j]) < 1e-6));
const MONTHS = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"];
/** An edition as the console names it («1. Juli 2026»), written here apart from the console's own code. */
const german = (iso: string) => {
  const [y, m, d] = iso.split("-").map(Number);
  return `${d}. ${MONTHS[m - 1]} ${y}`;
};
/** The visible text of a place line without its button: what the line says the place is. */
const label = async (line: Locator) => plain(await line.locator(":scope > span").first().innerText());

/** Opens one place through its button: the viewer must ask for `expected` and draw the API's boxes of it. */
async function opened(page: Page, button: Locator, what: string, expected: Place, reference: Reference): Promise<number[]> {
  const path = `/api/analyst/sources/${expected.sha}/pages/${expected.page}`;
  const viewed = page.waitForResponse((r) => /\/api\/analyst\/sources\/[^/]+\/pages\/\d+$/.test(new URL(r.url()).pathname));
  await button.click();
  const response = await viewed;
  expect(new URL(response.url()).pathname, `${what}: the viewer opened another document or page`).toBe(path);
  const asked = new URL(response.url()).searchParams;
  expect(asked.get("mode"), `${what}: the viewer asked another mode`).toBe(expected.mode);
  expect(asked.getAll("find").map(plain), `${what}: the viewer asked for other words than the record's`).toEqual(expected.find.map(plain));
  expect(asked.get("occurrence"), `${what}: the viewer asked for another occurrence`).toBe(
    expected.occurrence === null ? null : String(expected.occurrence),
  );
  const own = await reference.view(expected);
  expect(own.found && own.boxes.length > 0, `${what}: the API marks nothing at the record's place`).toBe(true);
  const viewer = page.getByTestId("viewer");
  await expect(viewer.getByTestId("viewer-page")).toHaveText(new RegExp(`^Seite ${expected.page} von \\d+$`));
  await expect(viewer.getByTestId("viewer-not-found")).toHaveCount(0);
  await expect(viewer.getByTestId("viewer-mark").first()).toBeVisible();
  const drawn: number[][] = await viewer.getByTestId("viewer-mark").evaluateAll((all) =>
    all.map((m) => {
      const s = (m as HTMLElement).style;
      return [s.left, s.top, s.width, s.height].map((v) => parseFloat(v) / 100);
    }),
  );
  const at = (boxes: number[][]) => [...new Set(boxes.map((b) => Math.round(b[1] * own.height * 10) / 10))].sort((a, b) => a - b);
  expect(
    same(drawn, drawnAs(own.boxes)),
    `${what}: the viewer marks other boxes than the API marks at the record's place (lines ${at(drawn).join(", ")}, the API's ${lines(own.boxes, own.height).join(", ")})`,
  ).toBe(true);
  await viewer.getByRole("button", { name: "Schliessen" }).click();
  await expect(viewer).toHaveCount(0);
  return lines(own.boxes, own.height);
}

const anchorPlace = (a: Anchor): Place => ({
  sha: a.document_sha256,
  page: a.page ?? 0,
  mode: a.mode,
  find: a.find,
  occurrence: a.mode === "text" ? (a.occurrence ?? null) : null,
});

/** The visible statements of `run` (the API answered `body`) against the API's run `record`. */
export async function strictStatements(page: Page, run: Locator, body: AgentRunResponse, record: RunRecord, reference: Reference): Promise<Strict[]> {
  const released = record.gate.statements.filter((s) => s.where === "claims" && s.released).map((s) => s.index).sort((a, b) => a - b);
  const shown = new Map(record.shown.answer.claims.map((c) => [c.index, c]));
  expect([...shown.keys()].sort((a, b) => a - b), "the record shows another set than its gate released").toEqual(released);
  expect((body.answer?.claims ?? []).map((c) => c.index).sort((a, b) => a - b), "the browser was given another set").toEqual(released);
  const rendered = await run.getByTestId("agent-claim").evaluateAll((items) => items.map((li) => Number(li.getAttribute("value")) - 1));
  expect(rendered.sort((a, b) => a - b), "the console renders another set").toEqual(released);

  const given = new Map(body.passages.map((p) => [p.passage_id, p]));
  const cut = new Map(record.passages.map((p) => [p.passage_id, p]));
  const out: Strict[] = [];
  for (const index of released) {
    const own = shown.get(index)!;
    const name = own.name;
    const item = run.locator(`[data-testid="agent-claim"][value="${index + 1}"]`);
    // its words: the model's answer in the record, as the record shows it and the console renders it
    expect(plain(own.text), `${name}: the record shows other words than its answer`).toBe(plain(record.answer.claims[index]?.text));
    expect(plain(await item.getByTestId("agent-claim-text").innerText()), `${name}: the console shows another text`).toBe(plain(own.text));
    // its citations, in order
    const titles = await item.getByTestId("agent-citation").evaluateAll((all) => all.map((b) => b.getAttribute("title")));
    expect(titles, `${name}: the console shows other citations than the record`).toEqual(own.citations);
    for (const [k, pid] of own.citations.entries()) {
      const was = cut.get(pid);
      const got = given.get(pid);
      expect(was, `${name}: ${pid} is not in the run's record`).toBeTruthy();
      expect(got, `${name}: ${pid} was not given to the browser`).toBeTruthy();
      if (!was || !got) continue;
      expect(pid.startsWith(was.edition + "/p" + was.page + "/s" + was.section + "/"), `${name}: ${pid} names another place than its record`).toBe(true);
      const fields = (p: { edition: string; section: string | null; page: number; document_sha256: string | null; text: string }) => ({
        edition: p.edition,
        section: p.section,
        page: p.page,
        document_sha256: p.document_sha256,
        text: plain(p.text),
      });
      expect(fields(got), `${name}: ${pid}: the browser was given another edition, section, page, document or text than the record holds`).toEqual(fields(was));
      const place = { sha: was.document_sha256 ?? "", page: was.page, mode: "text", find: [was.text], occurrence: null };
      const marked = await opened(page, item.getByTestId("agent-citation").nth(k), `${name}: ${pid}`, place, reference);
      out.push({ what: `${name}: ${pid}`, passage_id: pid, edition: was.edition, section: was.section, sha256: place.sha, page: place.page, mode: "text", occurrence: null, lines: marked });
    }
    const amendments = item.getByTestId("agent-amendment");
    await expect(amendments, `${name}: the console shows other amendment places than the record`).toHaveCount(own.anchors.length);
    for (const [k, anchor] of own.anchors.entries()) {
      const place = anchorPlace(anchor);
      const marked = await opened(page, amendments.nth(k), `${name}: amendment p. ${anchor.page}`, place, reference);
      out.push({ what: `${name}: amendment`, passage_id: null, edition: anchor.edition, section: null, sha256: place.sha, page: place.page, mode: place.mode, occurrence: place.occurrence, lines: marked });
    }
  }
  return out;
}

/** The anchor of a brief's quote, matched as the console matches it (PositionCard, QuestionEvidence). */
function quoteAnchor(brief: PositionView, claim: string, e: Evidence): Anchor | undefined {
  return brief.anchors.find(
    (a) =>
      a.position === brief.item.bag_code &&
      a.claim === claim &&
      a.edition === e.edition &&
      a.page === e.page &&
      a.text === e.text &&
      (a.occurrence ?? 0) === (e.occurrence ?? 0),
  );
}

/** The deterministic places of `codes` beside the answer `run`, against the API's briefs and the run `record`. */
export async function strictPlaces(page: Page, run: Locator, codes: string[], record: RunRecord, reference: Reference): Promise<Strict[]> {
  const out: Strict[] = [];
  const cut = new Map(record.passages.map((p) => [p.passage_id, p]));
  for (const code of codes) {
    const brief = await reference.brief(code);
    const amendment = brief.anchors.find((a) => a.position === code && a.claim === "official_amendment" && a.status === "confirmed" && a.mode === "row");
    const line = run.getByTestId("official-line-" + code);
    if (amendment && (await line.getByRole("button").count())) {
      const marked = await opened(page, line.getByRole("button"), `${code}: official line`, anchorPlace(amendment), reference);
      out.push({ what: `${code}: official line`, passage_id: null, edition: amendment.edition, section: null, sha256: amendment.document_sha256, page: amendment.page ?? 0, mode: "row", occurrence: null, lines: marked });
    }
    // the question's evidence shows a position of a pair whose change is a published text and no
    // tax-point step, as its brief holds it: expected from the brief, not from what the page shows
    const own = page.getByTestId("question-evidence-" + code);
    const expected = codes.length > 1 && brief.item.text_changes.length > 0 && !brief.item.changes.some((c) => c.field === "tax_points");
    await expect(own, `${code}: the question's evidence ${expected ? "lacks" : "shows"} this position`).toHaveCount(expected ? 1 : 0);
    if (!expected) continue;
    expect(amendment, `${code}: the question's evidence shows a position whose brief confirms no amendment row`).toBeTruthy();
    if (!amendment) continue;
    for (const [i, change] of brief.item.text_changes.entries()) {
      expect(plain(await own.getByTestId("remark-before").nth(i).innerText()), `${code}: another remark before`).toBe(
        plain(`vorher (Fassung ${german(brief.from_edition)}): ${change.from_text ?? "–"}`),
      );
      expect(plain(await own.getByTestId("remark-after").nth(i).innerText()), `${code}: another remark after`).toBe(
        plain(`nachher (Fassung ${german(brief.to_edition)}): ${change.to_text ?? "–"}`),
      );
      const version = /^Gemäss Referenzdokument\s+"[^"]+",\s+gültig ab (\d{2}\.\d{2}\.\d{4}),/.exec(change.to_text ?? "");
      if (version)
        expect(plain(await own.getByTestId("remark-date").nth(i).innerText()), `${code}: the remark's date is not named as the document's version`).toBe(
          `«gültig ab ${version[1]}» in der Bemerkung: Version des Referenzdokuments, nicht der Beginn der Gültigkeit der Position`,
        );
      expect(await label(own.getByTestId("remark-place").nth(i)), `${code}: the amendment row names another edition or page`).toBe(
        `Zeile der Position im Änderungsdokument zur Fassung ${german(amendment.edition)}, S. ${amendment.page}, im Code geprüft`,
      );
    }
    const row = await opened(page, own.getByTestId("open-official_amendment-" + amendment.edition + "-p" + amendment.page), `${code}: amendment row`, anchorPlace(amendment), reference);
    out.push({ what: `${code}: amendment row`, passage_id: null, edition: amendment.edition, section: null, sha256: amendment.document_sha256, page: amendment.page ?? 0, mode: "row", occurrence: null, lines: row });
    const texts = await own.getByTestId("commentary-text").allInnerTexts();
    expect(texts.map(plain), `${code}: other commentary sentences than its brief's`).toEqual(brief.item.commentary.map((e) => plain(e.text)));
    for (const [i, e] of brief.item.commentary.entries()) {
      const anchor = quoteAnchor(brief, "commentary", e);
      expect(anchor, `${code}: commentary ${e.passage_id} has no place in its brief`).toBeTruthy();
      if (!anchor) continue;
      const what = `${code}: commentary ${e.passage_id} (${e.part})`;
      expect(await label(own.getByTestId("commentary-place").nth(i)), `${what}: the console names another edition, page, section or passage`).toBe(
        `Kommentar zur Fassung ${german(e.edition)}, S. ${e.page}, Abschnitt ${e.section}, Passage ${e.passage_id}`,
      );
      // the run record's own passage of it: the answer was given this passage, so both must be one place
      const was = cut.get(e.passage_id);
      expect(
        was && {
          edition: was.edition,
          section: was.section,
          page: was.page,
          document_sha256: was.document_sha256,
          holds: plain(was.text).includes(plain(e.text)),
        },
        `${what}: the brief's commentary is not the record's passage (edition, section, page, document or text)`,
      ).toEqual({ edition: e.edition, section: e.section, page: e.page, document_sha256: anchor.document_sha256, holds: true });
      const marked = await opened(page, own.getByTestId("commentary-place").nth(i).getByRole("button"), what, anchorPlace(anchor), reference);
      out.push({ what, passage_id: e.passage_id, edition: e.edition, section: e.section, sha256: anchor.document_sha256, page: e.page, mode: "text", occurrence: anchor.occurrence ?? null, lines: marked });
    }
    // the in-force line: the passage the run record names for this position's validity
    const named = (record.evidence?.validity ?? []).filter((v) => v.position === code);
    const shownLines = own.getByTestId("in-force-line");
    await expect(shownLines, `${code}: another number of in-force lines than its brief's`).toHaveCount(brief.item.in_force.length);
    for (const v of named) {
      const was = cut.get(v.passage_id);
      expect(was, `${code}: the record's validity passage ${v.passage_id} is not among its passages`).toBeTruthy();
      const i = brief.item.in_force.findIndex((e) => e.passage_id === v.passage_id);
      expect(i, `${code}: the brief's in-force sentences do not hold the record's ${v.passage_id}`).toBeGreaterThanOrEqual(0);
      if (!was || i < 0) continue;
      const e = brief.item.in_force[i];
      const fields = (p: { edition: string; section: string | null; section_title: string | null; page: number; text: string }) => ({
        edition: p.edition,
        section: p.section,
        section_title: p.section_title,
        page: p.page,
        text: plain(p.text),
      });
      expect(fields(e), `${code}: the brief's in-force sentence is not the record's ${v.passage_id}`).toEqual(fields(was));
      const shownLine = shownLines.nth(i);
      expect(plain(await shownLine.getByTestId("in-force-section").innerText()), `${code}: another section heading`).toBe(plain(`Abschnitt ${was.section} «${was.section_title}»`));
      expect(plain(await shownLine.getByTestId("in-force-text").innerText()), `${code}: another in-force sentence`).toBe(plain(was.text));
      expect(await label(shownLine.getByTestId("in-force-place")), `${code}: the in-force line names another edition, page or passage`).toBe(
        `Kommentar zur Fassung ${german(was.edition)}, S. ${was.page}, Passage ${v.passage_id}`,
      );
      const anchor = quoteAnchor(brief, "in_force", e);
      expect(anchor?.document_sha256, `${code}: the in-force place opens another document than the record's`).toBe(was.document_sha256);
      if (!anchor) continue;
      const place = { sha: was.document_sha256 ?? "", page: was.page, mode: "text", find: [was.text], occurrence: e.occurrence ?? 0 };
      const what = `${code}: in force ${v.passage_id}`;
      const marked = await opened(page, shownLine.getByRole("button"), what, place, reference);
      out.push({ what, passage_id: v.passage_id, edition: was.edition, section: was.section, sha256: place.sha, page: place.page, mode: "text", occurrence: place.occurrence, lines: marked });
    }
  }
  return out;
}

/**
 * The strict check over the answer the drawer shows (`run`) for the pair `codes`: the API answered
 * the browser `body`; `record` is the API's run record of it; `reference` reads the API's own
 * briefs and page views. Returns every place it verified; throws at the first difference.
 */
export async function checkStrict(
  page: Page,
  run: Locator,
  body: AgentRunResponse,
  record: RunRecord,
  codes: string[],
  reference: Reference,
): Promise<Strict[]> {
  expect(body.run_id, "the browser was given another run than the record's").toBe(record.run_id);
  return [...(await strictStatements(page, run, body, record, reference)), ...(await strictPlaces(page, run, codes, record, reference))];
}

/**
 * Pair B as the BAG's documents print it, read off the printed pages, never from the API: each
 * position's row in the amendment of July 2026 (1012.00 on page 5, 1745.00 on page 19), the heading
 * and the sentence of commentary 2.2 on page 3, and its in-force sentence on page 4 (2.2, the first
 * of the two equal sentences on that page). The tops of the marked lines in points of the page.
 */
export const PRINTED_B = {
  rows: { "1012.00": 5, "1745.00": 19 } as Record<string, number>,
  row: [86.8],
  heading: [667.9, 680.6],
  sentence: [701, 714.1, 727, 740, 753.2],
  in_force: [64.4],
};

/**
 * Whether the strict check's verified `places` show `code` of pair B honestly: its three layers each
 * marked where the page prints them. The strict check proves that the viewer marks what the API
 * marks; this proves that the API marks the printed place (before M it marked two lines of the
 * introduction and missed the sentence's first line, and the strict check passed).
 */
export function shownHonestly(places: Strict[], code: string): { remark: boolean; commentary: boolean; in_force: boolean } {
  const one = (what: string, want: Partial<Strict>, lines: number[]) => {
    const found = places.filter((p) => p.what === what);
    return (
      found.length === 1 &&
      Object.entries(want).every(([k, v]) => found[0][k as keyof Strict] === v) &&
      found[0].lines.length === lines.length &&
      found[0].lines.every((y, i) => Math.abs(y - lines[i]) < 0.05)
    );
  };
  const p3 = "2026-07-01/p3/s2.2/1";
  const p4 = "2026-07-01/p4/s2.2/1";
  return {
    remark: one(`${code}: amendment row`, { edition: "2026-07-01", page: PRINTED_B.rows[code], mode: "row" }, PRINTED_B.row),
    commentary:
      one(`${code}: commentary ${p3} (heading)`, { edition: "2026-07-01", section: "2.2", page: 3 }, PRINTED_B.heading) &&
      one(`${code}: commentary ${p3} (sentence)`, { edition: "2026-07-01", section: "2.2", page: 3 }, PRINTED_B.sentence),
    in_force: one(`${code}: in force ${p4}`, { edition: "2026-07-01", section: "2.2", page: 4, occurrence: 0 }, PRINTED_B.in_force),
  };
}
