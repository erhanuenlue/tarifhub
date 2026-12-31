/**
 * Types and helpers for the Change Analyst (ADR-030, accepted): the TarifGuard page that shows
 * the change brief of ADR-029 with a drill-down to the hash-checked BAG originals.
 *
 * DETERMINISM BOUNDARY
 * --------------------
 * Every value on the page comes from the Analyst API (tools/commentary_rag/analyst_api.py), which
 * takes the official values from the deterministic edition comparison (ADR-023/024) over the
 * frozen records, and the workbook's contract value from the ingestion mapper. The console never
 * parses, rounds or derives a tariff value: decimal values stay strings and are shown verbatim.
 *
 * The browser talks only to this app's own BFF route /api/analyst/... (app/api/analyst), which
 * forwards a fixed set of read-only paths to ANALYST_BASE_URL on the server, the Change Analyst API
 * started natively (docs/agents/change-analyst.md), so the page and any other client see one contract.
 */
import { OUTCOMES } from "@/lib/agent-search";

/** One change of a compared field, as the edition comparison reports it (decimal strings). */
export interface Change {
  field: string;
  from_value: string | null;
  to_value: string | null;
}

/** A published workbook text that differs between the editions (ADR-024). */
export interface TextChangeView {
  column: string;
  from_cell: string;
  to_cell: string;
  from_text: string | null;
  to_text: string | null;
}

/** A value an official document (or the commentary) states, checked against the frozen values. */
export interface Check {
  source: string;
  edition: string;
  status: string;
  stated: string;
  expected: string;
  page: number;
  url: string | null;
  text: string | null;
  detail: string | null;
}

/** A verbatim commentary text (heading or sentence) and where it stands. */
export interface Evidence {
  edition: string;
  passage_id: string;
  page: number;
  page_label: string | null;
  section: string | null;
  section_title: string | null;
  /** number or designation: how the text names the position; content: it carries a text change
   * of the position without naming it; section: an in-force sentence of the section. */
  match: string;
  part: string;
  text: string;
  page_verified: boolean;
  url: string | null;
  own_section: boolean;
  shortened: boolean;
  /** content: the words of the text change the sentence carries (absent before 2026-12-03). */
  matched?: string[];
  /** The sentence ends its page open: what the next page continues it with (absent before brief
   * version 5, F08 of the review of 352d7ce). */
  continued?: EvidenceContinued | null;
  /** How often the quote stands on its page before here, in reading order (F05 of the review of
   * 352d7ce; absent in a brief stored before it: the first). */
  occurrence?: number;
}

/** What the next page prints of a quoted sentence that ends its page open, verbatim. */
export interface EvidenceContinued {
  passage_id: string;
  page: number;
  page_label: string | null;
  text: string;
  page_verified: boolean;
  url: string | null;
  occurrence?: number;
}

export interface Coverage {
  part: string;
  status: string;
  detail: string;
}

export interface Source {
  role: string;
  kind: string;
  edition: string;
  path: string;
  sha256: string;
  url: string | null;
  title: string | null;
  dates: Record<string, string>;
  effective_matches_edition: boolean | null;
}

export interface PositionBrief {
  requested: string;
  code: string;
  bag_code: string;
  status: string;
  designation: string | null;
  valid_from: string | null;
  changes: Change[];
  text_changes: TextChangeView[];
  checks: Check[];
  commentary: Evidence[];
  /** Sentences that carry a text change by its content without naming the position (absent in a
   * brief stored before 2026-12-03). */
  content?: Evidence[];
  in_force: Evidence[];
  notes: string[];
  coverage: Coverage[];
  open_points: string[];
}

export interface Brief {
  from_edition: { effective_date: string };
  to_edition: { effective_date: string };
  commentary_editions: string[];
  sources: Source[];
  positions: PositionBrief[];
  scope: Record<string, unknown>;
}

/** Where one claim of the brief stands in its original (see analyst_api.Anchor). */
export interface Anchor {
  position: string;
  claim: string;
  role: string;
  edition: string;
  document_sha256: string;
  kind: string;
  page: number | null;
  mode: "row" | "text" | "cells";
  find: string[];
  status: string | null;
  stated: string | null;
  text: string | null;
  bag_url: string | null;
  /** mode text: which occurrence of an equal text on its page the brief quotes, counted from 0
   * in reading order (F05 of the review of 352d7ce); absent: the first. */
  occurrence?: number | null;
}

/** The frozen record behind an official value, read-only. */
export interface FrozenRef {
  edition: string;
  version: number;
  record_hash: string | null;
  tax_points: string | null;
}

export interface BriefResponse {
  run_id: string;
  created_at: string;
  api_version: string;
  request: { positions: string[]; from: string; to: string };
  timings: { build_ms: number; total_ms: number; cold: boolean };
  brief: Brief;
  anchors: Anchor[];
  /** Per position, the frozen record of each compared edition (version and record hash). */
  records: Record<string, FrozenRef[]>;
  /** Per position, each text change as (before, after) excerpts around its difference. */
  excerpts: Record<string, [string, string][]>;
}

export interface PageView {
  sha256: string;
  page: number;
  pages: number;
  width: number;
  height: number;
  mode: "row" | "text" | "none";
  found: boolean;
  boxes: { x0: number; y0: number; x1: number; y1: number }[];
  image: string;
}

export interface CellsView {
  sha256: string;
  edition: string;
  sheet: string;
  position: string;
  row: number;
  cells: { column: string; cell: string; raw: string | null; contract_value: string | null }[];
}

export interface SourceDocument {
  sha256: string;
  kind: string;
  role: string;
  edition: string;
  file_name: string;
  bag_url: string | null;
  media_type: string;
}

export interface EditionsResponse {
  manifest_sha256: string;
  /** stored: the edition's records are in the tariff database (imported); positions: how many. */
  editions: { effective_date: string; documents: SourceDocument[]; stored?: boolean; positions?: number }[];
}

/* ----------------------------------------------------------------------------------------------
 * The edition import (ADR-035, accepted): a job the page starts, its steps, and the comparison it
 * persists with one brief per affected position.
 * -------------------------------------------------------------------------------------------- */

export interface ImportStep {
  step: string;
  label: string;
  status: string;
  seconds?: number;
  counts?: Record<string, unknown>;
  detail?: unknown;
}

export interface ImportJob {
  job_id: string;
  edition: string;
  created_at: string;
  finished_at: string | null;
  status: "running" | "done" | "partial" | "failed" | "interrupted";
  steps: ImportStep[];
  report: Record<string, unknown> | null;
}

export interface NotIndexed {
  edition: string;
  kind: string;
  label: string;
  sha256: string;
  reason: string;
}

export interface IndexedDocument {
  document_sha256: string;
  role: string;
  edition: string;
  page_count: number;
  passages: number;
  pages_not_machine_readable: number[];
  pages_without_passages: Record<string, number[]>;
}

export interface ReadingRecord {
  section: string;
  model: string;
  status: string;
  links: { gid: string; change: string[]; reason: string[] }[];
  problems: string[];
  prompt_tokens: number;
  output_tokens: number;
  seconds: number;
}

