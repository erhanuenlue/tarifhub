import { readdirSync, readFileSync } from "node:fs";
import path from "node:path";

/**
 * What a reader must see of a recorded evidence answer (tests/fixtures/evidence), derived from the
 * fixture alone and never from the rendered page: the cards in the order of the page (the answer's own
 * notices, the overview with the values and the statements, the pair block, each position block), the
 * texts each card must carry, which cards stand in a closed part of their block and under which heading, and every source button with the
 * original and place it opens, those in closed parts included. The unit test (tests/unit/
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
  overview: { names: { position: string; text: string; sources: Json[] }[]; statements: Json[] } | null;
  positions: { position: string; current: boolean; elements: Json[]; check: Json | null }[];
  pair: { positions: string[]; elements: Json[]; check: Json | null } | null;
  search: { state: string; runs: { positions: string[]; ranks: { rank: number; passage_id: string }[] }[] };
}

export interface ExpectedSource {
  /** the first words of the marked place, where another link beside it would read the same: «Das Labor …» */
  words: string | null;
  kind: string;
  edition: string;
  mode: string;
  sha: string;
  page: string | null;
  cells: string | null;
  /** what the button says of its place: "S. 25", "S. 5, mit Fussnote 3" of a sentence quoted with that footnote, or the cell references */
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
  /** what stands under the label of each bridge, exactly: null where the bridge has no text */
  bridges: (string | null)[];
  /** what stands in place of the quote of a commentary card: the sentence, or the line that points to it */
  quote?: string;
  sources: ExpectedSource[];
  /** the closed part of its block it stands in: the history, or one of its other headings; without it the card stands open */
  part?: string;
  /** the frozen records its official values come from, each a line of chips under its «Belege», or in sight in a stored answer */
  frozen?: string[];
  /** what stands in this order outside every closed part of the card: a statement or a sentence and what restricts it */
  sight?: string[];
}

const record = (f: Json) => `${f.edition} v${f.version} ${f.record_hash}`;

/** The links that stand side by side. Where two of them read the same (label, edition and place), each also
 * shows the first words of its own marked place, as many as tell all of them apart. The rule is stated here and
 * not imported. */
function side(list: Json[] | undefined, footnotes: (string | undefined)[] = []): ExpectedSource[] {
  const all = (list ?? []).map(source).map((s, i) => (footnotes[i] ? { ...s, place: `${s.place}, mit Fussnote ${footnotes[i]}` } : s));
  const reads = (s: ExpectedSource) => [s.kind, s.edition, s.place].join("|");
  return all.map((s) => {
    const same = all.filter((other) => reads(other) === reads(s));
    if (same.length === 1) return s;
    const places = same.map((other) => other.find.join(" ").split(/\s+/));
    const mine = s.find.join(" ").split(/\s+/);
    const longest = Math.max(...places.map((words) => words.length));
    let n = 1;
    while (n < longest && new Set(places.map((words) => words.slice(0, n).join(" "))).size < places.length) n += 1;
    return { ...s, words: `«${mine.slice(0, n).join(" ")}${mine.length > n ? " …" : ""}»` };
  });
}

