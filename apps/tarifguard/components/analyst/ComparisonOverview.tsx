"use client";

import { useMemo, useState } from "react";

import { AiContent } from "@/components/brand";
import {
  type ComparisonView,
  CHANGE_KIND_LABELS,
  changeCount,
  isOutdated,
  longDate,
  OUTDATED_NOTICE,
  REASON_ORDER,
  reasonBadgeText,
  reasonLabel,
  reasonTotals,
  READERS,
  STATUS_LABELS,
} from "@/lib/analyst";
import { modelName } from "@/lib/ai-words";
import { judgedText, unconfirmed } from "@/lib/section-reader";

/** The three positions the presentation walks through; the rest of the edition is one click away. */
export const EXAMPLES = ["4700.00", "1368.00", "6107.35"];

/**
 * A persisted edition comparison (ADR-035, accepted): what it covers and every affected position.
 *
 * Coverage first: how many positions changed and how, how many commentary sections the local model
 * read and with which result, which documents are in the search index and which are not (and why).
 * Then the positions, filterable by the reason status and the kind of change; a row opens the
 * position's brief.
 *
 * The reason statuses are the local model's assignments, checked in code: every place that shows
 * one (each row, the totals, the filter) sits on the labelled AI surface, apart from the
 * deterministic values (Erhan's decision of 2026-12-03). Under the totals one sentence says how many
 * of the sentences shown as a reason Erhan confirmed, only where the API finds the judged reading.
 */
