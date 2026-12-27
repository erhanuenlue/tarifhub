import { z } from "zod";

/**
 * The evidence answer (Belegantwort) of the Change Analyst API: an answer that code builds from
 * stored, checked evidence (tools/commentary_rag/evidence_answer.py, schema "evidence-answer/1").
 * No model writes, orders or judges anything in it. The types below mirror that pydantic object
 * field by field, and the zod schema refuses whatever it would refuse: an unknown field, a free
 * notice text, a source label or role heading other than the fixed one. The console renders this
 * view only from an object this schema parsed; anything else becomes one fixed notice.
 */

export const EVIDENCE_SCHEMA = "evidence-answer/1";
export const SEARCH_WAY = "Einfache Suche, 10 Passagen, keine Nachsuche";
export const NO_MODEL = "ohne Modell";
export const TEXT_LABEL = "Aus den beiden Listenfassungen übernommen";
export const DIFFERENCE_HEADING = "Unterschied im Wortlaut";
/** The fixed statements of a difference not named by runs (evidence_answer.DIFFERENCE_TEXTS). */
export const DIFFERENCE_TEXTS = {
  several: "Der Wortlaut unterscheidet sich an mehreren Stellen: beide Fassungen stehen oben ganz",
  several_in_item: "Der Wortlaut unterscheidet sich an mehreren Stellen: oben steht nur die geänderte Ziffer, der ganze Text beider Fassungen lässt sich dort aufklappen",
  same_words: "Gleicher Wortlaut: Abstände und Zeilenumbrüche zählen nicht als Unterschied",
  filled: "In der früheren Fassung ist die Zelle leer: der ganze Text ist neu",
  emptied: "In der späteren Fassung ist die Zelle leer: der ganze Text ist weggefallen",
} as const;
/** What stands in place of the text of a cell that is empty in the workbook, confirmed by the server. */
export const EMPTY_CELL = "(leer)";
/** Two lists of position numbers are compared as sets, under the words both begin with (evidence_answer.PositionSets):
 * an added number is no exchanged one. */
export const SETS_HEADING = "Nicht kumulierbar mit";
export const SET_LINES = { added: "Neu", kept: "Unverändert", removed: "Entfernt" } as const;
export const NO_NUMBER = "keine";
/** The bound of a named difference (evidence_answer.MAX_RUNS): beyond it, the fixed statement. */
export const MAX_RUNS = 3;

/** The closed list of notices: a notice carries its code, and its text is the code's fixed one. */
export const NOTICES = {
  comparison_stale: "Vergleich veraltet: diese Antwort wird nicht aus ihm gebaut",
  comparison_unknown: "Vergleich unbekannt",
  position_stale: "Daten dieser Position veraltet: ihr Inhalt wird zurückgehalten",
  position_missing: "Position nicht im Vergleich",
  value_unconfirmed: "Taxpunkte nicht von beiden Listenfassungen und der Änderung bestätigt",
  text_unconfirmed: "Text der Arbeitsmappe nicht bestätigt",
  column_not_offered: "Spalte im Original hier nicht anzeigbar: Änderung offen",
  no_reason: "Kein freigegebener Grund vorhanden",
  no_in_force: "Kein Inkrafttreten für diese Änderung freigegeben",
  no_connection: "Kein freigegebener Zusammenhang vorhanden",
  no_history: "Keine freigegebene Vorgeschichte vorhanden",
  approval_void: "Eine Freigabe passt nicht mehr zu den Quellen und wird nicht gezeigt",
  pair_withheld: "Zusammenhang zurückgehalten: eine Position ist veraltet",
  pair_missing: "Zusammenhang zurückgehalten: eine Position fehlt im Vergleich",
  search_unavailable: "Suche nicht ausgeführt",
  described_only: "Der Kommentar des BAG beschreibt diese Änderung, nennt aber keinen Grund dafür.",
  not_named: "Der Kommentar des BAG zum 1. Juli 2026 nennt diese Position nicht und erklärt diese Änderung nicht.",
  amendment_prints_old: "Das Änderungsdokument des BAG druckt hier noch die alte Angabe SR 11.11. In der Analysenliste per 1. Juli 2026 steht SR 811.11, im PDF und in der Excel-Datei.",
  workbook_only: "Der Fehler stand nur in der Excel-Datei der Analysenliste. Im PDF per 1. Januar 2026 steht bereits SR 811.11.",
} as const;
export type NoticeCode = keyof typeof NOTICES;
/** The fixed notices Erhan approved word for word, each under its heading (evidence_answer.FIXED). Each names the
 * places that prove it, but for the one that says something is absent. */
export const FIXED_NOTICES: Partial<Record<NoticeCode, string>> = {
  described_only: "Grund der Änderung",
  not_named: "Grund der Änderung",
  amendment_prints_old: "Hinweis zu den Dateien des BAG",
  workbook_only: "Hinweis zu den Dateien des BAG",
};

/** The state of the check of one target's commentary sentences, a closed list: each block states it
 * once, each role notice of the block carries it as its case (evidence_answer.CHECK_STATES). It is the
 * state of the approval sheet and never says that the answer is complete against the commentary. */
export const CHECK_STATES = {
  not_checked: "Nicht geprüft: für diese Frage gibt es keinen Freigabebogen",
  nothing_found: "Nichts gefunden: der Freigabebogen fand keinen Satz des Kommentars zu dieser Frage",
  complete: "Im Freigabebogen entschieden: Zu jedem Satz, der hierzu im Bogen steht, liegt ein Entscheid vor",
  incomplete: "Im Freigabebogen nicht alles entschieden: Nicht jeder Satz, der hierzu im Bogen steht, konnte vorgelegt oder entschieden werden",
} as const;
export type CheckState = keyof typeof CHECK_STATES;

/** The counts of a check, in the order shown, with their fixed labels (evidence_answer.CHECK_COUNTS). */
export const CHECK_COUNTS = {
  found: "Sätze im Freigabebogen",
  shown: "gezeigt",
  not_shown: "gelesen und nicht gezeigt",
  void: "freigegeben, passt nicht mehr zu den Quellen",
  undecided: "noch nicht entschieden",
  no_link: "nicht vorlegbar: keine sichtbare Verbindung zur Position",
  page_check: "nicht vorlegbar: Seitenprüfung fehlgeschlagen",
  cut: "nicht vorlegbar: Satzgrenze oder Stelle nicht sicher",
} as const;
export type CheckCountKey = keyof typeof CHECK_COUNTS;
/** The label of the first count where it is 1: a matter of the page alone, the shared list stays as it is. */
export const CHECK_FOUND_ONE = "Satz im Freigabebogen";
export const CHECK_HEADING = "Stand des Freigabebogens";
/** Stands with the counts of a live answer: what they do not say. They count the approval sheet, not the
 * commentary; whether the answer is complete is judged at the original. */