function source(s: Json): ExpectedSource {
  const cells = s.mode === "cells" ? (s.cells as string[]) : null;
  return {
    words: null,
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

const eight = (text: string) => `«${text.split(" ").slice(0, 8).join(" ")} …»`;

const parts = (segments: unknown) => JSON.stringify((segments as Json[]).map((s) => [s.passage_id, s.start, s.end]));

/** Where the part «Beide Positionen» shows the sentence, the line that points there; null where it does not. Of a
 * card the sentence is the same only from the same place of the commentary (`segments`), a bridge holds its text alone. */
function inPair(text: string, pair: Json[], segments?: unknown): string | null {
  const there = pair.find(
    (e) => e.kind === "commentary" && e.text === text && (segments === undefined || parts(e.segments) === parts(segments)),
  );
  if (!there) return null;
  const closed = there.role === "vorgeschichte" ? ", in der eingeklappten Vorgeschichte" : "";
  return `Dieser Satz steht weiter oben unter «Beide Positionen»${closed}: ${eight(text)}`;
}

/** What a bridge shows under its label. A sentence of the part «Beide Positionen» stands there whole, further
 * up: in the part of a position a line points to it. Where a commentary card above it in the same block already
 * shows exactly this text, a line points there; both with the first eight words. Anything else (a sentence that
 * stands only below, or in another position's block) is shown whole. The rule is stated here and not imported. */
function bridgeText(text: string | null, above: string[], pair: Json[]): string | null {
  if (text === null) return null;
  const there = inPair(text, pair);
  if (there !== null) return there;
  return above.includes(text) ? `Dieser Satz steht weiter oben als eigener Beleg: ${eight(text)}` : text;
}

/** The approved note that stands with a sentence or a statement: its text in sight, and its places. */
const noteOf = (e: Json) => e.note as { text: string; sources: Json[] } | undefined;

/** Two lists of position numbers as sets, one line each; nothing sets one number against another. */
function setLines(sets: Record<string, string[]>): string[] {
  const line = (label: string, codes: string[]) => label + (codes.length ? codes.join(", ") : "keine");
  return ["Nicht kumulierbar mit", line("Neu", sets.added), line("Unverändert", sets.kept), line("Entfernt", sets.removed)];
}

/** Per part of a quote the number of its footnote, where the quote holds a sentence and a footnote. */
function footnotesOf(e: Json): (string | undefined)[] {
  const numbers = ((e.segments as Json[]) ?? []).map((s) => String(s.passage_id).match(/\/fn(\d+)$/)?.[1]);
  return numbers.some((n) => n === undefined) ? numbers : [];
}

/** One card; `above` are the sentences of the commentary cards before it in its block, `pair` the elements of
 * the part «Beide Positionen» above the block of a position, `long` says that the block closes all its quotes. */
function card(block: string, e: Json, above: string[] = [], pair: Json[] = [], long = false): ExpectedCard {
  const sources = side(e.sources as Json[] | undefined, footnotesOf(e));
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
        bridges: [],
        sources,
        frozen: (e.frozen as Json[]).map(record),
      };
    case "new":
      // new in the later edition: its tax points there, and no earlier value
      return {
        block,
        kind: "new",
        texts: [
          `${e.value} ${e.unit}`,
          String(e.state),
          ...(e.frozen as Json[]).flatMap((f) => ["v" + String(f.version), String(f.record_hash).slice(0, 12) + "…"]),
          // closed, what else its row holds: each filled cell under its column, with its place
          ...((e.cells as Json[]) ?? []).map((c) => `${c.column}${c.text}Zelle ${c.cell}`),
          ...(e.cells ? [`Weitere Angaben aus der Zeile der Analysenliste (${(e.cells as Json[]).length})`] : []),
        ],
        bridges: [],
        sources,
        frozen: (e.frozen as Json[]).map(record),
      };
    case "text": {
      // the computed difference: each changed run as «before» → «after», or its fixed statement
      const d = e.difference as { runs: { before: string; after: string }[]; text: string | null; label: string; sets?: Record<string, string[]> };
      // one changed numbered item stands open before and after, the whole texts closed below it
      const item = e.item as { before: string; after: string } | undefined;
      return {
        block,
        kind: "text",
        texts: [
          // an empty cell is shown as such, never as nothing
          ...[e.column, e.from_cell, e.to_cell, e.from_text || "(leer)", e.to_text || "(leer)", e.label].map(String),
          ...d.runs.map((r) => (r.before && r.after ? `«${r.before}» → «${r.after}»` : r.before ? `gestrichen: «${r.before}»` : `eingefügt: «${r.after}»`)),
          ...(d.text !== null ? [d.text] : []),
          ...(d.sets ? setLines(d.sets) : []),
          ...(item ? ["Ganzer Wortlaut beider Fassungen"] : []),
          d.label,
        ],
        bridges: [],
        sources,
        sight: item
          ? [`Zelle ${e.from_cell}${item.before}`, `Zelle ${e.to_cell}${item.after}`, String(e.label)]
          : [...(d.sets ? setLines(d.sets) : []), `Zelle ${e.from_cell}${e.from_text || "(leer)"}`, `Zelle ${e.to_cell}${e.to_text || "(leer)"}`],
      };
    }
    case "commentary": {
      const bridges = e.bridges as Json[];
      // the sentence, or in its place the line that points to the part of both positions
      const table = e.table as { head: string[]; row: string[]; left_out: boolean } | undefined;
      const text = table // the introduction, then the three columns of the original
        ? [String(e.text).split("\n")[0], ...table.head, ...(table.left_out ? ["…"] : []), ...table.row].join("")
        : String(e.text);
      const quote = inPair(String(e.text), pair, e.segments) ?? text;
      const official = e.list_text as { lead: string; text: string; source: Json } | undefined;
      const note = noteOf(e);
      return {
        block,
        kind: "commentary",
        quote,
        texts: [
          String(e.role_heading),
          quote,
          // which of the position's changes it belongs to, where there is more than one
          ...(e.about === undefined ? [] : [String(e.about)]),
          ...bridges.map((b) => String(b.label)),
          "Unter den ersten zehn Suchtreffern: " + String(e.found),
          ...(quote.includes("•") ? [LIST_LINE] : []), // of a list that stands here whole
        ],
        bridges: bridges.map((b) => bridgeText(b.text as string | null, above, pair)),
        // the sentence's own sources stand under it, then what it may not stand without with its place, then, closed, the
        // bridges with theirs
        sources: [
          ...sources,
          ...(official ? side([official.source]) : []),
          ...side(note?.sources),
          ...bridges.flatMap((b) => side(b.sources as Json[])),
        ],
        sight: [quote, ...(official ? [official.lead, official.text] : []), ...(note ? [note.text] : [])],
        // the line that opens it is the heading of the card, with the number of the block's sentences under it
        ...(e.role === "vorgeschichte" || long ? { part: String(e.role_heading) } : {}),
      };
    }
    case "notice":
      return {
        block,
        kind: "notice",
        texts: [e.heading, e.text, e.position, e.column, e.reference, e.check_text]
          .filter((t) => t !== null && t !== undefined)
          .map(String),
        bridges: [],
        sources, // of a fixed notice; the others have none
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
    bridges: [],
    sources: [],
  };
}

/** The cards of one block, each with the commentary sentences that stand before it there. The history is closed in every
 * block. In a pair whose part «Beide Positionen» quotes the BAG, a position that quotes four sentences or more closes them
 * all, each heading for itself; with three or fewer, and in every other answer, they stand open. The rule is stated here and not
 * imported. */
function blockCards(block: string, elements: Json[], pair: Json[] = []): ExpectedCard[] {
  const quotes = (list: Json[]) => list.filter((x) => x.kind === "commentary");
  const long = quotes(pair).length > 0 && quotes(elements).length >= 4;
  return elements.map((e, i) => card(block, e, quotes(elements.slice(0, i)).map((x) => String(x.text)), pair, long));
}

/** The cards of the tax points, which stand in the overview: compared, or of a position new in the list. */
const TARIFF = ["value", "new"];

/** The overview: each asked position's value card with the position's name, under it the statements about
 * that position's own change, then every other statement. Where two values stand side by side, a statement
 * about one position says which. The rule is stated here and not imported. */
function overviewCards(answer: RecordedAnswer): ExpectedCard[] {
  if (!answer.overview) return [];
  const { names, statements } = answer.overview;
  const values = answer.positions.flatMap((b) => b.elements.filter((e) => TARIFF.includes(String(e.kind))));
  // everything but what the commentary says of two steps together or of what is still to come
  const ownChange = (s: Json) => !["offset", "total", "evaluation"].includes(String(s.form));
  const nameOf = (position: unknown) => names.find((n) => n.position === position);
  const statement = (s: Json): ExpectedCard => {
    const [position, ...others] = s.positions as string[];
    const about = !ownChange(s) && values.length > 1 && !others.length ? `${nameOf(position)?.text} (${position}): ` : "";
    return {
      block: "overview",
      kind: "statement",
      texts: [about + String(s.text) + (s.label === null ? "" : " " + String(s.label))],
      bridges: [],
      sources: [...side(noteOf(s)?.sources), ...side(s.sources as Json[])],
      sight: [
        ...(s.heading ? [String(s.heading)] : []),
        String(s.text),
        ...(s.before ? [`Bisher${s.before}`, `Neu${s.after}`] : []),
        ...(noteOf(s) ? [noteOf(s)!.text] : []),
        // an official text shows its place at once: nobody has to open anything to see where it stands
        ...(s.heading ? side(s.sources as Json[]).map((x) => (x.cells ? `Zelle ${x.place}` : x.place)) : []),
      ],
      frozen: (s.frozen as Json[]).map(record),
    };
  };
  return [
    ...values.flatMap((e) => {
      const name = nameOf(e.position);
      // the name's original stands in the same line as those of the values
      const shown = card("overview", name ? { ...e, sources: [...(e.sources as Json[]), ...name.sources] } : e);
      shown.sources.push(...((e.cells as Json[]) ?? []).flatMap((c) => side([c.source as Json])));
      // a designation of more than 200 characters only begins the heading and stands whole, closed, below it
      if (name && name.text.length <= 200) shown.texts.push(`${name.text} (${name.position})`);
      if (name && name.text.length > 200) shown.texts.push(` … (${name.position})`, "Ganze Bezeichnung" + name.text);
      return [shown, ...statements.filter((s) => ownChange(s) && (s.positions as string[])[0] === e.position).map(statement)];
    }),
    ...statements.filter((s) => !ownChange(s)).map(statement),
  ];
}

/** Every card of an answer, in the order the reader sees them. */
export function expectedCards(answer: RecordedAnswer): ExpectedCard[] {
  return [
    ...answer.notices.map((n) => card("answer", n)),
    ...overviewCards(answer),
    ...(answer.pair
      ? [
          ...blockCards("pair", answer.pair.elements),
          ...(answer.pair.check ? [checkCard("pair", answer.pair.check)] : []),
        ]
      : []),
    ...answer.positions.flatMap((b) => [
      ...blockCards(b.position, b.elements.filter((e) => !TARIFF.includes(String(e.kind))), answer.pair?.elements),
      ...(b.check ? [checkCard(b.position, b.check)] : []),
    ]),
  ];
}

/** The approval IDs of an answer's commentary cards, in order, and of the forms of its statements, each once. */
export function expectedApprovals(answer: RecordedAnswer): string[] {
  const forms = (answer.overview?.statements ?? []).filter((s) => s.form_approval).map((s) => String(s.form_approval));
  return [
    ...expectedElements(answer)
      .filter((e) => e.kind === "commentary")
      .map((e) => String(e.approval)),
    ...new Set(forms),
  ];
}

function expectedElements(answer: RecordedAnswer): Json[] {
  return [...answer.positions.flatMap((b) => b.elements), ...(answer.pair?.elements ?? [])];
}

/** What the view shows of one card, read from the page (both tests read it the same way). */
export interface ShownCard {
  block: string;
  kind: string;
  text: string;
  bridges: (string | null)[];
  quote: string | null;
  sources: ExpectedSource[];
  /** the heading of the closed part of its block it stands in, as the line that opens it says it; null where it stands open */
  part: string | null;
  /** the frozen records whose chips stand under the card's own «Belege», or in sight where it has none */
  frozen: string[];
  /** its text without what stands in a closed part of it; the card's own text where nothing is closed */
  sight: string;
  /** it stands itself in a closed part other than those of its block's headings */
  closed: boolean;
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
    // a statement is read as a whole: no word more than the server's text, its label and its position
    if (want.kind === "statement" && got.text !== want.texts[0]) out.push(`card ${i}: «${got.text}» shown, «${want.texts[0]}» expected`);
    if (got.part !== (want.part ?? null)) out.push(`card ${i}: in the closed part «${got.part}», «${want.part ?? null}» expected`);
    if (got.frozen.join() !== (want.frozen ?? []).join()) out.push(`card ${i}: frozen records ${got.frozen} under its «Belege», ${want.frozen} expected`);
    // a statement or a sentence and what restricts it: all of it in sight, in this order
    let from = 0;
    for (const text of want.sight ?? []) {
      const at = got.sight.indexOf(text, from);
      if (at < 0) out.push(`card ${i}: «${text.slice(0, 60)}» not in sight behind what stands before it`);
      else from = at + text.length;
    }
    if (got.closed) out.push(`card ${i}: in a closed part`);
    for (const text of want.texts) if (!got.text.includes(text)) out.push(`card ${i}: «${text.slice(0, 60)}» missing`);
    for (const line of [LIST_LINE, SCOPE_LINE]) {
      if (got.text.includes(line) && !want.texts.includes(line)) out.push(`card ${i}: «${line.slice(0, 60)}» not expected`);
    }
    if (want.quote !== undefined && got.quote !== want.quote) out.push(`card ${i}: «${got.quote}» quoted, «${want.quote}» expected`);
    if (JSON.stringify(got.bridges) !== JSON.stringify(want.bridges)) {
      out.push(`card ${i}: bridge texts ${JSON.stringify(got.bridges)} shown, ${JSON.stringify(want.bridges)} expected`);
    }
    if (JSON.stringify(got.sources) !== JSON.stringify(want.sources)) {
      out.push(`card ${i}: sources ${JSON.stringify(got.sources)} shown, ${JSON.stringify(want.sources)} expected`);
    }
  });
  return out;
}

