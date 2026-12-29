"use client";

import { AiContent } from "@/components/brand";
import {
  type Anchor,
  type ChangeReason,
  type PositionReason,
  type ReasonQuote,
  type ReasonRole,
  countsText,
  linkLabel,
  longDate,
  quoteAnchor,
  READERS,
  REASON_ROLES,
  reasonCounts,
  roleQuotes,
  ROLE_TITLES,
} from "@/lib/analyst";
import { judgedText, type Mark, MARK_TEXTS, reasonMark, unconfirmed } from "@/lib/section-reader";

import { ReasonBadge } from "./ComparisonOverview";

/**
 * Why a position changed, as the section reading found it (ADR-035, accepted): the AI reading,
 * kept apart from the deterministic brief (PositionCard) and from the original (SourceViewer).
 *
 * Which sections belong to which change is decided by the local model, which read the whole
 * commentary section; code checks each link and gives each sentence its role (the direct reason,
 * the description of the change, background, validity) with the rule that gave it. That
 * assignment is AI output: the panel's header with its status and counts and every change sit on
 * one labelled AI surface (Erhan's decision of 2026-12-03). The sentences themselves are verbatim
 * (taken from the numbered sentences in code, never written by the model), each with its page and
 * a button that opens it in the hash-checked original. How a change is linked (the section names
 * the position or its designation, the change's content, or the sentence before) is shown.
 * `judged` is the API's answer for the whole stored comparison: only beside the reading Erhan judged
 * does the header say how many of its reasons he confirmed, and each judged sentence what he found.
 */
export function ReasonPanel({
  position,
  reason,
  judged,
  onOpen,
}: {
  position: string;
  reason: PositionReason;
  judged?: boolean;
  onOpen: (anchor: Anchor) => void;
}) {
  return (
    <section className="rounded-lg border border-line bg-card p-5" data-testid="reason-panel">
      <AiContent className="space-y-4">
        <div className="space-y-1" data-testid="reason-header">
          <h2 className="text-sm font-semibold">Begründung aus dem Kommentar, abschnittsweise gelesen</h2>
          <p className="flex flex-wrap items-center gap-2 text-sm">
            <ReasonBadge status={reason.status} unconfirmed={unconfirmed(judged, position)} />
            <span data-testid="reason-counts">{countsText(reasonCounts(reason))}</span>
          </p>
          <p className="text-xs">
            KI-Zuordnung ({READERS[reason.reader ?? "local"]}), im Code geprüft · die Sätze sind wörtlich aus dem Kommentar · keine Tarifquelle
          </p>
          <p className="text-xs" data-testid="reading-judged">
            {judgedText(judged)}
          </p>
        </div>
        {reason.changes.length === 0 ? <p className="text-sm">Für diese Position ist keine Änderung gruppiert worden.</p> : null}
        {reason.changes.map((change) => (
          <Change key={change.gid} change={change} position={position} judged={judged} onOpen={onOpen} />
        ))}
      </AiContent>
    </section>
  );
}

/** Statuses the badge and the link label already explain; their detail adds only dropped links. */
const EXPLAINED = new Set(["documented", "described"]);

function Change({
  change,
  position,
  judged,
  onOpen,
}: {
  change: ChangeReason;
  position: string;
  judged?: boolean;
  onOpen: (anchor: Anchor) => void;
}) {
  const link = linkLabel(change.linked_by, change.matched);
  const dropped = change.dropped ?? [];
  return (
    <div className="space-y-2 border-t border-line pt-3" data-testid="reason-change" data-gid={change.gid}>
      <p className="flex flex-wrap items-center gap-2 text-sm">
        <span className="font-medium">{change.label}</span>
        <ReasonBadge status={change.status} unconfirmed={unconfirmed(judged, position, change.reasons)} />
      </p>
      {link ? (
        <p className="text-xs" data-testid="linked-by">
          {link}
        </p>
      ) : null}
      {!EXPLAINED.has(change.status) && change.detail ? (
        <p className="text-xs" data-testid="reason-detail">
          {change.detail}
        </p>
      ) : null}
      {REASON_ROLES.map((role) => {
        const quotes = roleQuotes(change, role);
        const mark = (q: ReasonQuote) => (role === "reasons" ? reasonMark(judged, position, q) : undefined);
        return quotes.length ? <Quotes key={role} role={role} quotes={quotes} mark={mark} position={position} onOpen={onOpen} /> : null;
      })}
      {EXPLAINED.has(change.status) && dropped.length ? (
        <p className="text-xs" data-testid="reason-dropped">
          Prüfung im Code: {dropped.join("; ")}
        </p>
      ) : null}
    </div>
  );
}

/** The author's finding beside a judged sentence; the words carry it, the colour only repeats it. */
function JudgedMark({ mark }: { mark?: Mark }) {
  if (!mark) return null;
  const tone = mark === "confirmed" ? "bg-success/10 text-success" : "bg-warning/10 text-warning";
  return (
    <p className={"rounded-md px-3 py-1 text-xs font-medium " + tone} data-testid="reason-mark" data-mark={mark}>
      {MARK_TEXTS[mark]}
    </p>
  );
}

function Quotes({
  role,
  quotes,
  mark,
  position,
  onOpen,
}: {
  role: ReasonRole;
  quotes: ReasonQuote[];
  mark: (quote: ReasonQuote) => Mark | undefined;
  position: string;
  onOpen: (anchor: Anchor) => void;
}) {
  return (
    <div className="space-y-1" data-testid={"role-" + role}>
      <p className="text-xs font-medium">{ROLE_TITLES[role]}</p>
      <ul className="space-y-2">
        {quotes.map((q) => (
          <li key={q.section + q.sid} className="space-y-1" data-testid="reason-quote">
            <blockquote className="rounded-md border-l-4 border-line bg-card px-3 py-2 text-sm text-body">{q.shown ?? q.text}</blockquote>
            <JudgedMark mark={mark(q)} />
            <p className="flex flex-wrap items-center gap-2 text-xs">
              {q.rule ? <span data-testid="quote-rule">Regel: {q.rule}</span> : null}
              <span>
                Kommentar {longDate(q.edition)}, Abschnitt {q.section} «{q.shown_title ?? q.section_title}», S. {q.page}
                {q.sid.startsWith("F") ? ", Fussnote " + q.sid.slice(1) : ""}
              </span>
              <span className="font-mono" title={q.document_sha256}>
                {q.document_sha256.slice(0, 12)}…
              </span>
              <button
                type="button"
                onClick={() => onOpen(quoteAnchor(q, position))}
                data-testid={"open-reason-" + role + "-" + q.section + "-" + q.sid}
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
