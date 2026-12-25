import { Sources } from "@/components/analyst/EvidenceAnswerView";
import type { SourceRef } from "@/lib/evidence";
import { GENERAL_LINE, type GeneralChange, generalSentence, inCommentary, inEdition } from "@/lib/list-check";

/**
 * The one statement of the list that changed between the two editions and belongs to no position, closed below the list of
 * positions. The server gives it only while both PDFs and the commentary print these sentences at these pages
 * (tools/commentary_rag/list_check.py, general_change).
 */
export function GeneralChangeView({ change, onOpen }: { change: GeneralChange; onOpen: (source: SourceRef) => void }) {
  const { before, after, commentary } = change;
  return (
    <details className="mt-3 text-sm" data-testid="general-change">
      <summary className="cursor-pointer text-sm text-blue">{GENERAL_LINE}</summary>
      <div className="mt-2 space-y-3 rounded-md bg-bg px-3 py-2 leading-relaxed text-body">
        <p>{generalSentence(change.changed)}</p>
        {[
          [inEdition(before), before.source] as const,
          [inEdition(after), after.source] as const,
          [inCommentary(commentary), commentary.source] as const,
        ].map(([says, source]) => (
          <div key={says} className="space-y-1.5" data-testid="general-place">
            <p className="break-words">{says}</p>
            <Sources sources={[source]} live onOpen={onOpen} />
          </div>
        ))}
      </div>
    </details>
  );
}