export const CHECK_SCOPE =
  "Das sagt nicht, ob die Antwort inhaltlich vollständig ist. Der Bogen umfasst nicht den ganzen Kommentar, und ein Satz, der nicht im Bogen steht, ist hier nicht mitgezählt. Massgebend ist das Original des BAG.";
/** The notices that stand where a role has no approved sentence: only they carry a case. The role
 * folge has none, because the approval sheet offers it on single rows only. */
export const ROLE_NOTICES: NoticeCode[] = ["no_reason", "no_in_force", "no_connection", "no_history"];

export const SOURCE_LABELS = {
  amendment_pdf: "Amtliche Änderung (PDF)",
  full_list_pdf: "Analysenliste (PDF)",
  full_list_xlsx: "Analysenliste (Arbeitsmappe)",
  commentary_pdf: "Kommentar des BAG (PDF)",
} as const;
export type SourceKind = keyof typeof SOURCE_LABELS;

export const ROLE_HEADINGS = {
  grund: "Grund der Änderung",
  beschreibung: "So beschreibt der Kommentar die Änderung",
  redaktionell: "Redaktioneller Hinweis des Kommentars",
  inkrafttreten: "Inkrafttreten",
  folge: "Folge und weiteres Vorgehen laut Kommentar",
  zusammenhang: "Zusammenhang der beiden Positionen",
  vorgeschichte: "Vorgeschichte laut Kommentar, kein aktueller Entscheid",
} as const;
export type Role = keyof typeof ROLE_HEADINGS;

export type Found = "alle Teile" | "einzelne Teile" | "kein Teil" | "nicht ermittelt";
export type SearchState = "ausstehend" | "ausgeführt" | "nicht ermittelt";
export type AnswerMode = "Mock" | "Wiedergabe" | "LIVE";

export interface ChangeId {
  position: string;
  field: string;
  from_edition: string;
  to_edition: string;
}

export interface SourceRef {
  kind: SourceKind;
  label: string;
  edition: string;
  document_sha256: string;
  mode: "row" | "text" | "cells";
  page: number | null;
  find: string[];
  occurrence: number | null;
  position: string | null;
  cells: string[];
  bag_url: string | null;
}

/** The frozen record a shown value comes from: edition, version and full record hash. */
export interface FrozenRecord {
  edition: string;
  version: number;
  record_hash: string;
}

export interface ValueCard {
  kind: "value";
  position: string;
  change: ChangeId | null;
  unit: "TP";
  state: "geändert" | "unverändert";
  from_value: string;
  to_value: string;
  from_edition: string;
  to_edition: string;
  difference: string | null;
  difference_label: "berechnet" | null;
  frozen: FrozenRecord[];
  sources: SourceRef[];
}

/** One filled cell of a workbook row, verbatim, with the place it opens. */
export interface RowCell {
  column: string;
  cell: string;
  text: string;
  source: SourceRef;
}

/** A position the later edition lists for the first time: its tax points there, never a step from nothing. `cells` are
 * the filled cells of its row that no statement at the top shows. */
export interface NewCard {
  kind: "new";
  position: string;
  change: ChangeId;
  unit: "TP";
  state: "neu in der Liste";
  value: string;
  from_edition: string;
  to_edition: string;
  frozen: FrozenRecord[];
  sources: SourceRef[];
  cells?: RowCell[];
}

/** One changed run of words: as the earlier cell spells it, and as the later one ("" where words
 * were only put in or only taken out). */
export interface WordRun {
  before: string;
  after: string;
}

export type PositionSets = { heading: typeof SETS_HEADING } & Record<keyof typeof SET_LINES, string[]>;

/** What changed between the two wordings, computed by the server from the two cells: the sets of two lists of position
 * numbers, or word by word the runs where they are few and short, else a fixed statement; always marked "berechnet".
 * No run holds a position number. */
export interface TextDifference {
  state: "runs" | "sets" | "several" | "several_in_item" | "same_words" | "filled" | "emptied";
  runs: WordRun[];
  text: string | null;
  label: "berechnet";
  sets?: PositionSets;
}

/** The one numbered item of a cell that differs, verbatim in both wordings. */
export interface ChangedItem {
  number: string;
  before: string;
  after: string;
}

export interface TextCard {
  kind: "text";
  position: string;
  change: ChangeId;
  column: string;
  from_cell: string;
  to_cell: string;
  from_text: string;
  to_text: string;
  label: typeof TEXT_LABEL;
  difference: TextDifference;
  sources: SourceRef[];
  item?: ChangedItem;
}

export interface SegmentRef {
  document_sha256: string;
  edition: string;
  section: string;
  page: number;
  occurrence: number;
  passage_id: string;
  start: number;
  end: number;
  sha256: string;
}

/** a: the number in the sentence; b: the section's title names it; c: the workbook's designation in
 * the sentence; d: the sentence beside it carries a or c; e: another sentence of a section whose title
 * names no position carries it (the section treats the position among others, its label says so); f: a footnote
 * of the section's title lists it; g: the correction the sentence names is the position's own change; h: another
 * sentence names it in a section whose title names another position. */
export interface Bridge {
  kind: "a" | "b" | "c" | "d" | "e" | "f" | "g" | "h";
  position: string;
  label: string;
  text: string | null;
  sources: SourceRef[];
}

/** The line and the official text a sentence may not stand without (evidence_answer.ListText). */
export const LIST_LEAD = "Genauer steht es in der Analysenliste, Spalte «Limitationen»:";
export interface ListText {
  lead: typeof LIST_LEAD;
  column: string;
  text: string;
  source: SourceRef;
}

/** An approved note that a sentence or a statement may not stand without, with its places (evidence_answer.FileNote). */
export const FILE_NOTES = {
  contents_only: "Diese Anpassung betrifft nur das Inhaltsverzeichnis im PDF der Liste. Der Vergleich der Excel-Dateien zeigt sie darum nicht.",
  amendment_prints_old: NOTICES.amendment_prints_old,
  workbook_only: NOTICES.workbook_only,
} as const;
export interface FileNote {
  code: keyof typeof FILE_NOTES;
  text: string;
  sources: SourceRef[];
}

/** Behind the page of a footnote that a sentence is quoted with, in the words Erhan read on sheet 48b (25 December 2026); null
 * for a part that is no footnote, or a footnote quoted by itself. The passage's own ID says which footnote it is. */
export function footnoteWords(segments: { passage_id: string }[]): (string | null)[] {
  const numbers = segments.map((s) => /\/fn(\d+)$/.exec(s.passage_id)?.[1] ?? null);
  return numbers.map((n) => (n !== null && numbers.includes(null) ? `mit Fussnote ${n}` : null));
}

