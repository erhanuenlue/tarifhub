import { z } from "zod";

import { longDate } from "@/lib/analyst";
import { BAG_CODE, type SourceRef, SourceRefSchema } from "@/lib/evidence";

/**
 * What the BAG's official files prove of a position number between the two editions, where the workbook and the PDF of the later one
 * do not say the same of it, and the one general change of the list (GET /api/v1/comparisons/{key}/list-check,
 * tools/commentary_rag/list_check.py). The server compares, the console draws: nothing here decides what differs or is unchanged,
 * and nothing of it is part of an evidence answer. The German texts are the ones Erhan confirmed on 25 December 2026, word for
 * word; code fills in only the column, the cell, the page, the position with its name, its tax points and the dates.
 */
export const LIST_CHECK_SCHEMA = "list-check/1";
export const NOT_COMPARED = "nicht verglichen";
/** The tax points and the eight text columns, as the workbook names them (list_check.COLUMNS). */
export const LIST_COLUMNS = [
  "TP", "Bezeichnung", "Analysentechnik", "Probenmaterial", "Resultat", "Anwendungen pro Primärprobe", "Kumulierbarkeit", "Limitationen", "Bemerkungen",
] as const;

/** A stretch of a text, verbatim, and whether it is a word that differs. */
export interface ListPart {
  text: string;
  differs: boolean;
}
/** Where one file differs: its words with a few around them, cut where the text goes on, and the original they open in. */
export interface ListPlace {
  source: SourceRef;
  cut_before: boolean;
  windows: ListPart[][];
  cut_after: boolean;
}
export interface ListColumn {
  column: (typeof LIST_COLUMNS)[number];
  workbook: { text: string; whole: ListPart[]; places: ListPlace[] };
  pdf: { text: string; pages: number[]; whole: ListPart[]; places: ListPlace[] };
}
export interface ListPosition {
  position: string;
  state: "verglichen" | typeof NOT_COMPARED;
  columns: ListColumn[];
}
export const UNCHANGED = "unverändert";
export const NOWHERE = "nicht in der Liste";
export const NOT_CHECKABLE = "nicht prüfbar";
export const NO_POSITION = "keine Position";
export const OPEN = "offen";
/** The states of a number (list_check.status). For the others no sentence is written: a changed position has its answer, and one
 * changed in the PDF alone its note. */
const STATES = [UNCHANGED, NOWHERE, NOT_CHECKABLE, NO_POSITION, OPEN, "geändert", "neu", "gestrichen", "nur im PDF geändert"] as const;
export interface NumberStatus {
  position: string;
  state: (typeof STATES)[number];
  designation: string | null;
  tax_points: string | null;
  sources: SourceRef[];
  /** Of a number that is no position: at which positions both editions print it, and in which column. «TP» is the printed tax points
   * of the PDF, a text column is the workbook's. */
  stands_at: { positions: string[]; column: (typeof LIST_COLUMNS)[number] } | null;
}
export interface GeneralPlace {
  text: string;
  source: SourceRef;
}
export interface GeneralChange {
  changed: number;
  before: GeneralPlace;
  after: GeneralPlace;
  commentary: GeneralPlace;
}
export interface ListCheck {
  schema: typeof LIST_CHECK_SCHEMA;
  comparison_key: string;
  from_edition: string;
  edition: string;
  status: NumberStatus[];
  positions: ListPosition[];
  general_change: GeneralChange | null;
}

const Parts = z.array(z.strictObject({ text: z.string().min(1), differs: z.boolean() }));
const joined = (parts: ListPart[]) => parts.map((p) => p.text).join("");
const Place = z.strictObject({ source: SourceRefSchema, cut_before: z.boolean(), windows: z.array(Parts.min(1)), cut_after: z.boolean() });
const side = { text: z.string(), whole: Parts, places: z.array(Place).min(1) };
const holds = (s: { text: string; whole: ListPart[]; places: ListPlace[] }) =>
  joined(s.whole) === s.text && s.places.every((p) => p.windows.every((w) => s.text.includes(joined(w))));
const Page = z.number().int().positive();

