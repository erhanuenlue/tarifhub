import { z } from "zod";

import { longDate } from "@/lib/analyst";
import { BAG_CODE, type SourceRef, SourceRefSchema } from "@/lib/evidence";

/**
 * Where the BAG's workbook and its PDF of the list do not say the same of a position, and the one general change of the list
 * (GET /api/v1/comparisons/{key}/list-check, tools/commentary_rag/list_check.py). The server compares, the console draws: nothing
 * here decides what differs, and nothing of it is part of an evidence answer. The German texts are the ones Erhan confirmed on
 * 25 December 2026, word for word; code fills in only the column, the cell, the page, the position and the number.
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
  edition: string;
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

const General = z.strictObject({ text: z.string().min(1), source: SourceRefSchema.refine((s) => s.page !== null) });
const ListCheckSchema: z.ZodType<ListCheck> = z.strictObject({
  schema: z.literal(LIST_CHECK_SCHEMA),
  comparison_key: z.string().regex(/^[0-9a-f]{64}$/),
  edition: z.string().regex(/^\d{4}-\d{2}-\d{2}$/),
  positions: z.array(PositionSchema),
  general_change: z.strictObject({ changed: Page, before: General, after: General, commentary: General }).nullable(),
});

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
    edition: "",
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
export const GENERAL_LINE = "Auch geändert: ein Verweis in den Einleitenden Bemerkungen der Liste";
export const generalSentence = (changed: number) =>
  `Dieser Verweis gehört zu keiner Position und zählt darum nicht zu den ${changed} geänderten Positionen.`;
export const inEdition = ({ text, source }: GeneralPlace) => `Fassung ${longDate(source.edition)} (PDF, Seite ${source.page}): «${text}»`;
export const inCommentary = ({ text, source }: GeneralPlace) => `Kommentar des BAG, Abschnitt 4.2, Seite ${source.page}: «${text}»`;