/** The position's row of the commentary's table in its three columns; the card's text stays what is approved. */
export const TABLE_HEAD = ["Bezeichnung", "Pos.-Nr.", "Kürzung um (in %)"];
export interface TableRow {
  head: string[];
  row: string[];
  left_out: boolean;
}

export interface CommentaryCard {
  kind: "commentary";
  role: Role;
  role_heading: string;
  positions: string[];
  changes: ChangeId[];
  text: string;
  segments: SegmentRef[];
  bridges: Bridge[];
  sources: SourceRef[];
  approval: string;
  found: Found;
  /** which of its position's changes the sentence belongs to; only where the position has more than one */
  about?: string;
  /** a sentence approved only together with something else says so, and holds it */
  form?: "list_text_below" | "contents_only";
  list_text?: ListText;
  note?: FileNote;
  table?: TableRow;
}

export interface Notice {
  kind: "notice";
  code: NoticeCode;
  text: string;
  position: string | null;
  column: string | null;
  reference: string | null;
  check: CheckState | null;
  check_text: string | null;
  /** of a fixed notice alone (FIXED_NOTICES): what it stands under and where it can be checked */
  heading?: string;
  sources?: SourceRef[];
}

/** Counts only, never a sentence, page or row: every row found is in exactly one other count. */
export type CheckCounts = Record<CheckCountKey, number>;

export interface Check {
  state: CheckState;
  text: string;
  counts: CheckCounts | null;
}

export type Element = ValueCard | NewCard | TextCard | CommentaryCard | Notice;

export interface Question {
  positions: string[];
  from_edition: string;
  to_edition: string;
  comparison_key: string;
}

export interface Rank {
  rank: number;
  passage_id: string;
}

/** One search: the positions of the question asked (both of a pair: one question, one ranking). */
export interface SearchRun {
  positions: string[];
  ranks: Rank[];
}

export interface SearchInfo {
  way: typeof SEARCH_WAY;
  state: SearchState;
  index_schema: string | null;
  index_revision: number | null;
  runs: SearchRun[];
}

export interface PositionBlock {
  position: string;
  current: boolean;
  elements: Element[];
  check: Check | null;
}

export interface PairBlock {
  positions: string[];
  elements: Element[];
  check: Check | null;
}

/** The fixed forms of the overview's statements (evidence_answer.STATEMENT_FORMS, the same patterns): a
 * text that is not exactly one of them is refused, so nothing else can stand at the top of an answer. */
const POINTS = String.raw`\d+(?:\.\d+)?`;
const DAY = String.raw`\d{1,2}\. [A-Za-zä]+ \d{4}`;
const CODES = String.raw`\d{4}\.\d{2}(?:, \d{4}\.\d{2})*(?: und \d{4}\.\d{2})?`;
const PLACE = String.raw`(?:Bemerkungen, Ziffer \d{1,2}|Bemerkungen)`;
export const STATEMENT_FORMS = {
  value_changed: String.raw`(?:Ab dem ${DAY} (?:steigt|sinkt) der Tarif|Der Tarif (?:steigt|sinkt)) um ${POINTS} Taxpunkte, von ${POINTS} auf ${POINTS}\.`,
  value_unchanged: String.raw`Der Tarif bleibt bei ${POINTS} Taxpunkten\.`,
  value_new: String.raw`(?:Ab dem ${DAY} steht die Position neu in der Analysenliste|Die Position steht neu in der Analysenliste), mit ${POINTS} Taxpunkten\.`,
  text_changed: String.raw`(?:Ab dem ${DAY} ändert sich der Text|Der Text ändert sich) in der Spalte «[^»]+»(?:\.|: «[^»]+» wird durch «[^»]+» ersetzt\.)`,
  offset: String.raw`Die Erhöhung gleicht die tiefere [^.,]+ aus(?: \(Position \d{4}\.\d{2}, von ${POINTS} auf ${POINTS} Taxpunkte\))?\.`,
  total: String.raw`Verrechnet das Labor pro Auftrag beide Positionen je einmal, bleibt die Vergütung bei CHF ${POINTS} pro Analyse: vorher ${POINTS} \+ ${POINTS}, neu ${POINTS} \+ ${POINTS} Taxpunkte\.`,
  evaluation: String.raw`Der Tarif bleibt bis ${DAY} in Evaluation und muss im Rahmen der Tarifrevision transAL-2 neu berechnet werden\.`,
  reference_edition: String.raw`Geänderter Verweis auf die «Bonnes Pratiques» ab dem ${DAY} \(${PLACE}\)|Geänderter Verweis auf die «Bonnes Pratiques» für die Hochdurchsatz-Sequenzierung ab dem ${DAY} \(${PLACE}\)`,
  position_set: String.raw`Ab dem ${DAY} neu nicht kumulierbar mit ${CODES}\. (?:Unverändert nicht kumulierbar mit ${CODES}\.|Vorher stand in der Spalte «Kumulierbarkeit» nichts\.)`,
  percent_of_commentary: String.raw`Der BAG-Kommentar nennt eine Kürzung um ${POINTS} %\. Das ergibt ${POINTS} Taxpunkte\.|Der BAG-Kommentar nennt eine Kürzung um ${POINTS} %\. Das ergibt ${POINTS} Taxpunkte, auf eine Dezimalstelle gerundet ${POINTS}\.`,
  sr_number: String.raw`Redaktionelle Korrektur: Ab dem ${DAY} steht in Ziffer \d{1,2} der Limitationen die richtige Nummer des Medizinalberufegesetzes, SR 811\.11 statt SR 11\.11\.`,
  double_word: String.raw`Redaktionelle Korrektur: Ab dem ${DAY} ist in Ziffer \d{1,2} der Limitationen das doppelte «und» entfernt\.`,
  spelling_workbook_only: String.raw`Der Schreibfehler in Ziffer \d{1,2} der Bemerkungen wurde nur in der Excel-Datei korrigiert\. Dort steht neu «Hochdurchsatz-Sequenzierung» statt «Hochdurchsatz-sSequenzierung»\. Im PDF per ${DAY} stand es schon richtig\.`,
  language_workbook_only: String.raw`In der Excel-Spalte «Gynäkologie und Geburtshilfe» steht ab ${DAY} «Ja» statt «Oui»\. Die Bedeutung bleibt gleich\. Im PDF ist das Fachgebiet in beiden Fassungen aufgeführt\.`,
  cumulation_limit: String.raw`Ab dem ${DAY} ist \d{4}\.\d{2} mit \d{4}\.\d{2} noch bis maximal \d+ Taxpunkte pro Tag kumulierbar, bisher bis maximal \d+\.`,
  new_position_columns: String.raw`[\s\S]*\S[\s\S]*`,
} as const;
export type StatementForm = keyof typeof STATEMENT_FORMS;
/** The headings under which an official text stands verbatim (evidence_forms.HEADINGS): of a new limitation, and of what a
 * new position comes with. */