export interface ComparisonSummary {
  from: string;
  to: string;
  counts: Record<string, number>;
  text_counts: Record<string, number> | null;
  text_coverage: string;
  affected: number;
  text_only: number;
  /** Positions per reason status (KI-Zuordnung). */
  reasons: Record<string, number>;
  /** Changes per reason status; absent in a summary stored before the changes were counted. */
  reasons_by_change?: Record<string, number>;
  reasons_by_group?: Record<string, number>;
  derivation?: { brief_version: number; prompt_version: string; model: string };
  index: { revision: number | null; coverage: { documents: IndexedDocument[] }; not_indexed: NotIndexed[] };
  reading: {
    model: string;
    prompt_version: string;
    /** Who the reviewed reader was (reviewed_reader.identity); absent where the local model has read. */
    reader?: { reader: string; model: string; critic_model: string };
    sections: { key: string; title: string; pages: number[]; sentences: number }[];
    readings: ReadingRecord[];
    problems: string[];
    groups: { gid: string; kind: string; field: string | null; positions: string[] }[];
  };
}

export interface ComparisonInfo {
  comparison_key: string;
  from_edition: string;
  to_edition: string;
  created_at: string;
  job_id: string;
  summary: ComparisonSummary;
  /** false: built by an earlier derivation; a re-import rebuilds it from the cached readings. */
  current?: boolean;
}

export interface PositionRow {
  code: string;
  status: string;
  /** documented, described, not_found, conflicting, error, or mixed (changes of different status). */
  reason_status: string;
  designation: string | null;
  changes: string[];
  /** Its changes per reason status (absent before 2026-12-03). */
  reason_counts?: Record<string, number>;
}

export interface ComparisonView {
  comparison: ComparisonInfo;
  positions: PositionRow[];
  /** true only when the stored comparison holds, by its content, the reading Erhan judged on
   * 24 December 2026 (judged_reading.py); absent in an API of before that day. */
  reading_judged?: boolean;
}

/** A commentary sentence the section reading linked to a change: verbatim, with its page. */
export interface ReasonQuote {
  section: string;
  section_title: string;
  sid: string;
  page: number;
  text: string;
  edition: string;
  document_sha256: string;
  source_url: string | null;
  names_position: boolean;
  /** The sentence without the rest of a heading and without footnote digits, and the title without them and
   * with " …" where its heading goes on (shown_sentence.py); absent where the stored text is already what is shown. */
  shown?: string;
  shown_title?: string;
  /** Why the sentence has its role (German, set by code); absent before 2026-12-03. */
  rule?: string;
  /** How its section is linked to the change: named, designation, content or context. */
  link?: string;
}

/** How the section reading's link of a change holds (section_reader.ChangeReason.linked_by). */
export type LinkedBy = "named" | "designation" | "content" | "context";

/**
 * What the commentary says about one change, by role: the local model links sections to changes,
 * code gives each sentence its role (ADR-035). Lists added on 2026-12-03 are absent in older
 * payloads; read them with roleQuotes.
 */
export interface ChangeReason {
  gid: string;
  kind: string;
  label: string;
  /** documented, described, not_found, conflicting or error */
  status: string;
  reasons: ReasonQuote[];
  statements: ReasonQuote[];
  background?: ReasonQuote[];
  validity?: ReasonQuote[];
  linked_by: LinkedBy | null;
  /** The words that link it by content or context. */
  matched?: string[];
  detail: string;
  /** Links the check in code dropped. */
  dropped?: string[];
}

/** A position's reading: one status (mixed when its changes differ), its changes per status. */
export interface PositionReason {
  status: string;
  counts?: Record<string, number>;
  changes: ChangeReason[];
  /** The derivation that built it (edition_import.BRIEF_VERSION); absent before 2026-12-03. */
  brief_version?: number;
  /** Who has read; absent for the local model. */
  reader?: keyof typeof READERS;
}

export interface PositionView {
  comparison_key: string;
  code: string;
  item: PositionBrief;
  anchors: Anchor[];
  records: FrozenRef[];
  excerpts: [string, string][];
  reason: PositionReason;
  from_edition: string;
  to_edition: string;
  /** false: stored by an earlier derivation, whose coverage carries the model's reason status. */
  current?: boolean;
  /** Of the whole stored comparison, as in ComparisonView. */
  reading_judged?: boolean;
}

/* ----------------------------------------------------------------------------------------------
 * The section reading's labels (Erhan's decision of 2026-12-03). The statuses and links are the
 * local model's assignments checked in code: AI output, shown only on the labelled AI surface.
 * -------------------------------------------------------------------------------------------- */

/** Who assigned the sentences to the changes, as the page names it (import_reader.py). */
export const READERS = { local: "lokales Modell", reviewed: "Claude mit Gegenleser" } as const;

/** The reason statuses in the API's order (section_reader.STATUSES), then mixed. */
export const REASON_ORDER = ["documented", "described", "not_found", "conflicting", "error", "mixed"] as const;

export const REASON_LABELS: Record<string, string> = {
  documented: "Grund genannt",
  described: "beschrieben, Grund nicht genannt",
  not_found: "nicht im Kommentar gefunden",
  conflicting: "widersprüchlich",
  error: "nicht gelesen",
  mixed: "gemischt",
};

/** Shorter labels for the counts of a mixed position ("gemischt: 1 Grund genannt · 1 beschrieben"). */
const REASON_SHORT: Record<string, string> = {
  documented: "Grund genannt",
  described: "beschrieben",
  not_found: "nicht gefunden",
  conflicting: "widersprüchlich",
  error: "nicht gelesen",
};

/** The German label of a reason status; never the raw value. */
export function reasonLabel(status: string): string {
  return REASON_LABELS[status] ?? "Status unbekannt";
}

/** "1 Änderung", "2 Änderungen". */
export function changeCount(n: number): string {
  return n === 1 ? "1 Änderung" : n + " Änderungen";
}

function rank(status: string): number {
  const at = (REASON_ORDER as readonly string[]).indexOf(status);
  return at < 0 ? REASON_ORDER.length : at;
}

function ordered(counts: Record<string, number>): [string, number][] {
  return Object.entries(counts)
    .filter(([, n]) => n > 0)
    .sort(([a], [b]) => rank(a) - rank(b));
}

/** A position's changes per status; a reading stored before the counts existed is counted from
 * its changes' own statuses. */
export function reasonCounts(reason: { counts?: Record<string, number>; changes?: { status: string }[] }): Record<string, number> {
  if (reason.counts) return reason.counts;
  const counts: Record<string, number> = {};
  for (const change of reason.changes ?? []) counts[change.status] = (counts[change.status] ?? 0) + 1;
  return counts;
}

/** The reason panel's header line: "2 Änderungen: 2 beschrieben, Grund nicht genannt". */
export function countsText(counts: Record<string, number>): string {
  const entries = ordered(counts);
  const total = entries.reduce((sum, [, n]) => sum + n, 0);
  if (!total) return "keine Änderung gruppiert";
  return changeCount(total) + ": " + entries.map(([status, n]) => n + " " + reasonLabel(status)).join(" · ");
}

/** A status badge's text: a mixed position by its counts ("gemischt: 1 Grund genannt · 1 beschrieben"). */
export function reasonBadgeText(status: string, counts?: Record<string, number>): string {
  const entries = counts ? ordered(counts) : [];
  if (status !== "mixed" || !entries.length) return reasonLabel(status);
  return reasonLabel(status) + ": " + entries.map(([s, n]) => n + " " + (REASON_SHORT[s] ?? reasonLabel(s))).join(" · ");
}