export function ComparisonOverview({
  view,
  selected,
  onSelect,
}: {
  view: ComparisonView;
  selected: string | null;
  onSelect: (code: string) => void;
}) {
  const [reason, setReason] = useState("all");
  const [kind, setKind] = useState("all");
  const [text, setText] = useState("");
  const s = view.comparison.summary;
  const rows = useMemo(
    () =>
      view.positions.filter(
        (p) =>
          (reason === "all" || p.reason_status === reason) &&
          (kind === "all" || p.changes.includes(kind)) &&
          (!text.trim() ||
            p.code.includes(text.trim()) ||
            (p.designation ?? "").toLowerCase().includes(text.trim().toLowerCase())),
      ),
    [view.positions, reason, kind, text],
  );
  const read = s.reading.readings;
  const failed = [...new Set(read.filter((r) => r.status !== "read").map((r) => r.section))];
  // the reviewed reader has one reading per section and change; a section counts once, and only whole
  const whole = new Set(read.map((r) => r.section).filter((section) => !failed.includes(section))).size;
  const calls = read.reduce((sum, r) => sum + r.prompt_tokens + r.output_tokens, 0);

  return (
    <section className="space-y-4 rounded-lg border border-line bg-card p-5" data-testid="comparison">
      <h2 className="flex flex-wrap items-baseline gap-2 text-sm font-semibold text-navy">
        Vergleich {longDate(view.comparison.from_edition)} → {longDate(view.comparison.to_edition)}
        <span className="font-mono text-xs font-normal text-muted" title={view.comparison.comparison_key}>
          {view.comparison.comparison_key.slice(0, 12)}…
        </span>
        <span className="text-xs font-normal text-muted">aus Import {view.comparison.job_id}</span>
      </h2>

      {isOutdated(view.comparison) ? (
        <p className="rounded-md bg-warning/10 px-3 py-2 text-sm text-warning" role="status" data-testid="comparison-outdated">
          {OUTDATED_NOTICE}
        </p>
      ) : null}

      <div className="grid gap-3 sm:grid-cols-3" data-testid="coverage-summary">
        <Card title="Betroffene Positionen" value={String(s.affected)}>
          {s.counts.changed} Wert geändert · {s.counts.added} neu · {s.counts.removed} gestrichen · {s.text_only} nur
          Text (Textvergleich {s.text_coverage === "complete" ? "vollständig" : s.text_coverage})
        </Card>
        <div data-testid="reason-totals">
          <AiContent className="h-full space-y-2 text-xs">
            <p>Begründungen · KI-Zuordnung ({READERS[s.reading.reader ? "reviewed" : "local"]}), je Status</p>
            <ul className="space-y-1">
              {reasonTotals(s).map((t) => (
                <li key={t.status} className="flex flex-col items-start gap-0.5" data-testid={"reason-total-" + t.status}>
                  <ReasonBadge status={t.status} />
                  <span>
                    {t.positions === 1 ? "1 Position" : t.positions + " Positionen"}
                    {t.changes === null ? "" : " · " + changeCount(t.changes)}
                  </span>
                </li>
              ))}
            </ul>
            <p data-testid="reading-judged">{judgedText(view.reading_judged)}</p>
          </AiContent>
        </div>
        <Card title="Kommentar gelesen" value={whole + " von " + s.reading.sections.length + " Abschnitten"}>
          {s.reading.reader
            ? modelName(s.reading.model.replace("anthropic/", "")) + " mit Gegenleser, " + read.length + " Lesungen"
            : "lokales Modell " + s.reading.model.replace("ollama/", "")}
          , {calls.toLocaleString("de-CH")} Tokens
          {failed.length ? ", nicht gelesen: " + failed.join(", ") : ""}
          {s.reading.reader && whole + failed.length < s.reading.sections.length ? ". Die übrigen Abschnitte nennen keine Änderung." : ""}
        </Card>
      </div>

      <details className="text-sm" data-testid="sources-coverage">
        <summary className="cursor-pointer text-body">
          Quellen: {s.index.coverage.documents.length} Dokumente im Suchindex (Revision {s.index.revision}),{" "}
          {s.index.not_indexed.length} nicht im Suchindex
        </summary>
        <div className="mt-2 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <tbody>
              {s.index.coverage.documents.map((d) => (
                <tr key={d.document_sha256} className="border-t border-line align-top">
                  <td className="py-1 pr-3 text-body">Kommentar {longDate(d.edition)}</td>
                  <td className="py-1 pr-3 text-success">im Suchindex: {d.passages} Passagen, {d.page_count} Seiten</td>
                  <td className="py-1 text-muted">
                    {Object.entries(d.pages_without_passages)
                      .map(([why, pages]) => "S. " + pages.join(", ") + ": " + why)
                      .join("; ") || "jede Seite mit Text"}
                    {d.pages_not_machine_readable.length ? "; nicht maschinell lesbar: S. " + d.pages_not_machine_readable.join(", ") : ""}
                  </td>
                </tr>
              ))}
              {s.index.not_indexed.map((d) => (
                <tr key={d.sha256} className="border-t border-line align-top">
                  <td className="py-1 pr-3 text-body">
                    {d.label} {d.edition === "supporting" ? "" : longDate(d.edition)}
                  </td>
                  <td className="py-1 pr-3 text-warning">nicht im Suchindex</td>
                  <td className="py-1 text-muted">{d.reason}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {s.reading.problems.length ? (
          <ul className="mt-2 list-disc pl-5 text-xs text-warning">
            {s.reading.problems.map((p) => (
              <li key={p}>{p}</li>
            ))}
          </ul>
        ) : null}
      </details>

      <div className="flex flex-wrap items-end gap-3 text-sm">
        <span className="text-xs text-muted">Beispiele:</span>
        {EXAMPLES.map((code) => (
          <button
            key={code}
            type="button"
            onClick={() => onSelect(code)}
            data-testid={"example-" + code}
            className="rounded border border-line px-2 py-0.5 font-mono text-xs text-blue hover:border-blue hover:text-navy"
          >
            {code}
          </button>
        ))}
        <AiContent className="ai-content-compact ml-auto max-w-full">
          <label className="block space-y-1">
            <span className="block text-xs">Begründung (KI-Zuordnung)</span>
            <select value={reason} onChange={(e) => setReason(e.target.value)} aria-label="Filter Begründung" className="max-w-full rounded-md border border-line bg-card px-2 py-1 text-body">
              <option value="all">alle</option>
              {REASON_ORDER.map((k) => (
                <option key={k} value={k}>
                  {reasonLabel(k)} ({view.positions.filter((p) => p.reason_status === k).length})
                </option>
              ))}
            </select>
          </label>
        </AiContent>
        <label className="space-y-1">
          <span className="block text-xs text-muted">Änderung</span>
          <select value={kind} onChange={(e) => setKind(e.target.value)} aria-label="Filter Änderung" className="rounded-md border border-line bg-card px-2 py-1 text-navy">
            <option value="all">alle</option>
            {Object.entries(CHANGE_KIND_LABELS).map(([k, label]) => (
              <option key={k} value={k}>
                {label}
              </option>
            ))}
          </select>
        </label>
        <label className="space-y-1">
          <span className="block text-xs text-muted">Suche</span>
          <input value={text} onChange={(e) => setText(e.target.value)} aria-label="Position suchen" placeholder="Nummer oder Bezeichnung" className="rounded-md border border-line bg-card px-2 py-1 text-navy" />
        </label>
      </div>

      <div className="max-h-96 overflow-y-auto">
        <table className="w-full text-left text-sm" data-testid="positions">
          <thead className="sticky top-0 bg-card text-xs uppercase text-muted">
            <tr>
              <th className="py-1 pr-3">Position</th>
              <th className="py-1 pr-3">Bezeichnung</th>
              <th className="py-1 pr-3">Änderung</th>
              <th className="w-60 py-1">Begründung (KI-Zuordnung)</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((p) => (
              <tr
                key={p.code}
                onClick={() => onSelect(p.code)}
                data-testid={"row-" + p.code}
                className={"cursor-pointer border-t border-line align-top hover:bg-bg " + (selected === p.code ? "bg-bg" : "")}
              >
                <td className="py-1.5 pr-3 font-mono text-navy">
                  {/* a native button, so every position opens from the keyboard too */}
                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      onSelect(p.code);
                    }}
                    aria-pressed={selected === p.code}
                    aria-label={"Position " + p.code + " öffnen"}
                    className="rounded font-mono text-navy hover:underline focus-visible:outline focus-visible:outline-2 focus-visible:outline-blue"
                  >
                    {p.code}
                  </button>
                </td>
                <td className="py-1.5 pr-3 text-body">{p.designation}</td>
                <td className="py-1.5 pr-3 text-xs text-body">
                  {STATUS_LABELS[p.status] ?? p.status}
                  {p.changes.length ? " · " + p.changes.map((c) => CHANGE_KIND_LABELS[c] ?? c).join(", ") : ""}
                </td>
                <td className="py-1.5">
                  <AiContent className="ai-content-compact">
                    <ReasonBadge status={p.reason_status} counts={p.reason_counts} unconfirmed={unconfirmed(view.reading_judged, p.code)} />
                    {changes(p.reason_counts) > 1 ? <span className="ml-1 text-xs">{changeCount(changes(p.reason_counts))}</span> : null}
                  </AiContent>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="mt-1 text-xs text-muted">
          {rows.length} von {view.positions.length} Positionen
        </p>
      </div>
    </section>
  );
}

function Card({ title, value, children }: { title: string; value: string; children: React.ReactNode }) {
  return (
    <div className="rounded-md border border-line bg-bg px-3 py-2">
      <p className="text-xs text-muted">{title}</p>
      <p className="text-lg font-semibold text-navy">{value}</p>
      <p className="text-xs text-body">{children}</p>
    </div>
  );
}

/** A position's number of changes from its counts per status (none before 2026-12-03). */
function changes(counts: Record<string, number> | undefined): number {
  return Object.values(counts ?? {}).reduce((sum, n) => sum + n, 0);
}

export const REASON_TONES: Record<string, string> = {
  documented: "bg-success/10 text-success",
  described: "bg-card text-body ring-1 ring-line",
  not_found: "bg-warning/10 text-warning",
  conflicting: "bg-error/10 text-error",
  error: "bg-error/10 text-error",
  mixed: "bg-card text-body ring-1 ring-line",
};

/**
 * A reason status: the local model's assignment, checked in code (AI output). Render it only on
 * the labelled AI surface (AiContent); a mixed position shows its counts. A reason the author
 * judged and did not confirm (`unconfirmed`) never stands as named, in words and in colour.
 */
export function ReasonBadge({ status, counts, unconfirmed }: { status: string; counts?: Record<string, number>; unconfirmed?: boolean }) {
  const held = unconfirmed === true && status === "documented";
  const tone = held ? REASON_TONES.not_found : (REASON_TONES[status] ?? "bg-bg text-muted");
  return (
    <span className={"inline-flex rounded-full px-2 py-0.5 text-xs font-medium " + tone} data-testid="reason-badge">
      {held ? "Grund nicht bestätigt" : reasonBadgeText(status, counts)}
    </span>
  );
}