export const STATEMENT_HEADINGS = {
  position_set: String.raw`Neue Limitation ab dem ${DAY}`,
  new_position_columns: String.raw`Limitation|Kumulierbarkeit|Bemerkungen`,
} as const;
/** The forms Erhan approved on 25 December 2026 (evidence_forms.WORDING): each names its approval. */
export const APPROVED_FORMS: StatementForm[] = [
  "reference_edition", "position_set", "percent_of_commentary", "sr_number", "double_word", "spelling_workbook_only",
  "language_workbook_only", "cumulation_limit", "new_position_columns",
];
/** A correction, or what concerns the workbook alone: set apart from what changes in substance (evidence_forms.EDITORIAL). */
export const EDITORIAL_FORMS: StatementForm[] = ["sr_number", "double_word", "spelling_workbook_only", "language_workbook_only"];
/** What a new edition replaces and what it is (evidence_forms.WORDING["reference_edition"]). */
export const EDITION = { before: "Dezember 2014", after: "Version 2 vom Januar 2026, Kapitel 4 bis 8" } as const;
/** The forms that hold what the server computed: they always say "berechnet", the others never. An official text shown
 * verbatim under a heading is not computed. */
const COMPUTED_FORMS: StatementForm[] = ["value_changed", "text_changed", "total", "reference_edition", "position_set", "percent_of_commentary", "sr_number", "double_word", "spelling_workbook_only", "language_workbook_only", "cumulation_limit"];
/** The approved sentences a form rests on, at least; a date ("Ab dem ...") needs one as well. */
const FORM_APPROVALS: Partial<Record<StatementForm, number>> = { offset: 1, total: 2, evaluation: 1, reference_edition: 1, position_set: 1, percent_of_commentary: 1, sr_number: 1, double_word: 1 };

/** What a position is called: the workbook's designation, or the short name a shown sentence prints. */
export interface PositionName {
  position: string;
  text: string;
  sources: SourceRef[];
}

/** One statement of the overview: the server derives it from the cards of the same answer. `frozen` holds the
 * records of official values in its text that no value card of the answer shows. An official text stands verbatim under
 * its `heading`, a new edition as `before` and `after`, and a note that restricts the statement stands in it. */
export interface Statement {
  form: StatementForm;
  positions: string[];
  text: string;
  label: "berechnet" | null;
  approvals: string[];
  sources: SourceRef[];
  frozen: FrozenRecord[];
  column?: string;
  heading?: string;
  before?: string;
  after?: string;
  note?: FileNote;
  form_approval?: string;
}

export interface Overview {
  names: PositionName[];
  statements: Statement[];
}

export interface EvidenceAnswer {
  schema: typeof EVIDENCE_SCHEMA;
  answer_id: string;
  revision: number;
  created_at: string;
  mode: AnswerMode;
  model: typeof NO_MODEL;
  question: Question;
  search: SearchInfo;
  overview: Overview | null;
  positions: PositionBlock[];
  pair: PairBlock | null;
  notices: Notice[];
}

/* ----------------------------------------------------------------------------------------------
 * The strict schema: every object refuses unknown keys, every fixed value is a literal.
 * -------------------------------------------------------------------------------------------- */

const SHA = /^[0-9a-f]{64}$/;
const ISO_DATE = /^\d{4}-\d{2}-\d{2}$/;
export const BAG_CODE = /^\d{4}\.\d{2}$/;
export const ANSWER_ID = /^ea-[0-9a-f]{16}$/;
const REFERENCE = /^Fassung vom \d{1,2}\. [A-Za-zä]+ \d{4}$/;

const code = z.string().regex(BAG_CODE);
const edition = z.string().regex(ISO_DATE);
const sha = z.string().regex(SHA);
const count = z.number().int().nonnegative();

const ChangeIdSchema = z.strictObject({
  position: code,
  field: z.string(),
  from_edition: edition,
  to_edition: edition,
});