/** The totals of the overview: per status, its positions and its changes (null where none are
 * counted: a mixed position has no change of its own status, an older summary counts no changes). */
export function reasonTotals(summary: Pick<ComparisonSummary, "reasons" | "reasons_by_change">): {
  status: string;
  positions: number;
  changes: number | null;
}[] {
  const byChange = summary.reasons_by_change;
  return REASON_ORDER.map((status) => ({
    status,
    positions: summary.reasons?.[status] ?? 0,
    changes: status === "mixed" || !byChange ? null : (byChange[status] ?? 0),
  }));
}

/** How the reading links a change to the commentary (the words of a content or context link). */
export function linkLabel(linkedBy: string | null | undefined, matched: string[] = []): string {
  const words = matched.length ? "«" + matched.join(", ") + "»" : "";
  switch (linkedBy) {
    case "named":
      return "der Abschnitt nennt die Position";
    case "designation":
      return "der Abschnitt nennt die Bezeichnung";
    case "content":
      return "der Abschnitt nennt die Position nicht; verknüpft über den Inhalt der Änderung" + (words ? " (" + words + ")" : "");
    case "context":
      return (
        "der Satz nennt die Position; " +
        (matched.length > 1 ? "die geänderten Nummern " + words + " stehen" : "die geänderte Nummer " + (words ? words + " " : "") + "steht") +
        " im Satz davor"
      );
    default:
      return "";
  }
}

/** The roles of a change's sentences, in the order the panel shows them. */
export const REASON_ROLES = ["reasons", "statements", "background", "validity"] as const;
export type ReasonRole = (typeof REASON_ROLES)[number];

/** "Grund laut Modell" since 24 December 2026: Erhan did not confirm every sentence shown as a reason,
 * and the rule fixed before his answers gives this title for that case (ADR-035, amendment). */
export const ROLE_TITLES: Record<ReasonRole, string> = {
  reasons: "Grund laut Modell",
  statements: "Beschreibt die Änderung",
  background: "Hintergrund",
  validity: "Gültigkeit",
};

/** A change's sentences of one role; a list absent in an older payload is empty. */
export function roleQuotes(change: ChangeReason, role: ReasonRole): ReasonQuote[] {
  return change[role] ?? [];
}

/** How a sentence of the deterministic brief reaches the position (ADR-029, no model). */
export function evidenceMatchLabel(evidence: { match: string; matched?: string[] }): string {
  const words = evidence.matched?.length ? " («" + evidence.matched.join(", ") + "»)" : "";
  switch (evidence.match) {
    case "number":
      return "nennt die Position";
    case "designation":
      return "nennt die Bezeichnung";
    case "content":
      return "beschreibt die Änderung über ihren Inhalt" + words + ", nennt die Position nicht";
    default:
      return "";
  }
}

export const OUTDATED_NOTICE =
  "Vergleich aus einer früheren Auswertung: ein erneuter Import erstellt ihn mit den aktuellen Regeln " +
  "(gespeicherte Lesungen werden wiederverwendet).";

/** A comparison built by an earlier derivation; one without the flag counts as current. */
export function isOutdated(info: { current?: boolean }): boolean {
  return info.current === false;
}

export const CHANGE_KIND_LABELS: Record<string, string> = {
  tax_points: "Taxpunkte",
  field: "Feld",
  added: "neu",
  removed: "gestrichen",
  text: "Text",
};

export const STEP_STATUS_LABELS: Record<string, string> = {
  pending: "ausstehend",
  running: "läuft",
  done: "erledigt",
  already_present: "bereits vorhanden",
  partial: "teilweise",
  failed: "fehlgeschlagen",
  interrupted: "unterbrochen",
};

/** The anchor that opens a reason quote at its page in the commentary original. */
export function quoteAnchor(quote: ReasonQuote, position: string): Anchor {
  return {
    position,
    claim: "commentary",
    role: "commentary",
    edition: quote.edition,
    document_sha256: quote.document_sha256,
    kind: "commentary_pdf",
    page: quote.page,
    mode: "text",
    find: [quote.text],
    status: null,
    stated: null,
    text: quote.text,
    bag_url: quote.source_url ? quote.source_url + "#page=" + quote.page : null,
  };
}

/** One line that says what a step of the import did (presentation only; counts verbatim). */
export function stepSummary(step: ImportStep): string {
  const c = (step.counts ?? {}) as Record<string, unknown>;
  const n = (key: string) => Number(c[key] ?? 0);
  switch (step.step) {
    case "tariffs":
      return step.status === "done" ? `${n("records_added")} Datensätze neu gespeichert` : "";
    case "comparison": {
      const counts = (c.counts ?? {}) as Record<string, number>;
      return c.affected === undefined
        ? ""
        : `${c.affected} Positionen betroffen: ${counts.changed ?? 0} Wert geändert, ${counts.added ?? 0} neu, ` +
            `${counts.removed ?? 0} gestrichen, ${c.text_only} nur Text`;
    }
    case "index": {
      if (c.published === undefined) return "";
      const docs = (c.documents ?? []) as { action: string }[];
      const added = docs.filter((d) => d.action === "added").length;
      return c.published
        ? `Revision ${c.revision} veröffentlicht: ${added} Dokument(e) neu, ${n("embedded")} Passagen eingebettet`
        : `keine neue Revision (Dateien unverändert, Revision ${c.revision}), ${n("embedded")} eingebettet`;
    }
    case "briefs":
      return step.status === "already_present" ? "Vergleich schon gespeichert: keine neuen Briefs" : c.positions !== undefined ? `${c.positions} Positionen` : "";
    case "reading":
      if (step.status === "running") return c.pairs === undefined ? `Abschnitt ${c.section} von ${c.sections}` : `Lesung ${c.pair} von ${c.pairs}`;
      return c.sections === undefined
        ? ""
        : `${c.sections} Abschnitte${c.pairs === undefined ? "" : `, ${c.pairs} Lesungen`}: ${n("model_calls")} Modellaufrufe, ${n("cache_hits")} aus dem Speicher` +
            ((c.failed as string[] | undefined)?.length ? `, nicht gelesen: ${(c.failed as string[]).join(", ")}` : "");
    case "reasons":
      return step.status === "already_present"
        ? "nichts neu geschrieben"
        : c.briefs_written === undefined
          ? ""
          : `${c.briefs_written} Briefs gespeichert`;
    default:
      return "";
  }
}

/** How a passage reached the agent: anchored by the brief, the passage that dates the position's
 * change, the one that reads on after a page break, found by the service's follow-up search, from
 * the fresh ranking, or found by the agent's own search. */
export type PassageHow = "brief" | "validity" | "continuation" | "followup" | "initial" | "search";

export const HOW_LABEL: Record<PassageHow, string> = {
  brief: "vom Brief mitgegeben",
  validity: "Gültigkeit der Änderung",
  continuation: "Fortsetzung nach dem Seitenumbruch",
  followup: "Nachsuche des Dienstes",
  initial: "Ranking",
  search: "Suche des Modells",
};

