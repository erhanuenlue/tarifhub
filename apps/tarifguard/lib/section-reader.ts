import { longDate } from "@/lib/analyst";
import committed from "@/lib/section-reader.json";

/** What the author found for a sentence shown as a reason of one change (reasonMark). */
export type Mark = "confirmed" | "not_the_reason" | "not_approved";

/**
 * What the author's judgements say about the section reading: of the sentences shown as a reason for
 * the ten changes judged on 24 December 2026, how many were confirmed, and beside each judged
 * sentence what he found. Numbers and marks are read from committed evidence
 * (tests/section-reader-source.ts names the files) into lib/section-reader.json, which a unit test
 * keeps equal to those files; nothing here is typed by hand.
 */
export interface SectionReaderResult {
  sources: { path: string; sha256: string }[];
  judged_on: string;
  changes: number;
  shown: number;
  confirmed: number;
  /** How many positions the changes have that show a sentence he did not confirm. */
  not_confirmed_positions: number;
  /** Per change of the judged comparison: its positions and, for every sentence shown there as a reason
   * ("2.4/S3"), what he found. The change goes by its positions and not by its ID, because the API
   * recognises the judged reading by its content, which leaves the ID out (judged_reading.py). */
  marks: { positions: string[]; sentences: Record<string, Mark> }[];
  /** The console's labels as the rule fixed them before the answers (rule.md). */
  labels: { role: string; status: string };
}

// through unknown, because TypeScript reads the sentences of each change as keys of their own type; the unit test compares
export const SECTION_READER = committed as unknown as SectionReaderResult;

export const MARK_TEXTS: Record<Mark, string> = {
  confirmed: "Vom Autor geprüft: Grund bestätigt",
  not_the_reason: "Vom Autor geprüft: nicht der Grund dieser Änderung",
  not_approved: "Vom Autor für diese Position nicht freigegeben",
};

/**
 * What the author found for one sentence shown as a reason at a position, or nothing: beside another
 * reading than the judged one, and for a sentence nobody judged, no mark may stand.
 */
export function reasonMark(
  judged: boolean | undefined,
  position: string,
  quote: { section: string; sid: string },
  r: SectionReaderResult = SECTION_READER,
): Mark | undefined {
  if (judged !== true) return undefined;
  const sentence = `${quote.section}/${quote.sid}`;
  return r.marks.find((m) => m.positions.includes(position) && sentence in m.sentences)?.sentences[sentence];
}

/**
 * Whether the author judged the sentences shown as a reason at a position and confirmed none of
 * them. `only` narrows it to the sentences of one change.
 */
export function unconfirmed(
  judged: boolean | undefined,
  position: string,
  only?: { section: string; sid: string }[],
  r: SectionReaderResult = SECTION_READER,
): boolean {
  if (judged !== true) return false;
  const marks = only
    ? only.map((quote) => reasonMark(judged, position, quote, r))
    : r.marks.filter((m) => m.positions.includes(position)).flatMap((m) => Object.values(m.sentences));
  return marks.length > 0 && marks.every((mark) => mark !== undefined && mark !== "confirmed");
}

/**
 * The sentence under a reading. `judged` is the API's answer for the whole stored comparison, by its
 * content: the same comparison key can hold another reading, and beside that one no count stands.
 */
export function judgedText(judged: boolean | undefined, r: SectionReaderResult = SECTION_READER): string {
  if (judged !== true) return "Für diesen Vergleich nicht geprüft.";
  return (
    `Geprüft am ${longDate(r.judged_on)}: Bei ${r.changes} Änderungen dieses Vergleichs hat der Autor ` +
    `${r.confirmed} der ${r.shown} als Grund gezeigten Sätze bestätigt. ` +
    `Die anderen ${r.shown - r.confirmed} betreffen ${r.not_confirmed_positions} Positionen und sind dort gekennzeichnet.`
  );
}
