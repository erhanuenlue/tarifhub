"use client";

import { type ReactNode, useId, useState } from "react";

/** The words of an answer a layperson cannot know, each with one short explanation (wording seen by Erhan before it went on
 * the page). Sources: Auftragstaxe, the limitation and the remarks of position 4700.00 in the Analysenliste of 1 July 2026;
 * Evaluation, the BAG's page on medical benefits and the limitation of 1368.00; transAL-2, the BAG's page on the project. */
export const TERMS = {
  Auftragstaxe: "Auftragstaxe: Betrag, den ein Labor einmal pro Auftrag und Tag verrechnet, zusätzlich zu den Analysen.",
  Evaluation: "In Evaluation: vorläufig und befristet, der endgültige Entscheid kommt später.",
  "transAL-2": "transAL-2: Projekt des Bundesamts für Gesundheit, das die Tarife fast aller Laboranalysen neu berechnet.",
  Freigabebogen:
    "Freigabebogen: Liste der Sätze aus dem Kommentar des BAG zu dieser Frage. Die Antwort zeigt nur Sätze, die der Autor darin freigegeben hat.",
} as const;
type Term = keyof typeof TERMS;

const NAMES = Object.keys(TERMS) as Term[];
/** Each word as a text prints it, with the ending of its case: «Stand des Freigabebogens». */
const WORDS = new RegExp(`((?:${NAMES.join("|")})(?:s|n)?(?![\\p{L}\\d]))`, "u");

/** `mark` draws a text with each of these words as a button, the text itself unchanged; `note` is the explanation of the word
 * that was pressed, to stand directly under it. One is open at a time, a second press closes it. */
export function useTerms(): { mark: (text: string) => ReactNode; note: ReactNode } {
  const [open, setOpen] = useState<Term | null>(null);
  const id = useId();
  const mark = (text: string) =>
    text.split(WORDS).map((part, i) => {
      const term = i % 2 ? NAMES.find((n) => part.startsWith(n)) : undefined;
      if (!term) return part;
      return (
        <button
          key={i}
          type="button"
          className="cursor-help underline decoration-dotted underline-offset-4"
          aria-expanded={open === term}
          aria-controls={open === term ? id : undefined}
          onClick={() => setOpen(open === term ? null : term)}
          data-testid="term"
          data-term={term}
        >
          {part}
        </button>
      );
    });
  const note = open ? (
    <p id={id} className="rounded-md bg-sky-tint px-3 py-2 text-sm font-normal text-body" data-testid="term-note">
      {TERMS[open]}
    </p>
  ) : null;
  return { mark, note };
}