export const SourceRefSchema = z
  .strictObject({
    kind: z.enum(["amendment_pdf", "full_list_pdf", "full_list_xlsx", "commentary_pdf"]),
    label: z.string(),
    edition,
    document_sha256: sha,
    mode: z.enum(["row", "text", "cells"]),
    page: z.number().int().positive().nullable(),
    find: z.array(z.string()),
    occurrence: count.nullable(),
    position: code.nullable(),
    cells: z.array(z.string().regex(/^[A-Z]{1,3}[1-9][0-9]*$/)),
    bag_url: z.string().regex(/^https:\/\//).nullable(),
  })
  .refine((s) => s.label === SOURCE_LABELS[s.kind], { message: "a source's label is the fixed one of its kind" })
  .refine((s) => (s.mode === "cells" ? s.position !== null && s.cells.length > 0 : s.page !== null), {
    message: "a source names its page, or its workbook row and cells",
  });

const FrozenRecordsSchema = z.array(z.strictObject({ edition, version: z.number().int().positive(), record_hash: sha })).max(2);

const ValueCardSchema = z.strictObject({
  kind: z.literal("value"),
  position: code,
  change: ChangeIdSchema.nullable(),
  unit: z.literal("TP"),
  state: z.enum(["geändert", "unverändert"]),
  from_value: z.string(),
  to_value: z.string(),
  from_edition: edition,
  to_edition: edition,
  difference: z.string().nullable(),
  difference_label: z.literal("berechnet").nullable(),
  frozen: FrozenRecordsSchema,
  sources: z.array(SourceRefSchema),
});

const RowCellSchema = z
  .strictObject({ column: z.string().min(1), cell: z.string(), text: z.string(), source: SourceRefSchema })
  .refine((c) => c.text.trim() !== "" && c.source.mode === "cells" && c.source.cells.join() === c.cell, {
    message: "a cell of the row holds a text and opens at itself",
  });

const NewCardSchema = z
  .strictObject({
    kind: z.literal("new"),
    position: code,
    change: ChangeIdSchema,
    unit: z.literal("TP"),
    state: z.literal("neu in der Liste"),
    value: z.string(),
    from_edition: edition,
    to_edition: edition,
    frozen: FrozenRecordsSchema,
    sources: z.array(SourceRefSchema).min(1),
    cells: z.array(RowCellSchema).min(1).optional(),
  })
  .refine((c) => c.change.field === "added" && c.change.position === c.position, {
    message: "a new position's change is its admission",
  });

/** What may be a position number in changed words: such a run is never set against another one. */
const HOLDS_NUMBER = /\d{4}\.\d/;

const TextDifferenceSchema = z
  .strictObject({
    state: z.enum(["runs", "sets", "several", "several_in_item", "same_words", "filled", "emptied"]),
    runs: z.array(z.strictObject({ before: z.string(), after: z.string() })).max(MAX_RUNS),
    text: z.string().nullable(),
    label: z.literal("berechnet"),
    sets: z
      .strictObject({ heading: z.literal(SETS_HEADING), added: z.array(code), kept: z.array(code), removed: z.array(code) })
      .optional(),
  })
  .refine(
    (d) =>
      d.state === "runs"
        ? d.runs.length > 0 && d.text === null && d.runs.every((r) => r.before !== r.after)
        : d.runs.length === 0 && d.text === (d.state === "sets" ? null : DIFFERENCE_TEXTS[d.state]),
    { message: "a difference is its runs, its sets, or the fixed statement of its state" },
  )
  .refine((d) => (d.sets !== undefined) === (d.state === "sets"), { message: "sets stand in the difference of two lists" })
  .refine((d) => d.runs.every((r) => !HOLDS_NUMBER.test(r.before) && !HOLDS_NUMBER.test(r.after)), {
    message: "no run holds a position number",
  });

/** A cell that is nothing but its fixed words and position numbers (evidence_forms.position_list), or empty: of any other
 * text no set is claimed. */
const LIST = /^\s*[Nn]icht\s+kumulierbar\s+mit\s+\d{4}\.\d{2}(?:(?:\s*[,;]\s*(?:und\s+)?|\s+und\s+)\d{4}\.\d{2})*\s*\.?\s*$/;
const isPlainList = (text: string) => text.trim() === "" || LIST.test(text);

const codesIn = (text: string) => new Set(text.match(/\d{4}\.\d{2}/g) ?? []);
/** The sets are exactly what the two cells give: new only in the later, unchanged in both, removed only from the earlier. */
function setsHold(before: string, after: string, sets: PositionSets): boolean {
  const [old, now] = [codesIn(before), codesIn(after)];
  return (
    isPlainList(before) && isPlainList(after) &&
    sets.added.every((n) => now.has(n) && !old.has(n)) &&
    sets.kept.every((n) => now.has(n) && old.has(n)) &&
    sets.removed.every((n) => old.has(n) && !now.has(n)) &&
    new Set([...old, ...now]).size === sets.added.length + sets.kept.length + sets.removed.length
  );
}

/** The words of a cell as the server reads them (evidence_answer._WORD): letters and digits joined
 * by a stop, hyphen, slash or comma inside, or one sign of punctuation. */
const WORD = /[\p{L}\p{N}]+(?:[.\-/,][\p{L}\p{N}]+)*|[^\p{L}\p{N}_\s]|_/gu;
const words = (s: string) => s.match(WORD) ?? [];

/** The run's words stand together, whole, among the cell's words ("" stands everywhere). */
function holds(cell: string, run: string): boolean {
  const all = words(cell);
  const wanted = words(run); // every sign but a space is in a word, so nothing of the run is lost
  return wanted.length === 0 || all.some((_, i) => wanted.every((w, j) => all[i + j] === w));
}

const TextCardSchema = z
  .strictObject({
    kind: z.literal("text"),
    position: code,
    change: ChangeIdSchema,
    column: z.string(),
    from_cell: z.string(),
    to_cell: z.string(),
    from_text: z.string(),
    to_text: z.string(),
    label: z.literal(TEXT_LABEL),
    difference: TextDifferenceSchema,
    sources: z.array(SourceRefSchema),
    item: z.strictObject({ number: z.string().regex(/^\d{1,2}$/), before: z.string(), after: z.string() }).optional(),
  })
  .refine((c) => !c.difference.sets || setsHold(c.from_text, c.to_text, c.difference.sets), {
    message: "the sets are what the two cells give",
  })
  .refine(
    ({ item, from_text, to_text }) =>
      !item ||
      (item.before !== item.after && from_text.includes(item.before) && to_text.includes(item.after) &&
        [item.before, item.after].every((s) => s.startsWith(item.number + "."))),
    { message: "the changed item stands in both cells under its number" },
  )
  .refine((c) => c.difference.state !== (c.item ? "several" : "several_in_item"), {
    message: "the statement for several places says what the card shows open: its one item, or both texts whole",
  })
  .refine(
    (c) => c.difference.runs.every((r) => holds(c.from_text, r.before) && holds(c.to_text, r.after)),
    { message: "a run shows only whole words its own cell holds, in their order" },
  )
  .refine(
    (c) => {
      const [before, after] = [c.from_text.trim() !== "", c.to_text.trim() !== ""];
      if (c.difference.sets) return before || after; // the sets say it themselves
      return (before || after) && (c.difference.state === "filled") === !before && (c.difference.state === "emptied") === !after;
    },
    { message: "an empty cell is the difference, and only that one" },
  );

const SegmentRefSchema = z.strictObject({
  document_sha256: sha,
  edition,
  section: z.string(),
  page: z.number().int().positive(),
  occurrence: count,
  passage_id: z.string(),
  start: count,
  end: count,
  sha256: sha,
});

const BridgeSchema = z.strictObject({
  kind: z.enum(["a", "b", "c", "d", "e", "f", "g", "h"]),
  position: code,
  label: z.string(),
  text: z.string().nullable(),
  sources: z.array(SourceRefSchema),
});

/** Which changes a sentence belongs to, as the server says it (evidence_answer.about_of). */
function aboutOf(changes: ChangeId[]): string {
  const named = changes.map((c) => (c.field.startsWith("text:") ? `die Spalte «${c.field.slice(5)}»` : "die Taxpunkte"));
  return `Betrifft ${named.join(" und ")}.`;
}

const FileNoteSchema = z
  .strictObject({
    code: z.enum(Object.keys(FILE_NOTES) as [keyof typeof FILE_NOTES, ...(keyof typeof FILE_NOTES)[]]),
    text: z.string(),
    sources: z.array(SourceRefSchema).min(1),
  })
  .refine((n) => n.text === FILE_NOTES[n.code], { message: "a note's text is the approved one of its code" });

const CommentaryCardSchema = z
  .strictObject({
    kind: z.literal("commentary"),
    role: z.enum(["grund", "beschreibung", "redaktionell", "inkrafttreten", "folge", "zusammenhang", "vorgeschichte"]),
    role_heading: z.string(),
    positions: z.array(code),
    changes: z.array(ChangeIdSchema),
    text: z.string(),
    segments: z.array(SegmentRefSchema),
    bridges: z.array(BridgeSchema),
    sources: z.array(SourceRefSchema),
    approval: z.string(),
    found: z.enum(["alle Teile", "einzelne Teile", "kein Teil", "nicht ermittelt"]),
    about: z.string().optional(),
    form: z.enum(["list_text_below", "contents_only"]).optional(),
    list_text: z
      .strictObject({ lead: z.literal(LIST_LEAD), column: z.string(), text: z.string().regex(/\S/), source: SourceRefSchema })
      .optional(),
    note: FileNoteSchema.optional(),
    table: z
      .strictObject({ head: z.array(z.string()), row: z.array(z.string()).length(3), left_out: z.boolean() })
      .refine((t) => t.head.join("|") === TABLE_HEAD.join("|"), { message: "the table has the three columns of the commentary" })
      .optional(),
  })
  .refine((c) => (c.list_text !== undefined) === (c.form === "list_text_below"), {
    message: "a sentence approved only with an official text stands with it",
  })
  .refine((c) => c.note?.code === (c.form === "contents_only" ? "contents_only" : undefined) && (c.role === "redaktionell") === (c.form === "contents_only"), {
    message: "an editorial note of the commentary stands with the approved line on the files",
  })
  .refine((c) => !c.table || c.text.split("\n").at(-1) === c.table.row.join(" "), { message: "a table's row is the row the text holds" })
  .refine((c) => c.role_heading === ROLE_HEADINGS[c.role], { message: "a role's heading is fixed" })
  .refine((c) => c.about === undefined || c.about === aboutOf(c.changes), {
    message: "what a sentence is about is the changes it is approved for",
  });

const checkState = z.enum(Object.keys(CHECK_STATES) as [CheckState, ...CheckState[]]);

const NoticeSchema = z
  .strictObject({
    kind: z.literal("notice"),
    code: z.enum(Object.keys(NOTICES) as [NoticeCode, ...NoticeCode[]]),
    text: z.string(),
    position: code.nullable(),
    column: z.string().nullable(),
    reference: z.string().regex(REFERENCE).nullable(),
    check: checkState.nullable(),
    check_text: z.string().nullable(),
    heading: z.string().optional(),
    sources: z.array(SourceRefSchema).min(1).optional(),
  })
  .refine((n) => n.text === NOTICES[n.code], { message: "a notice's text is the fixed one of its code" })
  .refine((n) => n.heading === FIXED_NOTICES[n.code], { message: "a fixed notice stands under its own heading" })
  .refine((n) => (n.sources !== undefined) === (n.code in FIXED_NOTICES && n.code !== "not_named"), {
    message: "a fixed notice names its places, one that says something is absent has none",
  })
  .refine((n) => n.check === null || ROLE_NOTICES.includes(n.code), { message: "only a role notice carries a case" })
  .refine((n) => n.check_text === (n.check === null ? null : CHECK_STATES[n.check]), {
    message: "a case's text is the fixed one of its state",
  });

const CheckCountsSchema = z
  .strictObject({
    found: count,
    shown: count,
    not_shown: count,
    void: count,
    undecided: count,
    no_link: count,
    page_check: count,
    cut: count,
  })
  .refine(
    (c) => c.found === c.shown + c.not_shown + c.void + c.undecided + c.no_link + c.page_check + c.cut,
    { message: "every row found is counted once" },
  );

/** The state the counts give (evidence_answer._check_state). */
export function checkStateOf(counts: CheckCounts): CheckState {
  if (counts.found === 0) return "nothing_found";
  return counts.void + counts.undecided + counts.no_link + counts.page_check + counts.cut ? "incomplete" : "complete";
}

const CheckSchema = z
  .strictObject({ state: checkState, text: z.string(), counts: CheckCountsSchema.nullable() })
  .refine((c) => c.text === CHECK_STATES[c.state], { message: "a check's text is the fixed one of its state" })
  .refine((c) => (c.counts === null) === (c.state === "not_checked"), { message: "a searched target has its counts" })
  .refine((c) => c.counts === null || checkStateOf(c.counts) === c.state, { message: "the state its counts give" });

const ElementSchema = z.discriminatedUnion("kind", [
  ValueCardSchema,
  NewCardSchema,
  TextCardSchema,
  CommentaryCardSchema,
  NoticeSchema,
]);

const SearchInfoSchema = z.strictObject({
  way: z.literal(SEARCH_WAY),
  state: z.enum(["ausstehend", "ausgeführt", "nicht ermittelt"]),
  index_schema: z.string().nullable(),
  index_revision: count.nullable(),
  runs: z.array(
    z.strictObject({
      positions: z.array(code).min(1).max(2),
      ranks: z.array(z.strictObject({ rank: z.number().int().positive(), passage_id: z.string() })).max(10),
    }),
  ),
});

const whole = (pattern: string, text: string) => new RegExp("^(?:" + pattern + ")$").test(text);

const StatementSchema = z
  .strictObject({
    form: z.enum(Object.keys(STATEMENT_FORMS) as [StatementForm, ...StatementForm[]]),
    positions: z.array(code).min(1).max(2),
    text: z.string(),
    label: z.literal("berechnet").nullable(),
    approvals: z.array(z.string()),
    sources: z.array(SourceRefSchema).min(1),
    frozen: FrozenRecordsSchema,
    column: z.string().optional(),
    heading: z.string().optional(),
    before: z.string().optional(),
    after: z.string().optional(),
    note: FileNoteSchema.optional(),
    form_approval: z.string().min(1).optional(),
  })
  .refine((s) => (s.heading === undefined ? whole(STATEMENT_FORMS[s.form], s.text) : s.text.trim() !== ""), {
    message: "a statement's text is the fixed form of its kind",
  })
  .refine(
    (s) =>
      s.heading === undefined
        ? s.form !== "new_position_columns"
        : (s.form === "position_set" || s.form === "new_position_columns") && whole(STATEMENT_HEADINGS[s.form], s.heading),
    { message: "an official text, and only that, stands under a heading of its form" },
  )
  .refine((s) => (s.label !== null) === (COMPUTED_FORMS.includes(s.form) && s.heading === undefined), {
    message: "a computed statement, and no other, says that it is computed",
  })
  .refine((s) => (s.form === "reference_edition" ? s.before === EDITION.before && s.after === EDITION.after : (s.before ?? s.after) === undefined), {
    message: "a new edition names the earlier and the later one",
  })
  .refine((s) => s.note === undefined || (s.form === "sr_number" && s.note.code !== "contents_only"), {
    message: "a note about the files stands with the correction it is about",
  })
  .refine((s) => (s.form_approval !== undefined) === APPROVED_FORMS.includes(s.form), {
    message: "a statement of an approved form names that approval, and no other does",
  })
  .refine((s) => new Set(s.approvals).size >= (FORM_APPROVALS[s.form] ?? Number(s.text.startsWith("Ab dem "))), {
    message: "a statement names every approved sentence it rests on",
  });

const OverviewSchema = z.strictObject({
  names: z.array(z.strictObject({ position: code, text: z.string().min(1), sources: z.array(SourceRefSchema) })).max(2),
  statements: z.array(StatementSchema),
});

const AnswerSchema = z.strictObject({
  schema: z.literal(EVIDENCE_SCHEMA),
  answer_id: z.string().regex(ANSWER_ID),
  revision: z.number().int().positive(),
  created_at: z.string(),
  mode: z.enum(["Mock", "Wiedergabe", "LIVE"]),
  model: z.literal(NO_MODEL),
  question: z.strictObject({
    positions: z.array(code).min(1).max(2),
    from_edition: edition,
    to_edition: edition,
    comparison_key: sha,
  }),
  search: SearchInfoSchema,
  overview: OverviewSchema.nullable(),
  positions: z.array(
    z.strictObject({
      position: code,
      current: z.boolean(),
      elements: z.array(ElementSchema),
      check: CheckSchema.nullable(),
    }),
  ),
  pair: z
    .strictObject({ positions: z.array(code), elements: z.array(ElementSchema), check: CheckSchema.nullable() })
    .nullable(),
  notices: z.array(NoticeSchema),
});

export const EvidenceAnswerSchema: z.ZodType<EvidenceAnswer> = AnswerSchema.refine(
  (a) => {
    const shown = new Set(
      [...a.positions, ...(a.pair ? [a.pair] : [])].flatMap((b) =>
        b.elements.flatMap((e) => (e.kind === "commentary" ? [e.approval] : [])),
      ),
    );
    return (a.overview?.statements ?? []).every((s) => s.approvals.every((id) => shown.has(id)));
  },
  { message: "a statement rests only on sentences this answer shows" },
)
  .refine((a) => (a.overview?.statements ?? []).every((s) => !APPROVED_FORMS.includes(s.form) || derived(s, a.positions)), {
    message: "a statement of a form is the one the cards of its answer give",
  })
  .refine(
    (a) =>
      a.positions.every((b) =>
        b.elements.every((e, i) => {
          if (e.kind !== "commentary" || !e.list_text) return true;
          const above = b.elements[i - 1];
          return above?.kind === "text" && above.column === e.list_text.column && above.to_text === e.list_text.text;
        }),
      ),
    { message: "a sentence with an official text stands under the card of that text" },
  );

/** «1525.00, 1526.00 und 1779.00» (evidence_forms.listed). */
const listed = (codes: string[]) => (codes.length > 1 ? codes.slice(0, -1).join(", ") + " und " + codes.at(-1) : codes[0]);

/** What the card of a statement says of it, checked once more here: the numbers of the sets, the number of the changed item,
 * the condition of a rule, the percentage of the table, the official text itself. */
function derived(s: Statement, blocks: PositionBlock[]): boolean {
  const elements = blocks.find((b) => b.position === s.positions[0])?.elements ?? [];
  if (s.note && elements.some((e) => e.kind === "notice" && e.code === s.note?.code)) return false; // it is shown once
  if (s.form === "new_position_columns") return elements.some((e) => e.kind === "new");
  if (s.form === "percent_of_commentary") {
    const value = elements.find((e) => e.kind === "value");
    const rows = elements.flatMap((e) => (e.kind === "commentary" && e.table && s.approvals.includes(e.approval) ? [e.table.row] : []));
    const rounded = /gerundet (\S+)\.$|ergibt (\S+) Taxpunkte\.$/.exec(s.text);
    return value !== undefined && rows.length === 1 && s.text.includes(` um ${rows[0][2]} %.`) && (rounded?.[1] ?? rounded?.[2]) === value.to_value;
  }
  const card = elements.find((e): e is TextCard => e.kind === "text" && e.column === s.column);
  if (!card) return false;
  if (s.heading !== undefined) return card.from_text.trim() === "" && card.to_text === s.text;
  if (s.form === "position_set") {
    const sets = card.difference.sets;
    if (!sets || sets.removed.length || !sets.added.length) return false;
    const kept = sets.kept.length ? `Unverändert nicht kumulierbar mit ${listed(sets.kept)}.` : "Vorher stand in der Spalte «Kumulierbarkeit» nichts.";
    return s.text.endsWith(` neu nicht kumulierbar mit ${listed(sets.added)}. ${kept}`);
  }
  if (s.form === "cumulation_limit" || s.form === "language_workbook_only") return true;
  if (s.form === "reference_edition") {
    const conditional = /^\s*(?:\d{1,2}\.\s*)?Bei Durchführung/.test(card.item?.after ?? card.to_text);
    if (conditional !== s.text.includes("für die Hochdurchsatz-Sequenzierung")) return false;
  }
  return (/Ziffer (\d+)/.exec(s.text)?.[1] ?? undefined) === card.item?.number;
}

/** A statement's text in parts, every second one an official value: the numbers its form takes over ("von",
 * "auf", "bei", "mit", "vorher", "neu", "+"). What the server computed ("um 5.0", "CHF 81") stays plain text. */
const OFFICIAL_VALUE = new RegExp(String.raw`((?<=(?:\b(?:von|auf|bei|mit|vorher|neu)|\+) )${POINTS})`);
export const statementParts = (text: string) => text.split(OFFICIAL_VALUE);

/** The answer, or null when the response is not an evidence answer of this schema. */
export function parseEvidenceAnswer(raw: unknown): EvidenceAnswer | null {
  const parsed = EvidenceAnswerSchema.safeParse(raw);
  return parsed.success ? parsed.data : null;
}

/** The answer is one to the question asked: the same comparison and the same positions (the
 * server sorts them: a swapped order is the same question). */
export function answersQuestion(answer: EvidenceAnswer, comparison: string, positions: string[]): boolean {
  const asked = [...positions].sort();
  const got = [...answer.question.positions].sort();
  return (
    answer.question.comparison_key === comparison &&
    asked.length === got.length &&
    asked.every((p, i) => p === got[i])
  );
}

/** A later revision of the answer on screen: the same answer_id and a higher revision. */
export function replaces(current: EvidenceAnswer | null, next: EvidenceAnswer): boolean {
  return current !== null && next.answer_id === current.answer_id && next.revision > current.revision;
}

/* ----------------------------------------------------------------------------------------------
 * What the page offers and the fixed texts it shows
 * -------------------------------------------------------------------------------------------- */

export interface Selection {
  id: string;
  label: string;
  positions: string[];
}

/** Every changed position of a comparison as a question (evidence_questions.py): the groups by what changed, and
 * the note on the one position whose correction the comparison does not hold. */
export const QUESTIONS_SCHEMA = "evidence-questions/1";
export interface QuestionList {
  schema: typeof QUESTIONS_SCHEMA;
  comparison_key: string;
  count: number;
  groups: { label: string; positions: { code: string; designation: string }[] }[];
  note: { position: string; text: string; sources: SourceRef[] } | null;
}

const QuestionListSchema: z.ZodType<QuestionList> = z
  .strictObject({
    schema: z.literal(QUESTIONS_SCHEMA),
    comparison_key: sha,
    count,
    groups: z.array(
      z.strictObject({
        label: z.string().min(1),
        positions: z.array(z.strictObject({ code, designation: z.string() })).min(1),
      }),
    ),
    note: z.strictObject({ position: code, text: z.string().min(1), sources: z.array(SourceRefSchema).min(1) }).nullable(),
  })
  .refine((l) => l.groups.reduce((n, g) => n + g.positions.length, 0) === l.count, { message: "every position is in one group" });

export function parseQuestionList(raw: unknown): QuestionList | null {
  const parsed = QuestionListSchema.safeParse(raw);
  return parsed.success ? parsed.data : null;
}

/** The groups with the positions whose number or designation holds every word of the search, in any case. */
export function searchQuestions(list: QuestionList, search: string): QuestionList["groups"] {
  const wanted = search.toLocaleLowerCase("de-CH").split(/\s+/).filter(Boolean);
  const hit = (p: { code: string; designation: string }) => {
    const text = `${p.code} ${p.designation}`.toLocaleLowerCase("de-CH");
    return wanted.every((w) => text.includes(w));
  };
  return list.groups.map((g) => ({ ...g, positions: g.positions.filter(hit) })).filter((g) => g.positions.length > 0);
}

/** The closed parts of a card: the whole texts where only their changed item stands open, and what else the row of a new
 * position holds. */
export const WHOLE_TEXTS = "Ganzer Wortlaut beider Fassungen";
export const ROW_CELLS = "Weitere Angaben aus der Zeile der Analysenliste";
/** Over the two editions of a document the list refers to. */
export const EARLIER = "Bisher";
export const LATER = "Neu";

const ONE_LINE = 90;
/** A designation short enough for one line: the workbook's own words, cut at a word. */
export function shortDesignation(designation: string): string {
  if (designation.length <= ONE_LINE) return designation;
  return designation.slice(0, designation.lastIndexOf(" ", ONE_LINE)) + " …";
}
/** Beyond this length a designation is a list of criteria, no heading: it begins the card, whole in a closed part. */
export const LONG_NAME = 200;
export const WHOLE_NAME = "Ganze Bezeichnung";

/** Beside a question outside the six: what of the two model steps has been measured, and on what. */
export const NOT_MEASURED =
  "Der Suchentscheid ist an sechs Fragen gemessen, die Reihenfolge des Modells an drei davon geprüft. Diese Frage gehört nicht dazu.";

/** The six prepared questions of the product page. */
export const SELECTIONS: Selection[] = [
  { id: "pair-a", label: "4700.00 Auftragstaxe + 1368.00 Neugeborenen-Screening", positions: ["4700.00", "1368.00"] },
  { id: "pair-b", label: "1012.00 ABO/RH1 (D)-Antigen, Kontrolle + 1745.00 Verträglichkeitsprobe nach Type and Screen", positions: ["1012.00", "1745.00"] },
  { id: "4700.00", label: "4700.00 Auftragstaxe", positions: ["4700.00"] },
  { id: "1368.00", label: "1368.00 Neugeborenen-Screening", positions: ["1368.00"] },
  { id: "1012.00", label: "1012.00 ABO/RH1 (D)-Antigen, Kontrolle", positions: ["1012.00"] },
  { id: "1745.00", label: "1745.00 Verträglichkeitsprobe nach Type and Screen", positions: ["1745.00"] },
];

/** The fixed title of a failed request, by its status: an upstream problem's own title or detail
 * is never shown on this page. Status 0: no answer at all (network, timeout). */
export const PROBLEM_TITLES: Record<number, string> = {
  0: "Analyst-Dienst nicht erreichbar",
  400: "Anfrage ungültig",
  403: "Anfrage abgelehnt",
  404: "Antwort unbekannt",
  409: "Gespeicherter Stand passt nicht",
  422: "Anfrage ungültig",
  500: "Fehler im Analyst-Dienst",
  502: "Analyst-Dienst nicht erreichbar",
  503: "Analyst-Dienst nicht bereit",
};
export const PROBLEM_FALLBACK = "Antwort nicht verfügbar";

export function problemTitle(status: number): string {
  return PROBLEM_TITLES[status] ?? PROBLEM_FALLBACK;
}

/** Shown in place of a response that is not an evidence answer of this schema, or not one to
 * the question asked. */
export const UNREADABLE = "Antwort nicht lesbar: sie entspricht nicht dem Format evidence-answer/1 und wird nicht gezeigt";

/** Shown in place of a list of questions that is not one of its schema. */
export const UNREADABLE_LIST = "nicht lesbar, sie wird nicht gezeigt";

/** Before a sentence's place in the simple search (evidence_answer.SEARCH_K passages): the values
 * after it are the answer's own (Found). */
export const FOUND_LABEL = "Unter den ersten zehn Suchtreffern";
/** The same label as the page showed it on 20 December 2026: a stored answer keeps it. */
export const STORED_FOUND_LABEL = "Von der Suche gefunden";

/** The overview at the top of a live answer: its heading and what its statements are. */
export const OVERVIEW_HEADING = "Auf einen Blick";
export const OVERVIEW_NOTE =
  "Nach festen Regeln zusammengestellt, ohne Modell. Jede Angabe stammt aus den amtlichen Werten oder aus einem Satz des Kommentars, der weiter unten ganz steht.";
/** The closed parts of a live answer. The history can hold a reservation of the BAG: its line says so while
 * it is closed. */
export const HISTORY_CLOSED = "Eingeklappt.";
export const HISTORY_NOTE = "Auch Vorbehalte des BAG können hier stehen.";
export const PROOF_HEADING = "Zuordnung und Suche";

/** Under a quoted list of the commentary in a live answer: it is approved and shown whole. */
export const LIST_NOTE = "Ganze Aufzählung des Kommentars: Nicht jeder Punkt muss die gefragte Position betreffen.";
/** A quoted sentence that is a list holds the bullets its page prints (evidence_cut.py). */
export function isList(text: string): boolean {
  return text.includes("•");
}