const PositionSchema = z
  .strictObject({
    position: z.string().regex(BAG_CODE),
    state: z.enum(["verglichen", NOT_COMPARED]),
    columns: z.array(
      z.strictObject({
        column: z.enum(LIST_COLUMNS),
        workbook: z.strictObject(side).refine(holds, { message: "each place is a stretch of the cell's text" }),
        pdf: z.strictObject({ ...side, pages: z.array(Page).min(1) }).refine(holds, { message: "each place is a stretch of the printed text" }),
      }),
    ),
  })
  .refine((p) => p.state === "verglichen" || p.columns.length === 0, { message: "of a position not compared nothing is claimed" })
  .refine(
    (p) =>
      p.columns.every(
        (c) =>
          c.workbook.places.every((x) => x.source.kind === "full_list_xlsx" && x.source.mode === "cells" && x.source.position === p.position) &&
          c.pdf.places.every((x) => x.source.kind === "full_list_pdf" && x.source.page !== null),
      ),
    { message: "each place opens in its own file" },
  );

const StatusSchema = z
  .strictObject({
    position: z.string().regex(BAG_CODE),
    state: z.enum(STATES),
    designation: z.string().min(1).nullable(),
    tax_points: z.string().regex(/^\d+(\.\d+)?$/).nullable(),
    sources: z.array(SourceRefSchema),
    stands_at: z.strictObject({ positions: z.array(z.string().regex(BAG_CODE)).min(1).max(2), column: z.enum(LIST_COLUMNS) }).nullable(),
  })
  .refine((s) => s.state !== UNCHANGED || (s.designation !== null && s.tax_points !== null && s.sources.length === 4), {
    message: "an unchanged position has its name, its tax points and its four places",
  })
  .refine((s) => ![NOWHERE, NOT_CHECKABLE, OPEN].includes(s.state) || s.sources.length === 0, {
    message: "nothing is shown of what is in no file, was not read or is not proven",
  })
  .refine((s) => (s.state === NO_POSITION) === (s.stands_at !== null) && (s.stands_at === null || (s.designation === null && s.tax_points === null)), {
    message: "a number that is no position says where it stands, and has no name and no tax points of its own",
  });
/** An unchanged position is proven in both files of both editions, the earlier first; a number that is no position has a link to
 * each place that prints it, in one file of both editions. */
const inBothEditions = (check: { from_edition: string; edition: string; status: NumberStatus[] }) => {
  const both = [check.from_edition, check.edition];
  return check.status.every(({ position, state, sources, stands_at }) => {
    if (state === UNCHANGED)
      return sources.map((x) => `${x.edition} ${x.kind}`).join() === both.flatMap((e) => [`${e} full_list_xlsx`, `${e} full_list_pdf`]).join();
    if (!stands_at) return true;
    const printed = stands_at.column === "TP";
    const place = (x: SourceRef) => `${x.edition} ${x.kind} ${printed ? x.find.join() : x.position}`;
    return (
      new Set([position, ...stands_at.positions]).size === stands_at.positions.length + 1 &&
      sources.map(place).join() ===
        both.flatMap((e) => stands_at.positions.map((p) => (printed ? `${e} full_list_pdf ${position}` : `${e} full_list_xlsx ${p}`))).join()
    );
  });
};

const General = z.strictObject({ text: z.string().min(1), source: SourceRefSchema.refine((s) => s.page !== null) });
const Edition = z.string().regex(/^\d{4}-\d{2}-\d{2}$/);
const ListCheckSchema: z.ZodType<ListCheck> = z
  .strictObject({
    schema: z.literal(LIST_CHECK_SCHEMA),
    comparison_key: z.string().regex(/^[0-9a-f]{64}$/),
    from_edition: Edition,
    edition: Edition,
    status: z.array(StatusSchema),
    positions: z.array(PositionSchema),
    general_change: z.strictObject({ changed: Page, before: General, after: General, commentary: General }).nullable(),
  })
  .refine(inBothEditions, { message: "what is said of both editions opens in both" });

/** The response, or null when it is not one of this schema, or not one to exactly these positions of this comparison. */
export function parseListCheck(raw: unknown, comparison: string, positions: string[]): ListCheck | null {
  const parsed = ListCheckSchema.safeParse(raw);
  if (!parsed.success || parsed.data.comparison_key !== comparison) return null;
  return parsed.data.positions.map((p) => p.position).join() === positions.join() ? parsed.data : null;
}