/** Opens every closed part of the answer, for a test that goes on to its sources (run in the browser). */
export function openAll(root: Element): void {
  for (const part of Array.from(root.querySelectorAll("details"))) part.open = true;
}

/** Reads the shown cards from a DOM root (in the browser through evaluate, in jsdom directly). */
export function readCards(root: ParentNode): ShownCard[] {
  const PART = 'details[data-testid="history"], details[data-testid="closed-role"]';
  return Array.from(root.querySelectorAll<HTMLElement>('[data-testid="card"]')).map((el) => ({
    block: el.closest('[data-testid="block"], [data-testid="overview"]')?.getAttribute("data-block") ?? "answer",
    kind: el.getAttribute("data-kind") ?? "",
    text: ((el.querySelector('[data-testid="statement-line"]') ?? el).textContent ?? "").trim(),
    // the heading alone where the number behind it is the number of cards the part holds; else the whole line, which fits nothing
    part: (() => {
      const part = el.closest(PART);
      const line = part?.querySelector("summary")?.cloneNode(true) as HTMLElement | undefined;
      if (!part || !line) return null;
      line.querySelector('[data-testid="history-note"]')?.remove();
      const held = part.querySelectorAll('[data-testid="card"]').length;
      return (line.textContent ?? "").trim().replace(` (${held === 1 ? "1 Satz" : held + " Sätze"})`, "");
    })(),
    closed: Array.from(root.querySelectorAll("details")).some((d) => d !== el && d.contains(el) && !d.matches(PART)),
    sight: (() => {
      const open = el.cloneNode(true) as HTMLElement;
      for (const part of Array.from(open.querySelectorAll("details"))) part.remove();
      return open.textContent ?? "";
    })(),
    frozen: Array.from(el.querySelectorAll<HTMLElement>('[data-testid="frozen-record"]'))
      .filter((r) => r.closest("details") === el.querySelector(':scope > details[data-testid="overview-sources"]') && r.textContent?.includes(String(r.dataset.hash).slice(0, 12)))
      .map((r) => `${r.dataset.edition} v${r.dataset.version} ${r.dataset.hash}`),
    bridges: Array.from(el.querySelectorAll<HTMLElement>('[data-testid="bridge"]')).map(
      (b) => b.querySelector('[data-testid="bridge-text"]')?.textContent ?? null,
    ),
    quote: el.querySelector('[data-testid="commentary-text"], [data-testid="commentary-line"]')?.textContent ?? null,
    sources: Array.from(el.querySelectorAll<HTMLElement>('[data-testid="source"]')).map((b) => {
      const text = b.textContent ?? "";
      const cells = b.getAttribute("data-cells");
      const page = b.getAttribute("data-page");
      const [, place, words] = text.match(/(Zellen? .+?|S\. \d+(?:, mit Fussnote \d+)?)(?:: («.*»))?$/s) ?? [];
      return {
        words: words ?? null,
        kind: b.getAttribute("data-kind") ?? "",
        edition: b.getAttribute("data-edition") ?? "",
        mode: b.getAttribute("data-mode") ?? "",
        sha: b.getAttribute("data-sha") ?? "",
        page,
        cells,
        // the place the button names, as its text says it, and behind it the words that tell it apart
        place: (place ?? "").replace(/^Zellen? /, ""),
        find: JSON.parse(b.getAttribute("data-find") ?? "null") as string[],
        occurrence: b.getAttribute("data-occurrence") === null ? null : Number(b.getAttribute("data-occurrence")),
      };
    }),
  }));
}
