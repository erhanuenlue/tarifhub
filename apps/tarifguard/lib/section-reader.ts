import { longDate } from "@/lib/analyst";
import committed from "@/lib/section-reader.json";

/**
 * What the author's judgement of 24 December 2026 says about the section reading: of the sentences
 * shown as a reason for the ten changes judged, how many were confirmed. The numbers are read from
 * committed evidence (tests/section-reader-source.ts names the files) into lib/section-reader.json,
 * which a unit test keeps equal to those files; nothing here is typed by hand.
 */
export interface SectionReaderResult {
  sources: { path: string; sha256: string }[];
  judged_on: string;
  changes: number;
  shown: number;
  confirmed: number;
  /** The console's labels as the rule fixed them before the answers (rule.md). */
  labels: { role: string; status: string };
}

export const SECTION_READER: SectionReaderResult = committed;

/**
 * The sentence under a reading. `judged` is the API's answer for the whole stored comparison, by its
 * content: the same comparison key can hold another reading, and beside that one no count stands.
 */
export function judgedText(judged: boolean | undefined, r: SectionReaderResult = SECTION_READER): string {
  if (judged !== true) return "Für diesen Vergleich nicht geprüft.";
  return (
    `Geprüft am ${longDate(r.judged_on)}: Bei ${r.changes} Änderungen dieses Vergleichs hat der Autor ` +
    `${r.confirmed} der ${r.shown} als Grund gezeigten Sätze bestätigt.`
  );
}
