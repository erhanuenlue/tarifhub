"use client";

import { AiContent } from "@/components/brand";
import {
  type Anchor,
  type ChangeReason,
  type ReasonQuote,
  longDate,
  quoteAnchor,
} from "@/lib/analyst";

import { ReasonBadge } from "./ComparisonOverview";

/**
 * Why a position changed, as the section reading found it (ADR-035, proposed).
 *
 * Which sentences belong to which change is decided by the local model, which read the whole
 * commentary section: that assignment is AI output and sits on the labelled AI surface. The
 * sentences themselves are verbatim (taken from the numbered sentences in code, never written by
 * the model), each with its page and a button that opens it in the hash-checked original. The
 * status says what the reading supports: a documented reason, none found (every section was read),
 * conflicting evidence (tax points other than the official ones) or a processing error (a
 * section could not be read). Whether the section names the position or the link rests on the
 * content of the change is shown, never blurred.
 */
export function ReasonPanel({
  position,
  reason,
  onOpen,
}: {
  position: string;
  reason: { status: string; changes: ChangeReason[] };
  onOpen: (anchor: Anchor) => void;
}) {
  return (
    <section className="space-y-3 rounded-lg border border-line bg-card p-5" data-testid="reason-panel">
      <h2 className="flex flex-wrap items-baseline gap-2 text-sm font-semibold text-navy">
        Begründung aus dem Kommentar, abschnittsweise gelesen
        <ReasonBadge status={reason.status} />
      </h2>
      <AiContent className="space-y-4 rounded-md px-4 py-3">
        <p className="text-xs text-muted">
          KI-Zuordnung (lokales Modell) · die Sätze sind wörtlich aus dem Kommentar · keine Tarifquelle
        </p>
        {reason.changes.length === 0 ? (
          <p className="text-sm">Für diese Position ist keine Änderung gruppiert worden.</p>
        ) : null}
        {reason.changes.map((change) => (
          <div key={change.gid} className="space-y-2" data-testid={"reason-" + change.gid}>
            <p className="flex flex-wrap items-center gap-2 text-sm">
              <span className="font-medium">{change.label}</span>
              <ReasonBadge status={change.status} />
              {change.linked_by ? (
                <span className="text-xs" data-testid="linked-by">
                  {change.linked_by === "named"
                    ? "der Abschnitt nennt die Position"
                    : "der Abschnitt nennt die Position nicht: zugeordnet über den Inhalt der Änderung"}
                </span>
              ) : null}
            </p>
            {change.status !== "documented" && change.detail ? <p className="text-xs">{change.detail}</p> : null}
            {change.reasons.length ? (
              <Quotes title="Grund" quotes={change.reasons} position={position} onOpen={onOpen} />
            ) : null}
            {change.statements.length ? (
              <Quotes title="Beschreibt die Änderung" quotes={change.statements} position={position} onOpen={onOpen} />
            ) : null}
          </div>
        ))}
      </AiContent>
    </section>
  );
}

function Quotes({
  title,
  quotes,
  position,
  onOpen,
}: {
  title: string;
  quotes: ReasonQuote[];
  position: string;
  onOpen: (anchor: Anchor) => void;
}) {
  return (
    <div className="space-y-1">
      <p className="text-xs font-medium">{title}</p>
      <ul className="space-y-2">
        {quotes.map((q) => (
          <li key={q.section + q.sid} className="space-y-1">
            <blockquote className="rounded-md border-l-4 border-line bg-card px-3 py-2 text-sm text-body">{q.text}</blockquote>
            <p className="flex flex-wrap items-center gap-2 text-xs">
              <span>
                Kommentar {longDate(q.edition)}, Abschnitt {q.section} «{q.section_title}», S. {q.page}
                {q.sid.startsWith("F") ? ", Fussnote " + q.sid.slice(1) : ""}
              </span>
              <span className="font-mono" title={q.document_sha256}>
                {q.document_sha256.slice(0, 12)}…
              </span>
              <button
                type="button"
                onClick={() => onOpen(quoteAnchor(q, position))}
                data-testid={"open-reason-" + q.section + "-" + q.sid}
                className="rounded border border-line px-2 py-0.5 text-xs text-blue hover:border-blue hover:text-navy"
              >
                Stelle zeigen
              </button>
            </p>
          </li>
        ))}
      </ul>
    </div>
  );
}
