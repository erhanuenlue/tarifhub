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
}

/* ----------------------------------------------------------------------------------------------
 * The section reading's labels (Erhan's decision of 2026-12-03). The statuses and links are the
 * local model's assignments checked in code: AI output, shown only on the labelled AI surface.
 * -------------------------------------------------------------------------------------------- */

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

export const ROLE_TITLES: Record<ReasonRole, string> = {
  reasons: "Grund (direkt)",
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
      if (step.status === "running") return `Abschnitt ${c.section} von ${c.sections}`;
      return c.sections === undefined
        ? ""
        : `${c.sections} Abschnitte: ${n("model_calls")} Modellaufrufe, ${n("cache_hits")} aus dem Speicher` +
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

/** How a passage reached the agent: anchored by the brief, found by the service's follow-up
 * search, from the fresh ranking, or found by the agent's own search. */
export type PassageHow = "brief" | "followup" | "initial" | "search";

export const HOW_LABEL: Record<PassageHow, string> = {
  brief: "vom Brief geprüft",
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
  seeded: string[];
  follow_ups: AgentFollowUp[];
  agent_search_rounds: number;
  uncovered: string[];
  /** Where the agent's searches ran: the passage index revision of a persisted comparison. */
  search?: { source: "passage_index" | "in_memory_corpus"; schema?: string; revision?: number };
  /** Who searched: the model's own searches and the service's follow-ups share one budget
   * (absent in a run recorded before 2026-12-03). */
  searches?: { budget: number; service: number; model: number; left: number };
}

/** A statement of the answer that the verified evidence contradicts: withheld, never rewritten. */
export interface AgentWithheld {
  where: "claims" | "missing_evidence";
  index: number;
  text: string;
  positions: string[];
  kind: string;
  reason: string;
  /** Set when the source check withheld it (#176): the passage that contradicts the statement
   * (the first, when the judge read several together: passage_ids names each), the judge's
   * probability and the judge's name. */
  passage_id?: string;
  passage_ids?: string[];
  probability?: number;
  judge?: string;
}

/** A statement the source check could not confirm against its passages (#176): shown apart,
 * never as established. */
export interface AgentUnconfirmed {
  where: "claims" | "missing_evidence";
  index: number;
  text: string;
  positions: string[];
  kind: "not_confirmed";
  cause: string;
  reason: string;
}

/** One judge of the source check as it ran. */
export interface AgentJudge {
  name: string;
  model: string;
  threshold: number;
  latency_s: number;
  cost_usd: number;
  calls: number;
  failed: number;
  error?: string | null;
}

/** The source check (#176): typed decision models read each statement against the verbatim
 * passages after the code checks. "off" when no judge is configured. */
export interface AgentSourceCheck {
  status: "off" | "ran" | "failed" | "not_checked";
  reason?: string;
  policy?: string;
  judges: AgentJudge[];
  latency_s?: number;
  cost_usd?: number;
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
  withheld: AgentWithheld[];
  checks: AgentCheck[];
  /** Absent in a run recorded before the source check (#176): then only the code checks ran. */
  unconfirmed?: AgentUnconfirmed[];
  source_check?: AgentSourceCheck;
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

/** Who searched in a run: "Suchen: Modell 0, Dienst 1 von 2". A run recorded before the count
 * names the model's searches and the service's follow-ups, with no budget made up. */
export function searchesText(run: {
  searches: unknown[];
  evidence?: { searches?: { budget: number; service: number; model: number }; follow_ups?: unknown[] } | null;
}): string {
  const counted = run.evidence?.searches;
  if (counted) return `Suchen: Modell ${counted.model}, Dienst ${counted.service} von ${counted.budget}`;
  const service = run.evidence?.follow_ups;
  return `Suchen: Modell ${run.searches.length}` + (service ? `, Dienst ${service.length}` : "");
}

/** A check's citations that belong to other changes, as one line; "" when there are none. */
export function unrelatedCitationsText(check: { unrelated_citations?: string[] }): string {
  const ids = check.unrelated_citations ?? [];
  return ids.length ? "Zitate ohne Bezug zur Position: " + ids.join(", ") : "";
}

/** Withheld kinds no evidence contradicts: the brief cannot check them (the wording leaves open
 * which position a tax-point step belongs to, or the brief names no date from which the change
 * applies). */
const NOT_CHECKABLE = new Set(["uncheckable", "validity_open"]);

/** Withheld kinds that no evidence contradicts but that their citations do not carry: a date or a
 * reason resting only on passages of other changes or not naming the position. A denied reason the
 * brief finds ("reason") is contradicted, not unsupported. */
const UNSUPPORTED = new Set(["validity_citation", "reason_citation"]);

/** Withheld kinds that cite no passage at all: a claim with an empty citation list (#135). Missing
 * evidence cites none by design and is never withheld for that. */
const UNCITED = new Set(["uncited"]);

/** Withheld kinds of the source check (#176): a judge read a supplied passage as contradicting a
 * claim, or as stating what a missing-evidence entry calls missing. */
const SOURCE = new Set(["source_contradicts", "gap_stated_by_source"]);

// Every other withheld kind the verified evidence contradicts: a denied change, relationship,
// reason, validity or mention, a tax-point step ("value"), an effective date ("validity_date"), and
// since #135 one tax-point value the brief does not have for the position ("single_value") and a
// changed position called "unverändert" or a kept one called "gestrichen" ("position_status").

/** The headline of the check against the brief: how many statements were withheld, and why, and
 * what the check covers. */
export function verificationText(v: Pick<AgentVerification, "status" | "withheld">): string {
  // what the check covers, said with every headline: content of another kind is shown unchecked
  const CHECK_SCOPE =
    "Geprüft: ob jede Aussage eine Passage zitiert, Taxpunkt-Schritte und einzelne Taxpunktwerte, " +
    "«unverändert» und «gestrichen», verneinte Änderungen, Erwähnungen, Zusammenhänge und Begründungen " +
    "sowie Daten des Inkrafttretens; anderen Inhalt prüft der Brief nicht.";
  if (v.status === "consistent")
    return `Gegen den Brief geprüft: keine Aussage widerspricht den verifizierten Belegen. ${CHECK_SCOPE}`;
  const open = v.withheld.filter((w) => NOT_CHECKABLE.has(w.kind)).length;
  const unsupported = v.withheld.filter((w) => UNSUPPORTED.has(w.kind)).length;
  const uncited = v.withheld.filter((w) => UNCITED.has(w.kind)).length;
  const source = v.withheld.filter((w) => SOURCE.has(w.kind)).length;
  const contradicted = v.withheld.length - open - unsupported - uncited - source;
  const head = `Gegen den Brief geprüft: ${v.withheld.length} Aussage(n) zurückgehalten`;
  const all: [number, string, string][] = [
    [contradicted, "widersprechen den verifizierten Belegen", "weil die verifizierten Belege ihnen widersprechen"],
    [source, "widersprechen laut Quellenprüfung einer Passage", "weil laut Quellenprüfung eine Passage ihnen widerspricht"],
    [unsupported, "belegen ihre Zitate nicht", "weil ihre Zitate sie nicht belegen"],
    [uncited, "zitieren keine Passage", "weil sie keine Passage zitieren"],
    [open, "kann der Brief nicht prüfen", "weil der Brief sie nicht prüfen kann"],
  ];
  const parts = all.filter(([n]) => n > 0);
  if (parts.length === 1) return `${head}, ${parts[0][2]}. ${CHECK_SCOPE}`;
  return `${head}: ${parts.map(([n, text]) => `${n} ${text}`).join(", ")}. ${CHECK_SCOPE}`;
}

/** Which checks ran on an answer, as one line (#176). A replayed answer was not checked now: its
 * line names the judges its record holds as recorded (the verdicts below come from the record).
 * A run recorded before the source check ran the code checks only; a mock run ran nothing. */
export function checksRanText(source: AgentSourceCheck | undefined, replay = false, mock = false): string {
  if (mock)
    return "Mock-Antwort aus den Testdaten: kein Modell und keine Prüfung lief; die Markierungen sind die der Testdaten.";
  const names = (source?.judges ?? []).map((j) => j.name).join(", ");
  if (replay) {
    const again = "bei der Wiedergabe nicht neu ausgeführt.";
    if (source?.status === "ran")
      return `Gespeicherte Antwort: Code-Prüfungen und Quellenprüfung (${names}) wie aufgezeichnet; ${again}`;
    if (source?.status === "failed")
      return `Gespeicherte Antwort: die aufgezeichnete Quellenprüfung (${names}) ist fehlgeschlagen; ${again}`;
    return "Nur Code-Prüfungen (gespeicherte Antwort: die Quellenprüfung lief bei der Wiedergabe nicht).";
  }
  if (!source || source.status === "not_checked") return "Nur Code-Prüfungen.";
  if (source.status === "off") {
    if (source.reason === "no judge key set") return "Nur Code-Prüfungen (Quellenprüfung aus: kein Schlüssel gesetzt).";
    return "Nur Code-Prüfungen (Quellenprüfung ausgeschaltet).";
  }
  if (source.status === "failed")
    return `Code-Prüfungen; die Quellenprüfung (${names}) ist fehlgeschlagen: keine Aussage gilt als bestätigt.`;
  const cost = source.cost_usd === undefined ? "" : `, USD ${source.cost_usd.toFixed(4)}`;
  const took = source.latency_s === undefined ? "" : ` (${source.latency_s.toFixed(1)} s${cost})`;
  return `Code-Prüfungen und Quellenprüfung: ${names}${took}.`;
}

/** The statements of an answer that may be shown as they stand: every one the checks did not
 * withhold and the source check did not leave unconfirmed (those are listed apart). */
export function shownStatements(run: Pick<AgentRunResponse, "answer" | "verification">): {
  claims: { text: string; citations: string[] }[];
  missing: string[];
} {
  const shown = shownWithIndex(run);
  return { claims: shown.claims.map((c) => c.claim), missing: shown.missing.map((m) => m.text) };
}

/** The shown statements with their index in the answer, so the panel numbers them as the marks do. */
export function shownWithIndex(run: Pick<AgentRunResponse, "answer" | "verification">): {
  claims: { claim: { text: string; citations: string[] }; index: number }[];
  missing: { text: string; index: number }[];
} {
  const held = new Set(
    [...(run.verification?.withheld ?? []), ...(run.verification?.unconfirmed ?? [])].map(
      (w) => w.where + ":" + w.index,
    ),
  );
  return {
    claims: (run.answer?.claims ?? [])
      .map((claim, index) => ({ claim, index }))
      .filter(({ index }) => !held.has("claims:" + index)),
    missing: (run.answer?.missing_evidence ?? [])
      .map((text, index) => ({ text, index }))
      .filter(({ index }) => !held.has("missing_evidence:" + index)),
  };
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
  status: string | null;
  detail: string | null;
  answer: { status: string; claims: { text: string; citations: string[] }[]; missing_evidence: string[] } | null;
  passages: AgentPassage[];
  searches: { record: Record<string, unknown>; arguments: Record<string, unknown> | null }[];
  calls: { call: number; tool_choice: string | null; counted_input_tokens: number; usage: Record<string, number> | null; cost_usd: number; stop_reason: string | null; effort?: string | null }[];
  evidence: AgentEvidence;
  verification: AgentVerification;
  cost_usd: number;
  elapsed_ms: number;
  books: { ledger: string; limit_usd: number };
  /** A refused answer's failing checks by kind and count (#163); absent in older records. */
  answer_problems?: Record<string, number> | null;
  /** Sent only by the console's mock (tests/mock-analyst.mjs): a stored run replayed, not
   * generated now. The real API never sends it. */
  replay?: boolean;
  /** Sent only by the console's mock for its hand-written test runs (tests/fixtures/
   * analyst-claude-cases.json): no model and no check ran. The real API never sends it. */
  mock?: boolean;
  /** The Claude route's attempts (#179), in order; empty on the local route and in older records. */
  attempts?: AgentAttempt[];
  /** Why a run ends without an answer although it was asked again or said nothing, in German. */
  notice?: string | null;
}

/** One attempt of the Claude route (#179): the effort it asked at, how it ended, what it cost. */
export interface AgentAttempt {
  effort: string;
  case?: string | null;
  outcome: string;
  detail: string | null;
  cost_usd: number;
}

/** How an attempt ended, in plain words. */
export function attemptOutcomeText(a: Pick<AgentAttempt, "outcome" | "detail">): string {
  if (a.outcome === "answer") return "Antwort erhalten";
  if (a.outcome === "incomplete_generation" && a.detail === "stop_max_tokens")
    return "Ausgabelimit mit Nachdenken ausgeschöpft, keine Antwort";
  if (a.outcome === "invalid_answer" && a.detail === "empty_answer") return "leere Antwort";
  return a.outcome + (a.detail ? ` (${a.detail})` : "");
}

/** One attempt as one line: "Versuch 1: Effort high · Antwort erhalten · USD 0.0921". */
export function attemptText(a: AgentAttempt, n: number): string {
  return `Versuch ${n}: Effort ${a.effort} · ${attemptOutcomeText(a)} · USD ${a.cost_usd.toFixed(4)}`;
}

/** What the checks made of one statement: confirmed by the source check, withheld (by a code check
 * or the source check), not confirmed by the source check, or not read by it (it did not run). */
export type StatementMark = "confirmed" | "withheld" | "unconfirmed" | "unchecked";

export const MARK_LABEL: Record<StatementMark, string> = {
  confirmed: "bestätigt",
  withheld: "zurückgehalten",
  unconfirmed: "nicht bestätigt",
  unchecked: "nicht von der Quellenprüfung gelesen",
};

/** What each mark means, in plain words. */
export const MARK_MEANING: Record<StatementMark, string> = {
  confirmed: "Die Quellenprüfung hat die Aussage gegen ihre Passagen gelesen, und alle Prüfer finden sie dort belegt.",
  withheld:
    "Eine Prüfung hält die Aussage zurück, weil die Belege ihr widersprechen, ihre Zitate sie nicht tragen oder der Brief sie nicht prüfen kann. Sie wird nicht als Antwort gezeigt; der Grund steht bei ihr.",
  unconfirmed:
    "Die Quellenprüfung fand in den Passagen keine Bestätigung. Falsch ist die Aussage damit nicht, aber sie gilt nicht als belegt.",
  unchecked:
    "Die Quellenprüfung hat diese Aussage nicht gelesen. Die Code-Prüfungen fanden keinen Widerspruch; bestätigt ist sie damit nicht.",
};

/** A statement's name in the answer: "Aussage 2" or "Fehlende Evidenz 1" (counted from 1). */
export function statementName(where: "claims" | "missing_evidence", index: number): string {
  return (where === "claims" ? "Aussage " : "Fehlende Evidenz ") + (index + 1);
}

/** Every statement of the answer in its order, with its mark. A statement is confirmed only when
 * the source check ran and neither withheld it nor left it unconfirmed; when it did not run (off,
 * not checked, a run recorded before it), a statement no code check withheld is unchecked. */
export function statementMarks(
  run: Pick<AgentRunResponse, "answer" | "verification">,
): { where: "claims" | "missing_evidence"; index: number; name: string; mark: StatementMark }[] {
  const v = run.verification;
  const held = new Set((v?.withheld ?? []).map((w) => w.where + ":" + w.index));
  const open = new Set((v?.unconfirmed ?? []).map((u) => u.where + ":" + u.index));
  const ran = v?.source_check?.status === "ran";
  const mark = (where: "claims" | "missing_evidence", index: number) => {
    const key = where + ":" + index;
    const m: StatementMark = held.has(key) ? "withheld" : open.has(key) ? "unconfirmed" : ran ? "confirmed" : "unchecked";
    return { where, index, name: statementName(where, index), mark: m };
  };
  return [
    ...(run.answer?.claims ?? []).map((_, i) => mark("claims", i)),
    ...(run.answer?.missing_evidence ?? []).map((_, i) => mark("missing_evidence", i)),
  ];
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