/** A commentary passage the agent was given or found. */
export interface AgentPassage {
  passage_id: string;
  edition: string;
  page: number;
  section: string | null;
  section_title: string | null;
  text: string;
  document_sha256: string | null;
  how: PassageHow;
  rank: number | null;
}

/** One follow-up search the service made for a position no supplied passage named. */
export interface AgentFollowUp {
  position: string;
  query: string;
  outcome: string;
  returned: string[];
  added: string[];
}

/** How the initial passages were chosen and what was stated beside the question. */
export interface AgentEvidence {
  mode: "brief" | "search_only";
  question: string;
  facts: string;
  /** The version of the facts' constant wording (absent in a run recorded before 2026-12-16). */
  facts_version?: string;
  seeded: string[];
  /** The positions whose dating passage found no place among the five (absent before 2026-12-16). */
  dates_without_place?: { position: string; passage_id: string; reason: string }[];
  follow_ups: AgentFollowUp[];
  agent_search_rounds: number;
  uncovered: string[];
  /** Where the agent's searches ran: the passage index revision of a persisted comparison. */
  search?: { source: "passage_index" | "in_memory_corpus"; schema?: string; revision?: number; database?: string };
  /** Who searched: the model's own searches and the service's follow-ups share one budget
   * (absent in a run recorded before 2026-12-03). The budget holds for each attempt, the follow-ups
   * counted in it; ``model`` counts over all attempts, ``left`` is what the last one did not use.
   * ``attempts`` is absent in a run recorded before 2026-12-23, whose ``model`` counts the last
   * attempt alone. */
  searches?: { budget: number; service: number; model: number; left: number; attempts?: number };
}

/** What the release gate made of one statement (tools/commentary_rag/answer_gate.py, #182). Only a
 * confirmed statement is part of the answer. */
export type StatementMark = "confirmed" | "withheld" | "unconfirmed" | "unchecked";

/** A released statement of the model: confirmed by every judge of the source check, or by the code
 * against the officially confirmed brief. ``index`` is its place in the model's answer (from 0). */
export interface AgentClaim {
  index: number;
  name: string;
  text: string;
  citations: string[];
  mark: "confirmed";
  confirmed_by: "judges" | "brief";
  /** Whether a judge read it (a claim the code confirms is released without one too). */
  judged: boolean;
  /** The amendment's place of a claim the code confirmed; empty for one the judges confirmed. */
  anchors: Anchor[];
}

/** A statement the gate did not release: its name, mark and plain reason. Its wording is in no
 * response of the API, only in the run record on disk. */
export interface AgentNotReleased {
  where: "claims" | "missing_evidence";
  index: number;
  name: string;
  mark: StatementMark;
  cause: string;
  reason: string;
}

/** The source check (#176) as the response names it: how many judges ran, never which, and no
 * probability (those are in the run record). */
export interface AgentSourceCheck {
  status: "off" | "ran" | "failed" | "not_checked";
  reason: string | null;
  judges: number;
  latency_s: number | null;
  cost_usd: number | null;
  versions?: Record<string, string>;
}

/** The second check (#184) in the mode the server set for its route: «baseline» (none), «shadow» (it
 * runs, and only the run record sees what it would have done) or «enforced» (a statement of the judges
 * is shown only when it finds it fully supported). The counts stand there only when it decides what is
 * shown; status, time and cost whenever it ran. */
export interface AgentSecondCheck {
  mode: "baseline" | "shadow" | "enforced";
  status: "ran" | "failed" | "not_asked" | null;
  asked: number | null;
  withheld: number | null;
  latency_s: number | null;
  cost_usd: number | null;
}

/** Per position, how the answer came out against the brief (a deterministic check). */
export interface AgentCheck {
  position: string;
  official_change: "reported" | "not_reported" | "n/a";
  commentary: "cited" | "not_cited" | "n/a";
  reason: "open_kept" | "asserted" | "not_named" | "n/a";
  /** Passages cited in a claim about from when the change applies that belong to other changes
   * (absent in a run checked before the list existed: none). */
  unrelated_citations?: string[];
}

export interface AgentVerification {
  status: "consistent" | "contradicted" | "not_checked";
  /** How many of the model's statements the gate released, of how many, and that as a sentence. */
  released: number;
  statements: number;
  summary: string;
  /** Why only code-confirmed statements are shown (the source check did not run); else null. */
  notice: string | null;
  not_released: AgentNotReleased[];
  /** The model's hints at missing evidence: counted, never shown (no check reads them as facts). */
  missing_evidence: { count: number; note: string | null };
  checks: AgentCheck[];
  source_check: AgentSourceCheck;
  /** Absent in a run recorded before it existed: read as «baseline». */
  second_check?: AgentSecondCheck;
  /** The third check: does a statement apply to the position asked about? There only where it decides what is shown. */
  position_check?: AgentSecondCheck;
}

export const CHECK_LABEL: Record<string, string> = {
  reported: "genannt",
  not_reported: "nicht genannt",
  cited: "zitiert",
  not_cited: "nicht zitiert",
  open_kept: "bleibt offen",
  asserted: "behauptet ohne Beleg",
  not_named: "nicht erwähnt",
};

/** The kinds of a refused answer's failing checks (analyst_api.ANSWER_PROBLEM_KINDS). */
export const PROBLEM_LABEL: Record<string, string> = {
  not_json: "kein JSON",
  not_an_object: "kein JSON-Objekt",
  missing_key: "Feld fehlt",
  unexpected_key: "unerwartetes Feld",
  schema_copied: "Form des Schemas statt einer Antwort",
  status_value: "Status ungültig",
  missing_evidence_shape: "fehlende Belege keine Textliste",
  claims_shape: "Aussagen keine Liste",
  claim_shape: "Aussage ohne genau Text und Belege",
  claim_type: "Aussage mit falschem Typ",
  citation_not_supplied: "zitiert eine nicht gelieferte Passage",
  other: "andere",
};

/** A refused answer's failing checks as one line; "" when the run names none. */
export function answerProblemsText(problems: Record<string, number> | null | undefined): string {
  const kinds = Object.entries(problems ?? {});
  if (kinds.length === 0) return "";
  return "Fehlgeschlagene Prüfungen: " + kinds.map(([k, n]) => `${PROBLEM_LABEL[k] ?? k} ${n}`).join(" · ");
}

/** Who searched in a run: "Suchen: Modell 0, Dienst 1 von 2"; with several attempts the model's
 * searches of all of them and the limit of each: "Suchen: Modell 3 in 2 Versuchen, Dienst 0,
 * höchstens 2 je Versuch". A run recorded before the count names the model's searches and the
 * service's follow-ups, with no budget made up. */
export function searchesText(run: {
  searches: unknown[];
  evidence?: { searches?: { budget: number; service: number; model: number; attempts?: number }; follow_ups?: unknown[] } | null;
}): string {
  const counted = run.evidence?.searches;
  if (counted?.attempts && counted.attempts > 1)
    return `Suchen: Modell ${counted.model} in ${counted.attempts} Versuchen, Dienst ${counted.service}, höchstens ${counted.budget} je Versuch`;
  if (counted) return `Suchen: Modell ${counted.model}, Dienst ${counted.service} von ${counted.budget}`;
  const service = run.evidence?.follow_ups;
  return `Suchen: Modell ${run.searches.length}` + (service ? `, Dienst ${service.length}` : "");
}

