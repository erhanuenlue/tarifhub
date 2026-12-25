import { useId } from "react";

import { Sources } from "@/components/analyst/EvidenceAnswerView";
import type { EvidenceAnswer, SourceRef } from "@/lib/evidence";
import { notesOf, type ReadingNotes } from "@/lib/reading-notes";

/**
 * Below the answer and never part of it: what a quoted sentence of the BAG refers to. One heading and one line for all notes of an
 * answer. A quote stands as a quote, without a heading of the answer's cards: it is the wording of the recommendation, no reason.
 */
export function ReadingNotesView({
  notes,
  answer,
  onOpen,
}: {
  notes: ReadingNotes;
  answer: EvidenceAnswer;
  onOpen: (source: SourceRef) => void;
}) {
  const id = useId();
  const held = notesOf(notes, answer);
  if (!held.length) return null;
  return (
    <section className="space-y-4 rounded-lg border border-line bg-card p-5" lang="de" aria-labelledby={id} data-testid="reading-notes">
      <div className="space-y-1">
        <h2 id={id} className="text-base font-semibold text-navy">
          {notes.heading}
        </h2>
        <p className="text-xs text-body">{notes.line}</p>
      </div>
      {held.map((note) => (
        <div key={note.id + note.position} className="space-y-2 text-sm leading-relaxed text-body" data-testid="reading-note" data-note={note.id}>
          <p className="max-w-3xl">{note.lead}</p>
          {note.quote ? (
            <blockquote className="max-w-3xl rounded-md border-l-4 border-sky bg-bg px-3 py-2" data-testid="reading-quote">
              {note.quote}
            </blockquote>
          ) : null}
          {note.after ? <p className="max-w-3xl">{note.after}</p> : null}
          {note.sources.map(({ where, source }) => (
            <div key={where} className="space-y-1" data-testid="reading-source">
              <p className="text-xs">{where}</p>
              <Sources sources={[source]} live onOpen={onOpen} />
            </div>
          ))}
        </div>
      ))}
    </section>
  );
}