/** What stands in place of a response that did not come or cannot be read: nothing was compared, and the page says so. */
export function notComparedAll(comparison: string, positions: string[]): ListCheck {
  return {
    schema: LIST_CHECK_SCHEMA,
    comparison_key: comparison,
    from_edition: "",
    edition: "",
    status: [],
    positions: positions.map((position) => ({ position, state: NOT_COMPARED, columns: [] })),
    general_change: null,
  };
}

export const NOTICE_HEADING = "Excel-Datei und PDF sind hier nicht wortgleich";
export const noticeSentence = (edition: string, column: string) =>
  `In der Fassung vom ${longDate(edition)} ist der Wortlaut der Spalte «${column}» in der Excel-Datei und im PDF nicht gleich. ` +
  "TarifHub zeigt beide Stellen und entscheidet nicht, welche gilt.";
export const inCell = (cells: string[]) => `Excel-Datei, Zelle ${cells.join(", ")}`;
export const onPages = (pages: number[]) => `PDF, Seite ${pages.join(" und ")}`;
export const WHOLE_LIST_TEXTS = "Beide Texte ganz anzeigen";
export const NOTICE_SCOPE =
  "Verglichen werden der Tarif und acht Textspalten, nicht die Ja/Nein-Spalten. Leerzeichen, Satzzeichen sowie Gross- und Kleinschreibung zählen nicht als Unterschied.";
export const notCompared = (position: string) => `Excel-Datei und PDF der Position ${position} konnten nicht verglichen werden.`;
/** What stands below the count of hits for a position number that is not among the changed ones, or null where no sentence is
 * confirmed for its state. */
export function statusSentence(
  { from_edition, edition }: ListCheck,
  { position, state, designation, tax_points, stands_at }: NumberStatus,
): string | null {
  const [before, after] = [longDate(from_edition), longDate(edition)];
  if (state === UNCHANGED)
    return `${position} ${designation}: keine Änderung zwischen den Fassungen vom ${before} und vom ${after}. Der Tarif beträgt in beiden ${tax_points} Taxpunkte.`;
  if (state === NOWHERE)
    return `${position} steht in keiner der beiden Fassungen der Analysenliste (${before} und ${after}). Bitte prüfe die Nummer.`;
  if (state === NOT_CHECKABLE) return `${position} konnte nicht geprüft werden, weil eine der amtlichen Dateien nicht lesbar ist.`;
  if (state === NO_POSITION && stands_at) {
    const positions = stands_at.positions.join(" und ");
    return (
      `${position} ist in keiner der beiden Fassungen der Analysenliste (${before} und ${after}) eine Position. ` +
      (stands_at.column === "TP"
        ? `Im PDF steht «${position}» als Taxpunkte bei ${positions}.`
        : `In der Excel-Datei steht «${position}» in der Spalte «${stands_at.column}» von ${positions}, im PDF nicht.`)
    );
  }
  if (state === OPEN) return `TarifHub kann nicht belegen, ob sich bei ${position} zwischen den beiden Fassungen etwas geändert hat.`;
  return null;
}
/** What stands there when the request failed or its response cannot be read, or holds no status of this number. */
export const lookUpFailed = (position: string) => `${position} konnte gerade nicht nachgeschlagen werden. Bitte gib die Nummer nochmals ein.`;
export const STATUS_SCOPE = "Verglichen wurden die ganze Zeile der Excel-Datei und der ganze Eintrag im PDF, in beiden Fassungen.";
export const lookingUp = (position: string) => `${position} wird in den amtlichen Dateien nachgeschlagen…`;
export const GENERAL_LINE = "Auch geändert: ein Verweis in den Einleitenden Bemerkungen der Liste";
export const generalSentence = (changed: number) =>
  `Dieser Verweis gehört zu keiner Position und zählt darum nicht zu den ${changed} geänderten Positionen.`;
export const inEdition = ({ text, source }: GeneralPlace) => `Fassung ${longDate(source.edition)} (PDF, Seite ${source.page}): «${text}»`;
export const inCommentary = ({ text, source }: GeneralPlace) => `Kommentar des BAG, Abschnitt 4.2, Seite ${source.page}: «${text}»`;