/** The model's searches under the attempt that asked for them, an attempt that asked for none too:
 * "Versuch 1 (Effort high): 1 Suche". Null for a run with one attempt, and for one recorded before
 * the searches named their attempt: its list is shown as it is. */
export function searchesByAttempt(
  run: Pick<AgentRunResponse, "searches" | "attempts"> & { evidence?: Pick<AgentEvidence, "searches"> | null },
): { heading: string; searches: AgentRunResponse["searches"] }[] | null {
  const attempts = run.evidence?.searches?.attempts ?? 1;
  if (attempts < 2) return null;
  return Array.from({ length: attempts }, (_, i) => {
    const searches = run.searches.filter((s) => s.attempt === i + 1);
    const effort = run.attempts?.[i]?.effort;
    const many = searches.length === 0 ? "keine Suche" : searches.length === 1 ? "1 Suche" : `${searches.length} Suchen`;
    return { heading: `Versuch ${i + 1}${effort ? ` (Effort ${effort})` : ""}: ${many}`, searches };
  });
}

/** A check's citations that belong to other changes, as one line; "" when there are none. */
export function unrelatedCitationsText(check: { unrelated_citations?: string[] }): string {
  const ids = check.unrelated_citations ?? [];
  return ids.length ? "Zitate ohne Bezug zur Position: " + ids.join(", ") : "";
}

/** What the code checks on every statement it lets through, beside the judges: each part has a test
 * that shows the check stop a violation (tools/commentary_rag/test_answer_gate.py reads this text). */
export const CODE_CHECKS = [
  "ob sie eine Passage zitiert oder der Code sie am Änderungsdokument bestätigt",
  "ob jede Zahl und jedes Datum im Text der zitierten Passagen steht, oder im amtlich bestätigten Brief, wenn der Code die Aussage bestätigt",
  "ob ein genannter Abschnitt der Abschnitt der zitierten Passagen ist",
  "ob eine genannte Passage die Zahlen der Aussage enthält",
  "ob ein Taxpunkt-Schritt (von A auf B) der gewählten Position dem Brief entspricht",
  "ob sie eine Änderung verneint, die der Brief belegt",
  "ob ihr Text vollständig ist und keine technischen Zeichen enthält, ausser bei Aussagen, die der Code am Änderungsdokument bestätigt",
];
/** A stored run predates the check of the text and lists only the checks in use at the time. */
const CHECKS_OF_A_STORED_RUN = 6;
export function codeChecksText(replay = false): string {
  const checks = replay ? CODE_CHECKS.slice(0, CHECKS_OF_A_STORED_RUN) : CODE_CHECKS;
  return "Der Code prüft bei jeder Aussage, " + checks.join("; ") + ". Alles Weitere entscheiden die Prüfmodelle.";
}

/** The headline of the checks: only when something was released, never a green sentence over an
 * empty answer. It says what holds of every shown statement, no more (#207): the code may confirm one
 * the judges did not, so not every check passed on each, and each mark names who confirmed it. */
export function verificationText(v: Pick<AgentVerification, "released">): string {
  return v.released > 0 ? "Jede übernommene Aussage ist bestätigt; bei jeder steht, von wem." : "";
}

/** What it means that no statement was released: how many the model wrote, that this says nothing about
 * the change itself, and where the reasons stand. */
export function nothingReleasedText({ statements: n, not_released }: Pick<AgentVerification, "statements" | "not_released">): string {
  const wrote =
    n === 0
      ? "Das Modell hat keine Aussage geschrieben."
      : n === 1
        ? "Das Modell hat 1 Aussage geschrieben, sie hat nicht alle Prüfungen bestanden."
        : `Das Modell hat ${n} Aussagen geschrieben, keine davon hat alle Prüfungen bestanden.`;
  return (
    wrote +
    " Das sagt nichts darüber, ob sich etwas geändert hat: Den Stand aus den amtlichen Dokumenten zeigt oben «Amtliche Änderung»." +
    (not_released.length ? " Der Grund je Aussage steht unter «Nicht übernommen»." : "")
  );
}

/** The causes of a statement held because the second check gave no usable verdict on it (answer_gate.py). */
const NO_VERDICT = ["judge_no_verdict", "judge_quote_invalid"];

/** What the gate's notice leaves open where the second check gave no usable verdict: which statements
 * it means, that they are not called false, and which ones it counts. Null where it means none. */
export function gateNoticeText(
  v: Pick<AgentVerification, "notice" | "statements" | "not_released" | "second_check">,
): string | null {
  const held = v.not_released.filter((s) => NO_VERDICT.includes(s.cause));
  if (!v.notice || !held.length) return null;
  // A contradictory reply is a completed check. The gate names it in the reason, under the shared no-verdict cause.
  const contradiction = held.some((s) => s.cause === "judge_no_verdict" && s.reason.endsWith("(Urteil widerspricht sich selbst)"));
  const asked = v.second_check?.status === "ran" ? v.second_check.asked : null;
  const counted = asked === 1 ? "die 1 Aussage, die bis zur zweiten Prüfung kam" : `die ${asked} Aussagen, die bis zur zweiten Prüfung kamen`;
  return (
    `Betroffen: ${held.map((s) => s.name).join(", ")}. ` +
    `Das heisst nicht, dass sie falsch ${held.length === 1 ? "ist" : "sind"}` +
    (contradiction ? "." : ", nur dass ihre Prüfung nicht zu Ende kam.") +
    (asked !== null && asked < v.statements ? ` Der Hinweis zählt nur ${counted}; geschrieben hat das Modell ${v.statements}.` : "")
  );
}

/** Which checks ran on an answer, as one line. A replayed answer was not checked now; a mock run
 * ran nothing. When the source check did not run, the gate's notice says why and what follows. */
export function checksRanText(
  source: AgentSourceCheck | undefined,
  replay = false,
  mock = false,
  second?: AgentSecondCheck,
  third?: AgentSecondCheck,
): string {
  if (mock)
    return "Mock-Antwort aus den Testdaten: kein Modell und keine Prüfung lief; die Markierungen sind die der Testdaten.";
  if (replay)
    return "Gespeicherte Antwort: die Prüfergebnisse sind die aufgezeichneten; bei der Wiedergabe lief keine Prüfung neu.";
  if (!source || source.status !== "ran") return "Nur Code-Prüfungen.";
  return `Code-Prüfungen und Quellenprüfung durch ${source.judges} Prüfmodell${source.judges === 1 ? "" : "e"}${spentText(source)}.${secondCheckText(second)}${thirdCheckText(third)}`;
}

/** How long a check took and what it cost, in brackets; "" when nobody measured it. */
function spentText({ latency_s, cost_usd }: Pick<AgentSourceCheck, "latency_s" | "cost_usd">): string {
  if (latency_s === null) return "";
  return ` (${latency_s.toFixed(1)} s${cost_usd === null ? "" : `, USD ${cost_usd.toFixed(4)}`})`;
}

