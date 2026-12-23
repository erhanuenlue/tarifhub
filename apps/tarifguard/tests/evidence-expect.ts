import { readdirSync, readFileSync } from "node:fs";
import path from "node:path";

/**
 * What a reader must see of a recorded evidence answer (tests/fixtures/evidence), derived from the
 * fixture alone and never from the rendered page: the cards in the server's order (the answer's own
 * notices first, then each position block, the pair block last), the texts each card must carry,
 * and every source button with the original and place it opens. The unit test (tests/unit/
 * evidence-answer.test.tsx) and the browser test (e2e/evidence-answer.spec.ts) compare the view
 * with this, so a card that goes missing or a source that opens another page fails both.
 */

export const EVIDENCE_DIR = path.join(__dirname, "fixtures", "evidence");

/** The recorded answers by file name (without .json): [revision 1, revision 2]. */
export function evidenceFixtures(): Record<string, RecordedAnswer[]> {
  return Object.fromEntries(
    readdirSync(EVIDENCE_DIR)
      .filter((name) => name.endsWith(".json"))
      .sort()
      .map((name) => [name.slice(0, -5), JSON.parse(readFileSync(path.join(EVIDENCE_DIR, name), "utf8"))]),
  );
}

/* The fixture as JSON, read loosely on purpose: this helper must not trust the schema under test. */
type Json = Record<string, unknown>;
export interface RecordedAnswer extends Json {
  answer_id: string;
  revision: number;
  notices: Json[];
  positions: { position: string; current: boolean; elements: Json[]; check: Json | null }[];
  pair: { positions: string[]; elements: Json[]; check: Json | null } | null;
  search: { state: string; runs: { positions: string[]; ranks: { rank: number; passage_id: string }[] }[] };
}

export interface ExpectedSource {
  kind: string;
  edition: string;
  mode: string;
  sha: string;
  page: string | null;
  cells: string | null;
  /** what the button says of its place: "S. 25", or the cell references */
  place: string;
  /** the texts the original is searched for and which printing of them is marked: two sources on
   *  the same page of the same document differ in these alone */
  find: string[];
  occurrence: number | null;
}

export interface ExpectedCard {
  block: string;
  kind: string;
  texts: string[];
  sources: ExpectedSource[];
}

function source(s: Json): ExpectedSource {
  const cells = s.mode === "cells" ? (s.cells as string[]) : null;
  return {
    kind: String(s.kind),
    edition: String(s.edition),
    mode: String(s.mode),
    sha: String(s.document_sha256),
    page: s.mode === "cells" ? null : String(s.page),
    cells: cells ? cells.join(" ") : null,
    place: cells ? cells.join(", ") : "S. " + String(s.page),
    find: (s.find as string[]).map(String),
    occurrence: s.occurrence === null || s.occurrence === undefined ? null : Number(s.occurrence),
  };
}

function card(block: string, e: Json): ExpectedCard {
  const sources = ((e.sources as Json[] | undefined) ?? []).map(source);
  switch (e.kind) {
    case "value":
      return {
        block,
        kind: "value",
        texts: [
          `${e.from_value} ${e.unit}`,
          `${e.to_value} ${e.unit}`,
          String(e.state),
          ...(e.difference !== null ? [`${e.difference} ${e.unit}`] : []),
          ...(e.difference_label !== null ? [String(e.difference_label)] : []),
          // each frozen record the value comes from: its version chip and its truncated hash chip
          ...(e.frozen as Json[]).flatMap((f) => ["v" + String(f.version), String(f.record_hash).slice(0, 12) + "…"]),
        ],
        sources,
      };
    case "text": {
      // the computed difference: each changed run as «before» → «after», or its fixed statement
      const d = e.difference as { runs: { before: string; after: string }[]; text: string | null; label: string };
      return {
        block,
        kind: "text",
        texts: [
          ...[e.column, e.from_cell, e.to_cell, e.from_text, e.to_text, e.label].map(String),
          ...d.runs.map((r) => `«${r.before}» → «${r.after}»`),
          ...(d.text !== null ? [d.text] : []),
          d.label,
        ],
        sources,
      };
    }
    case "commentary": {
      const bridges = e.bridges as Json[];
      return {
        block,
        kind: "commentary",
        texts: [
          String(e.role_heading),
          String(e.text),
          ...bridges.flatMap((b) => [String(b.label), ...(b.text !== null ? [String(b.text)] : [])]),
          "Unter den ersten zehn Suchtreffern: " + String(e.found),
          ...(String(e.text).includes("•") ? [LIST_LINE] : []),
        ],
        // the bridges stand under the sentence, each with its own sources, then the sentence's
        sources: [...bridges.flatMap((b) => (b.sources as Json[]).map(source)), ...sources],
      };
    }
    case "notice":
      return {
        block,
        kind: "notice",
        texts: [e.text, e.position, e.column, e.reference, e.check_text]
          .filter((t) => t !== null && t !== undefined)
          .map(String),
        sources: [],
      };
    default:
      throw new Error("an element of no known kind: " + String(e.kind));
  }
}

/* The fixed lines and the labels of the check's counts, copied here and not imported: the test must
 * not take them from the module under test (tools/commentary_rag/test_evidence_answer.py compares both
 * lists of labels). */
export const LIST_LINE = "Ganze Aufzählung des Kommentars: Nicht jeder Punkt muss die gefragte Position betreffen.";
export const SCOPE_LINE =
  "Das sagt nicht, ob die Antwort inhaltlich vollständig ist. Der Bogen umfasst nicht den ganzen Kommentar, und ein Satz, der nicht im Bogen steht, ist hier nicht mitgezählt. Massgebend ist das Original des BAG.";
