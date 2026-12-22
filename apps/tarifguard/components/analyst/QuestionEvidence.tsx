"use client";

import { OpenButton } from "@/components/analyst/PositionCard";
import {
  type Anchor,
  type Evidence,
  type PositionBrief,
  longDate,
  remarkDateNote,
  showsTextChange,
} from "@/lib/analyst";

/**
 * The deterministic evidence of a question about a pair, for each position whose change is a
 * published text (no tax-point step: the answer's official line shows a step with its place). The
 * drawer shows the card of the open position only, so the second position's change would otherwise
 * be nowhere on screen. All of it is the stored briefs' own, matched and checked in code, no model,
 * so it stands outside the AI surface; each source in its own wording (the remark prints «SVTM»,
 * the commentary «SVMT»):
 *
 *  1. the remark before and after in full, as the frozen records of both editions hold it, with
 *     the position's row in the amendment that the code checked;
 *  2. the commentary's excerpts the brief linked to the position (a sentence, a heading or a part of
 *     a paragraph, so the label calls none of them a sentence), each with its passage;
 *  3. the in-force sentence the brief found, as its own line, under its section's number and whole
 *     heading (so that «Diese Änderungen» has its antecedent), opened at the occurrence the brief
 *     counted on its page (F05: page 4 of July 2026 prints it in 2.2 and again in 2.3).
 *
 * A remark's «gültig ab» date of a referenced document is named for what it is, the document's
 * version, never the date from which the position's change applies.
 */
export function QuestionEvidence({
  items,
  anchors,
  from,
  to,
  onOpen,
}: {
  items: PositionBrief[];
  anchors: Anchor[];
  from: string;
  to: string;
  onOpen: (anchor: Anchor) => void;
}) {
  const shown = items.length > 1 ? items.filter(showsTextChange) : [];
  if (!shown.length) return null;
  return (
    <section className="space-y-4 rounded-lg border border-line bg-card p-5" data-testid="question-evidence">
      <h2 className="text-sm font-semibold text-navy" data-testid="question-evidence-title">
        Belege der Frage zu {items.map((i) => i.bag_code).join(" und ")} (aus den Briefs, im Code geprüft, nicht vom Modell)
      </h2>
      {shown.map((item) => (
        <Position key={item.bag_code} item={item} anchors={anchors} from={from} to={to} onOpen={onOpen} />
      ))}
    </section>
  );
}

function Position({
  item,
  anchors,
  from,
  to,
  onOpen,
}: {
  item: PositionBrief;
  anchors: Anchor[];
  from: string;
  to: string;
  onOpen: (anchor: Anchor) => void;
}) {
  const mine = anchors.filter((a) => a.position === item.bag_code);
  const amendment = mine.find((a) => a.claim === "official_amendment" && a.status === "confirmed" && a.mode === "row");
  // a text printed twice on a page has one anchor per occurrence (F05): match it too
  const place = (claim: string, e: Evidence) =>
    mine.find(
      (a) =>
        a.claim === claim &&
        a.edition === e.edition &&
        a.page === e.page &&
        a.text === e.text &&
        (a.occurrence ?? 0) === (e.occurrence ?? 0),
    );
  return (
    <article className="space-y-3 border-t border-line pt-3" data-testid={"question-evidence-" + item.bag_code}>
      <h3 className="flex flex-wrap items-baseline gap-3">
        <span className="font-mono text-base font-semibold text-navy">{item.bag_code}</span>
        <span className="text-sm text-body">{item.designation}</span>
      </h3>

      {item.text_changes.map((change, i) => {
        const note = remarkDateNote(change.to_text);
        return (
          <div key={change.column + i} className="space-y-1 text-sm">
            <p className="text-xs font-medium text-navy" data-testid="remark-label">
              Amtlich geändert: {change.column} · amtlicher Datensatz, vom Code geprüft
            </p>
            <p className="whitespace-normal rounded bg-bg px-2 py-1 font-mono text-xs text-body" data-testid="remark-before">
              vorher (Fassung {longDate(from)}): {change.from_text ?? "–"}
            </p>
            <p className="whitespace-normal rounded bg-bg px-2 py-1 font-mono text-xs text-navy" data-testid="remark-after">
              nachher (Fassung {longDate(to)}): {change.to_text ?? "–"}
            </p>
            {note ? (
              <p className="text-xs text-body" data-testid="remark-date">
                {note}
              </p>
            ) : null}
            {amendment ? (
              <p className="flex flex-wrap items-center gap-2 text-xs text-muted" data-testid="remark-place">
                <span>
                  Zeile der Position im Änderungsdokument zur Fassung {longDate(amendment.edition)}, S. {amendment.page}, im Code
                  geprüft
                </span>
                <OpenButton anchor={amendment} onOpen={onOpen} label={"Änderungsdokument S. " + amendment.page + " öffnen"} />
              </p>
            ) : null}
          </div>
        );
      })}

      {item.commentary.length ? (
        <div className="space-y-2">
          <p className="text-xs font-medium text-navy" data-testid="commentary-label">
            Was der Kommentar dazu sagt · Auszüge aus dem BAG-Kommentar, vom Brief im Code gefunden, keine Aussage des Modells
          </p>
          <ul className="space-y-2">
            {item.commentary.map((e, i) => (
              <li key={e.passage_id + i} className="space-y-1">
                <blockquote className="rounded-md border-l-4 border-line bg-bg px-3 py-2 text-sm text-body" data-testid="commentary-text">
                  {e.text}
                </blockquote>
                <Place evidence={e} anchor={place("commentary", e)} onOpen={onOpen} testId="commentary-place" section />
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      {item.in_force.map((e, i) => (
        <div key={e.passage_id + i} className="space-y-1" data-testid="in-force-line">
          <p className="text-xs font-medium text-navy" data-testid="in-force-label">
            Inkrafttreten der Änderung der Analysenliste laut Kommentar · Satz des BAG-Kommentars, vom Brief gefunden, keine
            Aussage des Modells
          </p>
          {e.section ? (
            <p className="text-sm font-medium text-navy" data-testid="in-force-section">
              Abschnitt {e.section}
              {e.section_title ? " «" + e.section_title + "»" : ""}
            </p>
          ) : null}
          <blockquote className="rounded-md border-l-4 border-line bg-bg px-3 py-2 text-sm text-body" data-testid="in-force-text">
            {e.text}
          </blockquote>
          <Place evidence={e} anchor={place("in_force", e)} onOpen={onOpen} testId="in-force-place" />
        </div>
      ))}
    </article>
  );
}

function Place({
  evidence,
  anchor,
  onOpen,
  testId,
  section = false,
}: {
  evidence: Evidence;
  anchor: Anchor | undefined;
  onOpen: (anchor: Anchor) => void;
  testId: string;
  section?: boolean;
}) {
  return (
    <p className="flex flex-wrap items-center gap-2 text-xs text-muted" data-testid={testId}>
      <span>
        Kommentar zur Fassung {longDate(evidence.edition)}, S. {evidence.page}
        {section && evidence.section ? ", Abschnitt " + evidence.section : ""}, Passage {evidence.passage_id}
      </span>
      {anchor ? <OpenButton anchor={anchor} onOpen={onOpen} label="Stelle zeigen" /> : null}
    </p>
  );
}