/** What the second check did for what is shown, as the sentence after the source check's. */
function secondCheckText(second: AgentSecondCheck | undefined): string {
  if (second?.mode === "shadow") return ` Eine zweite Prüfung läuft zur Beobachtung mit und entscheidet hier nichts${spentText(second)}.`;
  if (second?.mode !== "enforced") return "";
  if (second.status === "failed") return " Die zweite Prüfung lieferte kein verwertbares Ergebnis.";
  if (!second.asked) return " Für die zweite Prüfung blieb keine Aussage.";
  return ` Zweite Prüfung von ${second.asked} Aussage${second.asked === 1 ? "" : "n"}${spentText(second)}.`;
}

/** What the third check, on the position asked about, did for what is shown, as the sentence after the second one's. */
function thirdCheckText(third: AgentSecondCheck | undefined): string {
  if (third?.mode !== "enforced") return "";
  if (third.status === "failed") return " Die dritte Prüfung lieferte kein verwertbares Ergebnis.";
  if (!third.asked) return " Für die dritte Prüfung blieb keine Aussage.";
  return ` Dritte Prüfung von ${third.asked} Aussage${third.asked === 1 ? "" : "n"}${spentText(third)}.`;
}

/** One fresh run of the bounded agent (generated text: shown on the labelled AI surface). */
export interface AgentRunResponse {
  run_id: string;
  brief_run_id: string | null;
  created_at: string;
  provider: { route: string; model: string; base: string };
  question: string;
  editions: string[];
  outcome: string;
  detail: string | null;
  /** The released statements; null when the run has no accepted answer. */
  answer: { claims: AgentClaim[] } | null;
  passages: AgentPassage[];
  /** The model's searches over all attempts, in order; ``attempt`` (from 1) is the one that asked
   * (absent in a run recorded before 2026-12-23, which lists the last attempt's alone). */
  searches: { attempt?: number; record: Record<string, unknown>; arguments: Record<string, unknown> | null }[];
  calls: { call: number; tool_choice: string | null; counted_input_tokens: number; usage: Record<string, number> | null; cost_usd: number; stop_reason: string | null; effort?: string | null }[];
  evidence: AgentEvidence;
  verification: AgentVerification;
  cost_usd: number;
  elapsed_ms: number;
  books: { ledger: string; limit_usd: number };
  /** A refused answer's failing checks by kind and count (#163); absent in older records. */
  answer_problems?: Record<string, number> | null;
  /** A stored run replayed, not generated now. The API's stored-runs route sends it with the
   * comparison runs of 20 December 2026, and the console's mock (tests/mock-analyst.mjs) with its
   * recorded runs. A run the API generates carries neither replay nor mock
   * (test_stored_runs.py, test_a_fresh_run_carries_neither_replay_nor_mock). */
  replay?: boolean;
  /** Sent only by the console's mock for its hand-written test runs (tests/fixtures/
   * analyst-claude-cases.json): no model and no check ran. The real API never sends it. */
  mock?: boolean;
  /** The Claude route's attempts (#179), in order; empty on the local route and in older records. */
  attempts?: AgentAttempt[];
  /** Why a run ends without an answer although it was asked again or said nothing, in German. */
  notice?: string | null;
  /** Per released statement that cites a passage, by its place in the model's answer: where the cited
   * section names each asked position, or that the code does not find it there
   * (tools/commentary_rag/position_link.py). Read after the release gate and no part of it; a stored
   * run has none. */
  position_links?: { index: number; lines: PositionLinkLine[] }[];
}

/** One line about the source of a statement, never about the statement: the service's own words. */
export interface PositionLinkLine {
  positions: string[];
  kind: "number" | "name" | "heading" | "footnote" | "section" | "other_heading" | "correction" | "none";
  passage_id: string;
  text: string;
}

/** Stands once below the statements when at least one of them has such a line. */
export const POSITION_LINK_NOTE =
  "Die Zeilen «Zur Quelle, nicht zur Aussage» stammen vom Code. Sie sagen nur, wo der zitierte Abschnitt die Position nennt. " +
  "Ob die Aussage stimmt oder für diese Position gilt, sagen sie nicht.";

/** Stands once with every draft and every list of a model's statements: the two faults with amounts that no check
 * finds yet (docs/architecture/11-risks-and-limits.md), and which answer is valid. */
export const AMOUNT_NOTE =
  "Ein Sprachmodell kann einen Betrag der falschen Position zuordnen oder einen Vorschlag als Entscheid darstellen. " +
  "Gültig ist die Antwort, die Code baut.";

/** One attempt of the Claude route (#179): the effort it asked at, how it ended, what it cost, how
 * many searches the model asked for in it (absent in a run recorded before 2026-12-23). */
export interface AgentAttempt {
  effort: string;
  case?: string | null;
  outcome: string;
  detail: string | null;
  cost_usd: number;
  searches?: number;
}

/** Why the cost books refused or stopped a run, by its own code: the sentence of the product page (analyst_api._BOOKS_REFUSE). */
const BOOKS_REFUSE: Partial<Record<string, string>> = {
  budget: OUTCOMES.budget,
  admission_budget: OUTCOMES.budget,
  budget_changed: OUTCOMES.books_other_limit,
  ledger_damaged: OUTCOMES.books_unreadable,
  books_unreadable: OUTCOMES.books_unreadable,
  locked: OUTCOMES.books_unwritable,
  books_not_saved: OUTCOMES.books_unwritable,
  reservation_not_saved: OUTCOMES.books_unwritable,
  release_not_saved: OUTCOMES.books_unwritable,
  settlement_not_saved: OUTCOMES.books_unwritable,
};

/** The sentence for a run or an attempt the cost books refused or stopped; undefined for any other end. */
function booksText(a: Pick<AgentAttempt, "outcome" | "detail">): string | undefined {
  return (a.outcome === "refused" || a.outcome === "persistence_error") && a.detail ? BOOKS_REFUSE[a.detail] : undefined;
}

const NOT_RECORDED = "Lauf nicht aufgezeichnet: kein weiterer Modellaufruf";
const BOOKED = "Lauf schon verbucht: kein weiterer Modellaufruf";

/** Every other end the loop knows (evidence_agent.py), by its own detail or else by its outcome. */
const ENDS: Partial<Record<string, string>> = {
  answer: "Antwort erhalten",
  empty_answer: "leere Antwort",
  stop_refusal: OUTCOMES.refused_by_model,
  timeout: OUTCOMES.timeout,
  model_mismatch: OUTCOMES.model_mismatch,
  unreadable_count: OUTCOMES.protocol_error,
  unreadable_response: OUTCOMES.protocol_error,
  input_over_limit: OUTCOMES.input_too_long,
  time_budget_changed: "Zeitlimit geändert, die Kostenbücher gelten noch für das alte: kein weiterer Modellaufruf",
  case_redefined: "Lauf schon mit einer anderen Frage verbucht: kein weiterer Modellaufruf",
  already_run: BOOKED,
  call_id_taken: BOOKED,
  baseline_not_saved: NOT_RECORDED,
  request_not_saved: NOT_RECORDED,
  response_not_saved: NOT_RECORDED,
  deadline: OUTCOMES.timeout,
  provider_error: OUTCOMES.provider_error,
  incomplete_generation: OUTCOMES.incomplete,
  invalid_answer: OUTCOMES.protocol_error,
  protocol_error: OUTCOMES.protocol_error,
  spending_stop: "Aufruf teurer als vorgesehen: kein weiterer Modellaufruf",
};