const COUNT_LABELS: [string, string][] = [
  ["found", "Sätze im Freigabebogen"],
  ["shown", "gezeigt"],
  ["not_shown", "gelesen und nicht gezeigt"],
  ["void", "freigegeben, passt nicht mehr zu den Quellen"],
  ["undecided", "noch nicht entschieden"],
  ["no_link", "nicht vorlegbar: keine sichtbare Verbindung zur Position"],
  ["page_check", "nicht vorlegbar: Seitenprüfung fehlgeschlagen"],
  ["cut", "nicht vorlegbar: Satzgrenze oder Stelle nicht sicher"],
];

/** The state of a block's check, last in its block: its heading, its fixed text, the number of
 * sentences on the sheet and every other count that is not zero, each with its label, and with the
 * counts the line that this does not say whether the answer is complete. */
function checkCard(block: string, check: Json): ExpectedCard {
  const counts = check.counts as Record<string, number> | null;
  return {
    block,
    kind: "check",
    texts: [
      "Stand des Freigabebogens",
      String(check.text),
      ...(counts
        ? [
            ...COUNT_LABELS.filter(([k]) => k === "found" || counts[k] > 0).map(
              // one sentence is named in the singular; every other number keeps its label
              ([k, label]) => (k === "found" && counts[k] === 1 ? "1 Satz im Freigabebogen" : `${counts[k]} ${label}`),
            ),
            SCOPE_LINE,
          ]
        : []),
    ],
    sources: [],
  };
}

/** Every card of an answer, in the order the reader sees them. */
export function expectedCards(answer: RecordedAnswer): ExpectedCard[] {
  return [
    ...answer.notices.map((n) => card("answer", n)),
    ...answer.positions.flatMap((b) => [
      ...b.elements.map((e) => card(b.position, e)),
      ...(b.check ? [checkCard(b.position, b.check)] : []),
    ]),
    ...(answer.pair
      ? [
          ...answer.pair.elements.map((e) => card("pair", e)),
          ...(answer.pair.check ? [checkCard("pair", answer.pair.check)] : []),
        ]
      : []),
  ];
}

/** The approval IDs of an answer's commentary cards, in order. */
export function expectedApprovals(answer: RecordedAnswer): string[] {
  return expectedElements(answer)
    .filter((e) => e.kind === "commentary")
    .map((e) => String(e.approval));
}

function expectedElements(answer: RecordedAnswer): Json[] {
  return [...answer.positions.flatMap((b) => b.elements), ...(answer.pair?.elements ?? [])];
}

/** What the view shows of one card, read from the page (both tests read it the same way). */
export interface ShownCard {
  block: string;
  kind: string;
  text: string;
  sources: ExpectedSource[];
}

/** The difference between what is shown and what the fixture says must be shown; [] when none. */
export function mismatches(shown: ShownCard[], expected: ExpectedCard[]): string[] {
  const out: string[] = [];
  if (shown.length !== expected.length) out.push(`${shown.length} cards shown, ${expected.length} expected`);
  expected.forEach((want, i) => {
    const got = shown[i];
    if (!got) return;
    if (got.block !== want.block || got.kind !== want.kind) {
      out.push(`card ${i}: ${got.block}/${got.kind} shown, ${want.block}/${want.kind} expected`);
    }
    for (const text of want.texts) if (!got.text.includes(text)) out.push(`card ${i}: «${text.slice(0, 60)}» missing`);
    for (const line of [LIST_LINE, SCOPE_LINE]) {
      if (got.text.includes(line) && !want.texts.includes(line)) out.push(`card ${i}: «${line.slice(0, 60)}» not expected`);
    }
    if (JSON.stringify(got.sources) !== JSON.stringify(want.sources)) {
      out.push(`card ${i}: sources ${JSON.stringify(got.sources)} shown, ${JSON.stringify(want.sources)} expected`);
    }
  });
  return out;
}

/** Reads the shown cards from a DOM root (in the browser through evaluate, in jsdom directly). */
export function readCards(root: ParentNode): ShownCard[] {
  return Array.from(root.querySelectorAll<HTMLElement>('[data-testid="card"]')).map((el) => ({
    block: el.closest('[data-testid="block"]')?.getAttribute("data-block") ?? "answer",
    kind: el.getAttribute("data-kind") ?? "",
    text: el.textContent ?? "",
    sources: Array.from(el.querySelectorAll<HTMLElement>('[data-testid="source"]')).map((b) => {
      const text = b.textContent ?? "";
      const cells = b.getAttribute("data-cells");
      const page = b.getAttribute("data-page");
      return {
        kind: b.getAttribute("data-kind") ?? "",
        edition: b.getAttribute("data-edition") ?? "",
        mode: b.getAttribute("data-mode") ?? "",
        sha: b.getAttribute("data-sha") ?? "",
        page,
        cells,
        // the place the button names, as its text says it
        place: cells ? (text.match(/Zellen? (.+)$/)?.[1] ?? "") : (text.match(/(S\. \d+)$/)?.[1] ?? ""),
        find: JSON.parse(b.getAttribute("data-find") ?? "null") as string[],
        occurrence: b.getAttribute("data-occurrence") === null ? null : Number(b.getAttribute("data-occurrence")),
      };
    }),
  }));
}
