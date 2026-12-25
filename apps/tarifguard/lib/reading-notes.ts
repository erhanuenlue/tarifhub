import { z } from "zod";

import { BAG_CODE, type EvidenceAnswer, type SourceRef, SourceRefSchema } from "@/lib/evidence";

/**
 * The reading notes below an evidence answer (GET /api/v1/comparisons/{key}/reading-notes, tools/commentary_rag/reading_notes.py):
 * what a quoted sentence of the BAG refers to where the answer does not show it. The texts are Erhan's and come from the server's
 * one file; the console writes none and draws a note only while the answer on screen shows the sentences it speaks of.
 */
export const READING_NOTES_SCHEMA = "reading-notes/1";

/** A sentence of the answer the note speaks of: its place in the stored commentary, and the heading it has to stand under. */
export interface ShownSentence {
  passage_id: string;
  start: number;
  end: number;
  sha256: string;
  under: string | null;
}
export interface ReadingNote {
  id: string;
  position: string;
  lead: string;
  quote: string | null;
  after: string | null;
  shown: ShownSentence[];
  sources: { where: string; source: SourceRef }[];
}
export interface ReadingNotes {
  schema: typeof READING_NOTES_SCHEMA;
  comparison_key: string;
  positions: string[];
  heading: string;
  line: string;
  notes: ReadingNote[];
}

const said = z.string().min(1);
const place = z.number().int().nonnegative();
const ReadingNotesSchema: z.ZodType<ReadingNotes> = z.strictObject({
  schema: z.literal(READING_NOTES_SCHEMA),
  comparison_key: z.string().regex(/^[0-9a-f]{64}$/),
  positions: z.array(z.string().regex(BAG_CODE)).min(1).max(2),
  heading: said,
  line: said,
  notes: z.array(
    z.strictObject({
      id: said,
      position: z.string().regex(BAG_CODE),
      lead: said,
      quote: said.nullable(),
      after: said.nullable(),
      shown: z
        .array(z.strictObject({ passage_id: said, start: place, end: place, sha256: z.string().regex(/^[0-9a-f]{64}$/), under: said.nullable() }))
        .min(1),
      sources: z.array(z.strictObject({ where: said, source: SourceRefSchema.refine((s) => s.kind === "commentary_pdf") })).min(1),
    }),
  ),
});

/** The response, or null when it is not one of this schema, or not one to exactly these positions of this comparison. */
export function parseReadingNotes(raw: unknown, comparison: string, positions: string[]): ReadingNotes | null {
  const parsed = ReadingNotesSchema.safeParse(raw);
  if (!parsed.success || parsed.data.comparison_key !== comparison) return null;
  return parsed.data.positions.join() === [...positions].sort().join() ? parsed.data : null;
}

/** The notes whose sentences the answer on screen shows at their position: a revision that lost one loses its note as well. */
export function notesOf(notes: ReadingNotes, answer: EvidenceAnswer): ReadingNote[] {
  const shows = (position: string, s: ShownSentence) =>
    answer.positions
      .filter((b) => b.position === position)
      .flatMap((b) => b.elements)
      .some(
        (e) =>
          e.kind === "commentary" &&
          (s.under === null || e.role_heading === s.under) &&
          e.segments.some((x) => x.passage_id === s.passage_id && x.start === s.start && x.end === s.end && x.sha256 === s.sha256),
      );
  return notes.notes.filter((n) => n.shown.every((s) => shows(n.position, s)));
}