/** How a run or one of its attempts ended, in plain words; the run record keeps the code. */
export function endText(a: Pick<AgentAttempt, "outcome" | "detail">): string {
  const status = /^http_(\d+)$/.exec(a.detail ?? "")?.[1]; // the number says whether a key was refused or the provider was busy
  return booksText(a) ?? ENDS[a.detail ?? ""] ?? (ENDS[a.outcome] ?? a.outcome) + (status ? ` (HTTP ${status})` : "");
}

/** How an attempt ended: only the route that thinks has attempts, and only there the limit goes to thinking. */
export function attemptOutcomeText(a: Pick<AgentAttempt, "outcome" | "detail">): string {
  if (a.outcome === "incomplete_generation" && a.detail === "stop_max_tokens")
    return "Ausgabelimit mit Nachdenken ausgeschöpft, keine Antwort";
  return endText(a);
}

/** One attempt as one line: "Versuch 1: Effort high · Antwort erhalten · USD 0.0921". */
export function attemptText(a: AgentAttempt, n: number): string {
  return `Versuch ${n}: Effort ${a.effort} · ${attemptOutcomeText(a)} · USD ${a.cost_usd.toFixed(4)}`;
}

/** The pages of the amendment a code-confirmed statement was checked at: "Änderungsdokument S. 25". */
export function amendmentPages(anchors: Anchor[]): string {
  const pages = Array.from(new Set(anchors.map((a) => a.page).filter((p) => p !== null)));
  return pages.length ? "Änderungsdokument S. " + pages.join(" und S. ") : "Änderungsdokument";
}

/** Whether the reader can open the place a released statement rests on: the amendment's row for one
 * the code confirmed, a passage of this run for one the judges confirmed. The service releases no
 * other (answer_gate.py, #194); the console shows none as confirmed either. */
export function hasPlace(claim: Pick<AgentClaim, "confirmed_by" | "anchors" | "citations">, passages: Map<string, AgentPassage>): boolean {
  if (claim.confirmed_by === "brief")
    return claim.anchors.some((a) => a.claim === "official_amendment" && a.document_sha256 && a.page);
  return claim.citations.some((id) => passages.get(id)?.document_sha256);
}

/** A statement that reached the console without such a place, as one that is not taken over. */
export const withoutPlace = (claim: AgentClaim): AgentNotReleased => ({
  where: "claims",
  index: claim.index,
  name: claim.name,
  mark: "withheld",
  cause: "no_checked_place",
  reason: "Die Prüfung konnte für die Aussage keinen prüfbaren Quellenort feststellen",
});

/** Who confirmed a released statement. */
export function confirmedText(claim: Pick<AgentClaim, "confirmed_by" | "anchors">): string {
  return claim.confirmed_by === "brief" ? `bestätigt (Code, ${amendmentPages(claim.anchors)})` : "bestätigt (Prüfmodelle)";
}

export const MARK_LABEL: Record<Exclude<StatementMark, "confirmed">, string> = {
  withheld: "zurückgehalten",
  unconfirmed: "nicht bestätigt",
  unchecked: "nicht geprüft",
};

/** What each mark means, in plain words: who confirmed a statement, and that one not taken over is
 * not part of the answer. A judge's verdict is said as a judgment, a code check as what the code
 * could or could not confirm (#207). */
export const MARK_MEANING: Record<"judges" | "brief" | Exclude<StatementMark, "confirmed">, string> = {
  judges:
    "Alle Prüfmodelle bewerten die Aussage als in den zitierten Passagen belegt, und jede Zahl und jedes Datum darin steht im Text dieser Passagen.",
  brief:
    "Der Code hat jeden Bestandteil der Aussage mit dem Brief abgeglichen, dessen Werte das amtliche Änderungsdokument auf der genannten Seite bestätigt.",
  withheld:
    "Eine Prüfung hält die Aussage zurück: Der Code konnte sie anhand der amtlichen Belege nicht bestätigen, ein Prüfmodell bewertet sie als widersprüchlich, sie zitiert keine passende Passage, oder die Prüfung konnte sie nicht eindeutig zuordnen. Sie ist nicht Teil der Antwort.",
  unconfirmed:
    "Nicht alle Prüfmodelle haben die Aussage mit der erforderlichen Sicherheit bestätigt, oder die Zahlenprüfung konnte eine ihrer Angaben nicht bestätigen. Sie ist nicht Teil der Antwort.",
  unchecked: "Kein Prüfmodell hat die Aussage gelesen, und der Code allein kann sie nicht bestätigen. Sie ist nicht Teil der Antwort.",
};

/** What a mark means in an answer: where the second check decides (#184), the judges' mark stands
 * for both checks, and a statement can be missing for the second one's sake. The same holds for the
 * third check, on the position asked about, where that one decides. */
export function markMeaning(mark: keyof typeof MARK_MEANING, mode?: AgentSecondCheck["mode"], third?: AgentSecondCheck["mode"]): string {
  const meaning = withSecondCheck(mark, mode);
  if (third !== "enforced") return meaning;
  if (mark === "judges") return meaning + " Eine dritte Prüfung hat bestätigt, dass die Aussage für die gefragte Position gilt.";
  if (mark === "unconfirmed")
    return meaning.replace(". Sie ist", ", oder die dritte Prüfung konnte nicht bestätigen, dass sie für die gefragte Position gilt. Sie ist");
  return meaning;
}

function withSecondCheck(mark: keyof typeof MARK_MEANING, mode?: AgentSecondCheck["mode"]): string {
  const meaning = MARK_MEANING[mark];
  if (mode !== "enforced") return meaning;
  if (mark === "judges")
    return meaning + " Danach hat das zweite Prüfmodell sie als vollständig belegt bewertet und ihre Belege wörtlich aus diesen Passagen zitiert.";
  if (mark === "unconfirmed")
    return meaning.replace(
      ". Sie ist",
      ", oder das zweite Prüfmodell bewertet sie nicht als vollständig belegt, oder die zweite Prüfung lieferte kein verwertbares Ergebnis. Sie ist",
    );
  return meaning;
}

/** One position's official change for the first line of an answer, from the brief alone. */
export interface OfficialLine {
  position: string;
  /** The tax-point step, only where the amendment states it and no official source disagrees. */
  step: Change | null;
  /** The date of the later edition, the one that carries the step or the changed text, only where
   * the brief supports it. Never a statement on when one position's change enters into force. */
  validFrom: string | null;
  /** Why a line that shows a text change has no date, one of NO_DATE. */
  noDate: string | null;
  /** What the brief says instead, in plain words, for a position without a confirmed step. */
  state: string | null;
  /** The position's place in the amendment, where the amendment confirms the brief. */
  anchor: Anchor | null;
}

/** The reasons a text change is shown without a date. */
const NO_DATE = {
  contradicted: "kein Datum, weil der Kommentar ein anderes Datum nennt als die Fassung (siehe «Abdeckung»)",
  edition: "kein Datum, weil der Brief kein Datum der Fassung belegt",
  notListed: "kein Datum, weil das Änderungsdokument die Position nicht aufführt",
  noPlace: "kein Datum, weil der Brief keine bestätigte Stelle im Änderungsdokument hat",
};

/** Where the reader finds the wording of a text change: the brief's card above the answer, or, for
 * a position of a pair whose card the drawer does not show, the question's evidence above it. */
