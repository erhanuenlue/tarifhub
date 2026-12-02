/**
 * Types and helpers for the Change Analyst (ADR-030, proposed): the TarifGuard page that shows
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
 * forwards a fixed set of read-only paths to ANALYST_BASE_URL on the server. The same API serves
 * the standalone Compose installation, so both deployments show one contract.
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
  match: string;
  part: string;
  text: string;
  page_verified: boolean;
  url: string | null;
  own_section: boolean;
  shortened: boolean;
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
  editions: { effective_date: string; documents: SourceDocument[] }[];
}

/** How a passage reached the agent: anchored by the brief, found by the service's follow-up
 * search, from the fresh ranking, or found by the agent's own search. */
export type PassageHow = "brief" | "followup" | "initial" | "search";

export const HOW_LABEL: Record<PassageHow, string> = {
  brief: "vom Brief geprüft",
  followup: "Nachsuche",
  initial: "Ranking",
  search: "Suche des Agenten",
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
}

/** A statement of the answer that the verified evidence contradicts: withheld, never rewritten. */
export interface AgentWithheld {
  where: "claims" | "missing_evidence";
  index: number;
  text: string;
  positions: string[];
  kind: string;
  reason: string;
}

/** Per position, how the answer came out against the brief (a deterministic check). */
export interface AgentCheck {
  position: string;
  official_change: "reported" | "not_reported" | "n/a";
  commentary: "cited" | "not_cited" | "n/a";
  reason: "open_kept" | "asserted" | "not_named" | "n/a";
}

export interface AgentVerification {
  status: "consistent" | "contradicted" | "not_checked";
  withheld: AgentWithheld[];
  checks: AgentCheck[];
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

/** The statements of an answer that may be shown: every one the check did not withhold. */
export function shownStatements(run: Pick<AgentRunResponse, "answer" | "verification">): {
  claims: { text: string; citations: string[] }[];
  missing: string[];
} {
  const held = new Set((run.verification?.withheld ?? []).map((w) => w.where + ":" + w.index));
  return {
    claims: (run.answer?.claims ?? []).filter((_, i) => !held.has("claims:" + i)),
    missing: (run.answer?.missing_evidence ?? []).filter((_, i) => !held.has("missing_evidence:" + i)),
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
  calls: { call: number; tool_choice: string | null; counted_input_tokens: number; usage: Record<string, number> | null; cost_usd: number; stop_reason: string | null }[];
  evidence: AgentEvidence;
  verification: AgentVerification;
  cost_usd: number;
  elapsed_ms: number;
  books: { ledger: string; limit_usd: number };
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
  commentary_value: "Zahl im BAG-Kommentar",
  in_force: "Inkrafttreten laut Kommentar",
  workbook: "Arbeitsmappe (Excel, Quelle der Werte)",
};

export const ROLE_LABELS: Record<string, string> = {
  official_list: "Amtliche Liste",
  official_amendment: "Amtliche Änderung (Anhang 3 KLV)",
  commentary: "Erläuternder Kommentar des BAG (keine Tarifquelle)",
};
