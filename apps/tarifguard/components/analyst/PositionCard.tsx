"use client";

import type { ReactNode } from "react";

import { AiContent, HashChip, VersionChip } from "@/components/brand";

import {
  type Anchor,
  type Evidence,
  type FrozenRef,
  type PositionBrief,
  CLAIM_LABELS,
  evidenceMatchLabel,
  FIELD_LABELS,
  longDate,
  PART_LABELS,
  STATE_LABELS,
  STATUS_LABELS,
  VERDICT_LABELS,
} from "@/lib/analyst";

/**
 * One position of the change brief, its statements kept apart by kind:
 *
 *  1. the official value change (computed by the deterministic edition comparison over the
 *     frozen records, ADR-023): navy mono, the console's sign of a frozen value;
 *  2. the official documents that state it (amendment, full lists, workbook), each with the
 *     button that opens the original at the right page or cell;
 *  3. the BAG commentary's own words, verbatim with their page (an explanation, never a tariff
 *     source): the sentences that name the position (number or designation) and those that carry
 *     a text change by its content without naming it, each saying which, and its in-force
 *     sentences. Matched in code, no model: the model's reading is the ReasonPanel's;
 *  4. what the brief could and could not support (coverage) and what stays open.
 */
export function PositionCard({
  item,
  anchors,
  excerpts,
  records,
  onOpen,
  stale = false,
}: {
  item: PositionBrief;
  anchors: Anchor[];
  excerpts: [string, string][];
  records: FrozenRef[];
  onOpen: (anchor: Anchor) => void;
  /** A brief stored by an earlier derivation: its reason coverage is the model's status (it was
   * overwritten before 2026-12-03), shown on the labelled AI surface, never as the brief's own. */
  stale?: boolean;
}) {
  const mine = anchors.filter((a) => a.position === item.bag_code);
  const official = mine.filter((a) => a.mode === "row");
  const workbook = mine.filter((a) => a.mode === "cells");
  // a text printed twice on a page has one anchor per occurrence (F05): match it too
  const quoteAnchor = (
    claim: string,
    evidence: { edition: string; page: number; text: string; occurrence?: number },
  ) =>
    mine.find(
      (a) =>
        a.claim === claim &&
        a.edition === evidence.edition &&
        a.page === evidence.page &&
        a.text === evidence.text &&
        (a.occurrence ?? 0) === (evidence.occurrence ?? 0),
    );
  const continuedAnchor = (claim: string, evidence: Evidence) =>
    evidence.continued ? quoteAnchor(claim, { ...evidence.continued, edition: evidence.edition }) : undefined;
  const reason = item.coverage.find((c) => c.part === "reason");
  const content = item.content ?? []; // absent in a brief stored before 2026-12-03

  return (
    <article
      className="space-y-5 rounded-lg border border-line bg-card p-5"
      data-testid={"position-" + item.bag_code}
      aria-label={"Position " + item.bag_code}
    >
      <header className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="flex flex-wrap items-baseline gap-3">
          <span className="font-mono text-lg font-semibold text-navy">{item.bag_code}</span>
          <span className="text-sm text-body">{item.designation}</span>
        </h2>
        <span className="flex items-center gap-2 text-xs">
          <span className="chip-version">{STATUS_LABELS[item.status] ?? item.status}</span>
          {item.valid_from ? <span className="text-muted">gültig ab {longDate(item.valid_from)}</span> : null}
        </span>
      </header>

      <Section title="Offizieller Wert" tag="Berechnet · Fassungsvergleich der eingefrorenen Datensätze">
        {item.changes.length ? (
          <ul className="space-y-1" data-testid="official-values">
            {item.changes.map((change) => (
              <li key={change.field} className="flex flex-wrap items-baseline gap-2 text-sm">
                <span className="text-body">{FIELD_LABELS[change.field] ?? change.field}:</span>
                <span className="value-certified" data-testid={"value-" + change.field}>
                  {change.from_value ?? "–"} → {change.to_value ?? "–"}
                </span>
                {change.field === "tax_points" ? <span className="text-xs text-muted">TP</span> : null}
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-sm text-body">Kein verglichener Wert hat sich geändert.</p>
        )}
        {records.length ? (
          <p className="mt-1 flex flex-wrap items-center gap-2 text-xs text-muted" data-testid="frozen-records">
            {records.map((record) => (
              <span key={record.edition} className="flex flex-wrap items-center gap-1">
                <span className="whitespace-nowrap">eingefroren {longDate(record.edition)}:</span>{" "}
                <span className="flex items-center gap-1 whitespace-nowrap">
                  <VersionChip version={record.version} />
                  <HashChip hash={record.record_hash} />
                </span>
              </span>
            ))}
          </p>
        ) : null}
        {item.text_changes.map((change, i) => (
          <div key={change.column + i} className="mt-3 space-y-1 text-sm" data-testid="text-change">
            <p className="text-body">
              Veröffentlichter Text geändert: <span className="font-medium text-navy">{change.column}</span>{" "}
              <span className="font-mono text-xs text-muted">
                ({change.from_cell} → {change.to_cell})
              </span>
            </p>
            <p className="rounded bg-bg px-2 py-1 font-mono text-xs text-body">
              vorher: {excerpts[i]?.[0] ?? change.from_text}
            </p>
            <p className="rounded bg-bg px-2 py-1 font-mono text-xs text-navy">
              nachher: {excerpts[i]?.[1] ?? change.to_text}
            </p>
          </div>
        ))}
      </Section>

      <Section title="Amtliche Belege" tag="Amtlich geprüft · Seite im hash-geprüften Original">
        <ul className="space-y-2">
          {official.map((anchor) => (
            <li key={anchor.claim + anchor.edition + anchor.page} className="flex flex-wrap items-center gap-2 text-sm">
              <span className="text-body">
                {CLAIM_LABELS[anchor.claim]} {longDate(anchor.edition)}, S. {anchor.page}:
              </span>
              <span className="value-certified">{anchor.stated}</span>
              <Verdict status={anchor.status} />
              <OpenButton anchor={anchor} onOpen={onOpen} label={"Seite " + anchor.page + " zeigen"} />
            </li>
          ))}
          {workbook.map((anchor) => (
            <li key={anchor.claim + anchor.edition} className="flex flex-wrap items-center gap-2 text-sm">
              <span className="text-body">
                {CLAIM_LABELS[anchor.claim]} {longDate(anchor.edition)}
              </span>
              <OpenButton anchor={anchor} onOpen={onOpen} label="Zeile und Zelle zeigen" />
            </li>
          ))}
        </ul>
      </Section>

      <Section
        title="Begründung im BAG-Kommentar"
        tag={stale ? "Originaltext · keine Tarifquelle" : "Originaltext · im Code zugeordnet, ohne Modell · keine Tarifquelle"}
      >
        {reason && stale ? (
          <AiContent className="text-sm">
            <p data-testid="reason-status">
              Frühere Auswertung: dieser Status ist die KI-Zuordnung (vor dem 3. Dezember 2026 in den Brief
              geschrieben). Ein erneuter Import trennt Brief und Lesung wieder.
            </p>
          </AiContent>
        ) : reason ? (
          <p className="text-sm" data-testid="reason-status">
            <StateBadge status={reason.status} /> <span className="text-body">{reason.detail}</span>
          </p>
        ) : null}
        {item.commentary.length ? (
          <ul className="mt-2 space-y-2">
            {item.commentary.map((evidence, i) => (
              <Quote
                key={evidence.passage_id + i}
                evidence={evidence}
                anchor={quoteAnchor("commentary", evidence)}
                continuedAnchor={continuedAnchor("commentary", evidence)}
                onOpen={onOpen}
              />
            ))}
          </ul>
        ) : (
          <p className="mt-1 text-sm text-body" data-testid="no-commentary">
            Kein Satz des Kommentars nennt diese Position mit Nummer oder Bezeichnung.
            {content.length
              ? " Die Änderung trägt der Kommentar aber über ihren Inhalt, ohne die Position zu nennen (unten)."
              : null}
          </p>
        )}
        {content.length ? (
          <ul className="mt-2 space-y-2" data-testid="content-evidence">
            {content.map((evidence, i) => (
              <Quote
                key={evidence.passage_id + i}
                evidence={evidence}
                anchor={quoteAnchor("commentary_content", evidence)}
                continuedAnchor={continuedAnchor("commentary_content", evidence)}
                onOpen={onOpen}
              />
            ))}
          </ul>
        ) : null}
      </Section>

      {item.in_force.length ? (
        <Section title="Inkrafttreten laut Kommentar" tag="Originaltext">
          <ul className="space-y-2">
            {item.in_force.map((evidence, i) => (
              <Quote
                key={evidence.passage_id + i}
                evidence={evidence}
                anchor={quoteAnchor("in_force", evidence)}
                continuedAnchor={continuedAnchor("in_force", evidence)}
                onOpen={onOpen}
              />
            ))}
          </ul>
        </Section>
      ) : null}

      <Section title="Abdeckung" tag="was der Brief belegen kann">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm" data-testid="coverage">
            <tbody>
              {/* a stale brief's reason row is the model's status (overwritten before 2026-12-03): shown
                  above on the AI surface, never here as the brief's own */}
              {item.coverage
                .filter((c) => !(stale && c.part === "reason"))
                .map((c) => (
                <tr key={c.part} className="border-t border-line align-top">
                  <td className="w-48 py-1.5 pr-3 text-body">{PART_LABELS[c.part] ?? c.part}</td>
                  <td className="w-28 py-1.5 pr-3">
                    <StateBadge status={c.status} />
                  </td>
                  <td className="py-1.5 text-xs text-muted">{c.detail}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>

      <OpenPoints points={item.open_points} />
    </article>
  );
}

/** What a brief leaves open, in its own words: a section of the position's card, here and beside a
 * stored comparison run (StoredRunView.tsx). A brief without an open point has no such section. */
export function OpenPoints({ points }: { points: string[] }) {
  if (!points.length) return null;
  return (
    <Section title="Offene Punkte" tag="nicht aufgelöst, nicht geglättet">
      <ul className="list-disc space-y-1 pl-5 text-sm text-body" data-testid="open-points">
        {points.map((point, i) => (
          <li key={i}>{point}</li>
        ))}
      </ul>
    </Section>
  );
}

function Section({ title, tag, children }: { title: string; tag: string; children: ReactNode }) {
  return (
    <section className="space-y-2">
      <h3 className="flex flex-wrap items-baseline gap-2 text-sm font-semibold text-navy">
        {title}
        <span className="text-xs font-normal text-muted">{tag}</span>
      </h3>
      {children}
    </section>
  );
}

function Quote({
  evidence,
  anchor,
  continuedAnchor,
  onOpen,
}: {
  evidence: Evidence;
  anchor: Anchor | undefined;
  continuedAnchor?: Anchor;
  onOpen: (anchor: Anchor) => void;
}) {
  const more = evidence.continued;
  return (
    <li className="space-y-1">
      <blockquote className="break-words rounded-md border-l-4 border-line bg-bg px-3 py-2 text-sm text-body">
        {evidence.part === "heading" ? <span className="font-medium text-navy">{evidence.text}</span> : evidence.text}
      </blockquote>
      <p className="flex flex-wrap items-center gap-2 text-xs text-muted">
        <span>
          Kommentar zur Fassung {longDate(evidence.edition)}, S. {evidence.page}
          {evidence.section ? ", Abschnitt " + evidence.section : ""}
        </span>
        {evidenceMatchLabel(evidence) ? <span data-testid="evidence-match">{evidenceMatchLabel(evidence)}</span> : null}
        <span>{evidence.page_verified ? "auf der Seite geprüft" : "auf der Seite nicht gefunden"}</span>
        {evidence.shortened ? <span>Auszug eines langen Satzes</span> : null}
        {anchor ? <OpenButton anchor={anchor} onOpen={onOpen} label="Stelle zeigen" /> : null}
      </p>
      {more ? (
        <div className="space-y-1 pl-4" data-testid="evidence-continued">
          <blockquote className="break-words rounded-md border-l-4 border-line bg-bg px-3 py-2 text-sm text-body">{more.text}</blockquote>
          <p className="flex flex-wrap items-center gap-2 text-xs text-muted">
            <span>Fortsetzung auf S. {more.page}</span>
            <span>{more.page_verified ? "auf der Seite geprüft" : "auf der Seite nicht gefunden"}</span>
            {continuedAnchor ? <OpenButton anchor={continuedAnchor} onOpen={onOpen} label="Stelle zeigen" /> : null}
          </p>
        </div>
      ) : null}
    </li>
  );
}

/** The button that opens an original at the place of one claim. */
export function OpenButton({ anchor, onOpen, label }: { anchor: Anchor; onOpen: (a: Anchor) => void; label: string }) {
  return (
    <button
      type="button"
      onClick={() => onOpen(anchor)}
      data-testid={"open-" + anchor.claim + "-" + anchor.edition + (anchor.page ? "-p" + anchor.page : "")}
      className="rounded border border-line px-2 py-0.5 text-xs text-blue hover:border-blue hover:text-navy"
    >
      {label}
    </button>
  );
}

const TONES: Record<string, string> = {
  supported: "bg-success/10 text-success",
  found: "bg-success/10 text-success",
  confirmed: "bg-success/10 text-success",
  conflict: "bg-error/10 text-error",
  to_check: "bg-warning/10 text-warning",
  open: "bg-warning/10 text-warning",
  unreadable: "bg-error/10 text-error",
  not_applicable: "bg-bg text-muted",
};

function StateBadge({ status }: { status: string }) {
  return (
    <span className={"inline-flex rounded-full px-2 py-0.5 text-xs font-medium " + (TONES[status] ?? "bg-bg text-muted")}>
      {STATE_LABELS[status] ?? status}
    </span>
  );
}

function Verdict({ status }: { status: string | null }) {
  if (!status) return null;
  return (
    <span className={"inline-flex rounded-full px-2 py-0.5 text-xs font-medium " + (TONES[status] ?? "bg-bg text-muted")}>
      {VERDICT_LABELS[status] ?? status}
    </span>
  );
}