export const WORDING_IN_BRIEF = "im Brief oben";
export const WORDING_IN_QUESTION = "oben unter «Belege der Frage»";

/** The official line of a position: no model, and no value but the brief's own. */
export function officialLine(item: PositionBrief, anchors: Anchor[], wording: string = WORDING_IN_BRIEF): OfficialLine {
  const part = (name: string) => item.coverage.find((c) => c.part === name);
  const parts = ["values", "official_amendment", "list_pdf"].map(part);
  const step = item.changes.find((c) => c.field === "tax_points") ?? null;
  // a position whose value stays may be absent from the amendment (not_applicable): no doubt then
  const clear = (c?: Coverage) => c?.status === "supported" || (!step && c?.status === "not_applicable");
  const doubt = parts.find((c) => !clear(c));
  const anchor = parts.every(clear)
    ? (anchors.find((a) => a.position === item.bag_code && a.claim === "official_amendment" && a.status === "confirmed") ?? null)
    : null;
  const contradicted = part("in_force")?.status === "conflict";
  const edition = part("effective_date")?.status === "supported" ? item.valid_from : null;
  if (step && anchor) {
    return { position: item.bag_code, step, validFrom: contradicted ? null : edition, noDate: null, state: null, anchor };
  }
  const columns = item.text_changes.map((t) => t.column).join(", ");
  const state =
    step || doubt
      ? `amtlich nicht bestätigt (${doubt?.detail ?? "keine Stelle im Änderungsdokument"})`
      : [
          item.status === "unchanged" || item.status === "changed" ? "Taxpunkte unverändert" : (STATUS_LABELS[item.status] ?? item.status),
          columns ? `veröffentlichter Text geändert (${columns}), Wortlaut vorher und nachher ${wording}` : "",
        ]
          .filter(Boolean)
          .join("; ");
  const line = { position: item.bag_code, step: null, validFrom: null, noDate: null, state, anchor };
  // only a line that shows a text change of a position still listed has a date, or a reason for none
  if (step || doubt || !columns || item.status === "removed") return line;
  if (contradicted) return { ...line, noDate: NO_DATE.contradicted };
  if (!edition) return { ...line, noDate: NO_DATE.edition };
  if (anchor) return { ...line, validFrom: edition };
  // the brief's own words where it read the amendment and the position is not in it (change_brief.py)
  const notListed = part("official_amendment")?.detail.startsWith("nennt die Position nicht");
  return { ...line, noDate: notListed ? NO_DATE.notListed : NO_DATE.noPlace };
}

/** A position whose change the question's evidence shows (QuestionEvidence.tsx): a published text
 * changed and no tax-point step, which the answer's official line shows with its amendment place. */
export function showsTextChange(item: PositionBrief): boolean {
  return item.text_changes.length > 0 && !item.changes.some((c) => c.field === "tax_points");
}

// a remark that names a referenced document's version: «Gemäss Referenzdokument "…", gültig ab
// 01.02.2026» (the analysis list's remarks, pair B of the demo); a closed form, nothing else matches
const REFERENCE_VERSION = /^Gemäss Referenzdokument\s+"[^"]+",\s+gültig ab (\d{2}\.\d{2}\.\d{4}),/;

/** What a remark's «gültig ab» date names, where the remark is the closed form of a referenced
 * document's version: never the date from which the position's change applies. */
export function remarkDateNote(text: string | null): string | null {
  const found = text ? REFERENCE_VERSION.exec(text) : null;
  if (!found) return null;
  return `«gültig ab ${found[1]}» in der Bemerkung: Version des Referenzdokuments, nicht der Beginn der Gültigkeit der Position`;
}

/** An RFC 7807 problem as the API and the BFF return it. */
export interface Problem {
  title: string;
  status: number;
  detail: string;
}

/** The BFF path of an API path: /api/v1/... becomes /api/analyst/... */
export function bffPath(apiPath: string): string {
  return apiPath.replace(/^\/api\/v1\//, "/api/analyst/");
}

/** The positions of a free-text field ("4700.00, 1368.00 6107.35"), in order, without repeats. */
export function parsePositions(raw: string): string[] {
  const found = raw.split(/[\s,;]+/).map((p) => p.trim()).filter(Boolean);
  return Array.from(new Set(found));
}

const MONTHS = [
  "Januar", "Februar", "März", "April", "Mai", "Juni",
  "Juli", "August", "September", "Oktober", "November", "Dezember",
];

/** "2026-07-01" as "1. Juli 2026" (presentation only; the ISO date stays the key). */
export function longDate(iso: string | null | undefined): string {
  if (!iso) return "";
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso);
  if (!match) return iso;
  return `${Number(match[3])}. ${MONTHS[Number(match[2]) - 1]} ${match[1]}`;
}

/** German labels of the brief's vocabulary, as change_brief.render uses them. */
export const FIELD_LABELS: Record<string, string> = {
  tax_points: "Taxpunkte",
  price_chf: "Preis (CHF)",
  unit: "Einheit",
  category: "Kategorie",
  "designation.de": "Bezeichnung (de)",
  "designation.fr": "Bezeichnung (fr)",
  "designation.it": "Bezeichnung (it)",
};

export const PART_LABELS: Record<string, string> = {
  values: "Werte vorher/nachher",
  commentary_values: "Werte im Kommentar",
  official_amendment: "Amtliche Änderung",
  list_pdf: "Amtliche Liste (PDF)",
  reason: "Begründung",
  effective_date: "Gültig ab",
  in_force: "Inkrafttreten laut Kommentar",
  pages: "Seitenangaben",
};

export const STATE_LABELS: Record<string, string> = {
  supported: "belegt",
  found: "gefunden",
  conflict: "Widerspruch",
  to_check: "zu prüfen",
  open: "offen",
  not_applicable: "nicht anwendbar",
};

export const STATUS_LABELS: Record<string, string> = {
  changed: "geändert",
  added: "neu",
  removed: "gestrichen",
  unchanged: "Wert unverändert",
};

export const VERDICT_LABELS: Record<string, string> = {
  confirmed: "bestätigt",
  conflict: "Widerspruch zu den eingefrorenen Werten",
  ambiguous: "mehrdeutig",
  to_check: "zu prüfen, nicht gewertet",
  unreadable: "nicht lesbar",
  not_checked: "nicht geprüft",
};

export const CLAIM_LABELS: Record<string, string> = {
  official_amendment: "Amtliche Änderung",
  list_pdf_from: "Amtliche Liste, frühere Fassung",
  list_pdf_mid: "Amtliche Liste, Zwischenfassung",
  list_pdf_to: "Amtliche Liste, spätere Fassung",
  commentary: "BAG-Kommentar",
  commentary_content: "BAG-Kommentar, Satz über den Inhalt der Änderung",
  commentary_value: "Zahl im BAG-Kommentar",
  in_force: "Inkrafttreten laut Kommentar",
  workbook: "Arbeitsmappe (Excel, Quelle der Werte)",
};

export const ROLE_LABELS: Record<string, string> = {
  official_list: "Amtliche Liste",
  official_amendment: "Amtliche Änderung (Anhang 3 KLV)",
  commentary: "Erläuternder Kommentar des BAG (keine Tarifquelle)",
};
