import { z } from "zod";

/**
 * The shape of the product page's responses on 20 December 2026, frozen: the reader of the stored
 * runs (docs/evidence/2026-12-20-agent-live/). PR #229 changed the evidence answer after these runs
 * (a check on every block and role notice, a computed difference on every text card, a fifth bridge
 * kind) while its schema name stayed "evidence-answer/1"; the live readers of lib/evidence.ts,
 * lib/agent-search.ts and lib/evidence-order.ts refuse the stored bodies. This file holds those three
 * schemas as they stood at fa901d67, the last commit before that change, and imports nothing of them,
 * so the next change of the live shape cannot change it. stored-runs.json pins its SHA-256 beside the
 * stored files' (tools/commentary_rag/stored_shape.py is the API's copy of the same rules).
 *
 * It is used only on the stored path (lib/stored-runs.ts), never for a live answer.
 */

/* ---------------------------------------------------------------------------------------------
 * The evidence answer of 20 December 2026 (lib/evidence.ts at fa901d67)
 * ------------------------------------------------------------------------------------------- */

export const STORED_DATE = "2026-12-20";
const EVIDENCE_SCHEMA = "evidence-answer/1";
const SEARCH_WAY = "Einfache Suche, 10 Passagen, keine Nachsuche";
const NO_MODEL = "ohne Modell";
const TEXT_LABEL = "Aus den beiden Listenfassungen übernommen";

const NOTICES = {
  comparison_stale: "Vergleich veraltet: diese Antwort wird nicht aus ihm gebaut",
  comparison_unknown: "Vergleich unbekannt",
  position_stale: "Daten dieser Position veraltet: ihr Inhalt wird zurückgehalten",
  position_missing: "Position nicht im Vergleich",
  value_unconfirmed: "Taxpunkte nicht von beiden Listenfassungen und der Änderung bestätigt",
  text_unconfirmed: "Text der Arbeitsmappe nicht bestätigt",
  column_not_offered: "Spalte im Original hier nicht anzeigbar: Änderung offen",
  no_reason: "Kein freigegebener Grund vorhanden",
  no_in_force: "Kein Inkrafttreten für diese Änderung freigegeben",
  no_connection: "Kein freigegebener Zusammenhang vorhanden",
  no_history: "Keine freigegebene Vorgeschichte vorhanden",
  approval_void: "Eine Freigabe passt nicht mehr zu den Quellen und wird nicht gezeigt",
  pair_withheld: "Zusammenhang zurückgehalten: eine Position ist veraltet",
  pair_missing: "Zusammenhang zurückgehalten: eine Position fehlt im Vergleich",
  search_unavailable: "Suche nicht ausgeführt",
} as const;
type NoticeCode = keyof typeof NOTICES;

const SOURCE_LABELS = {
  amendment_pdf: "Amtliche Änderung (PDF)",
  full_list_pdf: "Analysenliste (PDF)",
  full_list_xlsx: "Analysenliste (Arbeitsmappe)",
  commentary_pdf: "Kommentar des BAG (PDF)",
} as const;

const ROLE_HEADINGS = {
  grund: "Grund der Änderung",
  inkrafttreten: "Inkrafttreten",
  zusammenhang: "Zusammenhang der beiden Positionen",
  vorgeschichte: "Vorgeschichte laut Kommentar, kein aktueller Entscheid",
} as const;

const SHA = /^[0-9a-f]{64}$/;
const ISO_DATE = /^\d{4}-\d{2}-\d{2}$/;
const BAG_CODE = /^\d{4}\.\d{2}$/;
const ANSWER_ID = /^ea-[0-9a-f]{16}$/;
const REFERENCE = /^Fassung vom \d{1,2}\. [A-Za-zä]+ \d{4}$/;

const code = z.string().regex(BAG_CODE);
const edition = z.string().regex(ISO_DATE);
const sha = z.string().regex(SHA);
const count = z.number().int().nonnegative();

const ChangeIdSchema = z.strictObject({
  position: code,
  field: z.string(),
  from_edition: edition,
  to_edition: edition,
});

const SourceRefSchema = z
  .strictObject({
    kind: z.enum(["amendment_pdf", "full_list_pdf", "full_list_xlsx", "commentary_pdf"]),
    label: z.string(),
    edition,
    document_sha256: sha,
    mode: z.enum(["row", "text", "cells"]),
    page: z.number().int().positive().nullable(),
    find: z.array(z.string()),
    occurrence: count.nullable(),
    position: code.nullable(),
    cells: z.array(z.string().regex(/^[A-Z]{1,3}[1-9][0-9]*$/)),
    bag_url: z.string().regex(/^https:\/\//).nullable(),
  })
  .refine((s) => s.label === SOURCE_LABELS[s.kind], { message: "a source's label is the fixed one of its kind" })
  .refine((s) => (s.mode === "cells" ? s.position !== null && s.cells.length > 0 : s.page !== null), {
    message: "a source names its page, or its workbook row and cells",
  });

const ValueCardSchema = z.strictObject({
  kind: z.literal("value"),
  position: code,
  change: ChangeIdSchema.nullable(),
  unit: z.literal("TP"),
  state: z.enum(["geändert", "unverändert"]),
  from_value: z.string(),
  to_value: z.string(),
  from_edition: edition,
  to_edition: edition,
  difference: z.string().nullable(),
  difference_label: z.literal("berechnet").nullable(),
  frozen: z.array(z.strictObject({ edition, version: z.number().int().positive(), record_hash: sha })).max(2),
  sources: z.array(SourceRefSchema),
});

const TextCardSchema = z.strictObject({
  kind: z.literal("text"),
  position: code,
  change: ChangeIdSchema,
  column: z.string(),
  from_cell: z.string(),
  to_cell: z.string(),
  from_text: z.string(),
  to_text: z.string(),
  label: z.literal(TEXT_LABEL),
  sources: z.array(SourceRefSchema),
});

const SegmentRefSchema = z.strictObject({
  document_sha256: sha,
  edition,
  section: z.string(),
  page: z.number().int().positive(),
  occurrence: count,
  passage_id: z.string(),
  start: count,
  end: count,
  sha256: sha,
});

const BridgeSchema = z.strictObject({
  kind: z.enum(["a", "b", "c", "d"]),
  position: code,
  label: z.string(),
  text: z.string().nullable(),
  sources: z.array(SourceRefSchema),
});

const CommentaryCardSchema = z
  .strictObject({
    kind: z.literal("commentary"),
    role: z.enum(["grund", "inkrafttreten", "zusammenhang", "vorgeschichte"]),
    role_heading: z.string(),
    positions: z.array(code),
    changes: z.array(ChangeIdSchema),
    text: z.string(),
    segments: z.array(SegmentRefSchema),
    bridges: z.array(BridgeSchema),
    sources: z.array(SourceRefSchema),
    approval: z.string(),
    found: z.enum(["alle Teile", "einzelne Teile", "kein Teil", "nicht ermittelt"]),
  })
  .refine((c) => c.role_heading === ROLE_HEADINGS[c.role], { message: "a role's heading is fixed" });

const NoticeSchema = z
  .strictObject({
    kind: z.literal("notice"),
    code: z.enum(Object.keys(NOTICES) as [NoticeCode, ...NoticeCode[]]),
    text: z.string(),
    position: code.nullable(),
    column: z.string().nullable(),
    reference: z.string().regex(REFERENCE).nullable(),
  })
  .refine((n) => n.text === NOTICES[n.code], { message: "a notice's text is the fixed one of its code" });

const ElementSchema = z.discriminatedUnion("kind", [ValueCardSchema, TextCardSchema, CommentaryCardSchema, NoticeSchema]);

const SearchInfoSchema = z.strictObject({
  way: z.literal(SEARCH_WAY),
  state: z.enum(["ausstehend", "ausgeführt", "nicht ermittelt"]),
  index_schema: z.string().nullable(),
  index_revision: count.nullable(),
  runs: z.array(
    z.strictObject({
      positions: z.array(code).min(1).max(2),
      ranks: z.array(z.strictObject({ rank: z.number().int().positive(), passage_id: z.string() })).max(10),
    }),
  ),
});

export const StoredAnswerSchema = z.strictObject({
  schema: z.literal(EVIDENCE_SCHEMA),
  answer_id: z.string().regex(ANSWER_ID),
  revision: z.number().int().positive(),
  created_at: z.string(),
  mode: z.enum(["Mock", "Wiedergabe", "LIVE"]),
  model: z.literal(NO_MODEL),
  question: z.strictObject({
    positions: z.array(code).min(1).max(2),
    from_edition: edition,
    to_edition: edition,
    comparison_key: sha,
  }),
  search: SearchInfoSchema,
  positions: z.array(z.strictObject({ position: code, current: z.boolean(), elements: z.array(ElementSchema) })),
  pair: z.strictObject({ positions: z.array(code), elements: z.array(ElementSchema) }).nullable(),
  notices: z.array(NoticeSchema),
});
export type StoredAnswer = z.infer<typeof StoredAnswerSchema>;

/* ---------------------------------------------------------------------------------------------
 * The agent's search facts and the model's order of 20 December 2026 (lib/agent-search.ts and
 * lib/evidence-order.ts at fa901d67), each with the answer of that day nested
 * ------------------------------------------------------------------------------------------- */

const AGENT_SCHEMA = "agent-search/1";
const AGENT_WAY = "Agent: das Modell entscheidet über die Nachsuche";
const OUTCOMES = {
  finished: "Modell hat die Suche beendet",
  searches_used: "Alle erlaubten Suchaufträge gebraucht",
  not_configured: "Modell nicht eingerichtet oder nicht freigegeben",
  search_model_unavailable: "Suchmodell nicht bereit: keine Nachsuche",
  search_unavailable: "Einfache Suche nicht ausgeführt: keine Nachsuche",
  budget: "Kostengrenze erreicht: kein weiterer Modellaufruf",
  timeout: "Zeitlimit erreicht",
  provider_error: "Modell nicht erreichbar",
  model_mismatch: "Antwort eines anderen Modells: nicht verwendet",
  incomplete: "Modellantwort unvollständig",
  refused_by_model: "Modell hat die Anfrage abgelehnt",
  protocol_error: "Modellantwort nicht verwertbar",
} as const;
type Outcome = keyof typeof OUTCOMES;
const TECHNICAL: ReadonlySet<Outcome> = new Set<Outcome>(["timeout", "provider_error", "model_mismatch", "not_configured", "search_model_unavailable"]);
const SEARCH_STATUS = {
  ranked: "ausgeführt",
  refused_arguments: "abgelehnt: Suchauftrag ungültig",
  refused_repeat: "abgelehnt: Suche wiederholt",
  refused_editions: "abgelehnt: Fassung nicht gewählt",
  tool_error: "Fehler: Suche nicht ausgeführt",
} as const;
type SearchStatus = keyof typeof SEARCH_STATUS;

const PASSAGE_ID = /^\d{4}-\d{2}-\d{2}\/p\d{1,4}\/s[0-9A-Za-z.-]{1,32}\/(fn)?\d{1,4}$/;
const MODEL_ID = /^[A-Za-z0-9][A-Za-z0-9._:/-]{0,79}$/;
const APPROVAL_ID = /^[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}$/;

/** An amount in whole micro-dollars, or null when it is not one. */
function micro(usd: number): number | null {
  const whole = Math.round(usd * 1_000_000);
  return whole / 1_000_000 === usd ? whole : null;
}

function measured(steps: { cost_usd: number | null }[]): number | null {
  let sum = 0;
  for (const s of steps) {
    if (s.cost_usd === null) continue;
    const amount = micro(s.cost_usd);
    if (amount === null) return null;
    sum += amount;
  }
  return sum;
}

const tokens = count.nullable();
const money = z.number().nonnegative().finite().refine((v) => micro(v) !== null, { message: "an amount in whole micro-dollars" });
const found = z.enum(["alle Teile", "einzelne Teile", "kein Teil", "nicht ermittelt"]);
const added = z.strictObject({ approval: z.string().regex(APPROVAL_ID), found });

const SearchSchema = z
  .strictObject({
    number: count,
    by: z.enum(["Einfache Suche", "Modell"]),
    status: z.enum(Object.keys(SEARCH_STATUS) as [SearchStatus, ...SearchStatus[]]),
    status_text: z.string(),
    ranks: z.array(z.strictObject({ rank: z.number().int().positive(), passage_id: z.string().regex(PASSAGE_ID) })).max(10),
    added: z.array(added),
  })
  .refine((s) => s.status_text === SEARCH_STATUS[s.status], { message: "a search's status text is the fixed one" })
  .refine((s) => (s.number === 0) === (s.by === "Einfache Suche"), { message: "search 0 is the simple search" });

const StepSchema = z
  .strictObject({
    number: z.number().int().positive(),
    model: z.string().regex(MODEL_ID),
    input_tokens: tokens,
    output_tokens: tokens,
    cache_creation_input_tokens: tokens,
    cache_read_input_tokens: tokens,
    latency_ms: count,
    cost_usd: money.nullable(),
    cost_basis: z.enum(["usage", "lokal, keine Kosten", "nicht messbar"]),
    stop: z.enum(["end_turn", "tool_use", "max_tokens", "refusal", "other", "none"]),
  })
  .refine((s) => (s.cost_basis === "nicht messbar") === (s.cost_usd === null), {
    message: "a step without a measurable cost has none",
  });

export const StoredAgentFactsSchema = z
  .strictObject({
    schema: z.literal(AGENT_SCHEMA),
    answer_id: z.string().regex(ANSWER_ID),
    run_id: z.string().regex(/^as-[0-9a-f]{16}$/),
    way: z.literal(AGENT_WAY),
    route: z.enum(["claude", "local"]).nullable(),
    model: z.string().regex(MODEL_ID).nullable(),
    searched_again: z.boolean(),
    model_searches: count,
    model_requests: count,
    allowed_searches: count,
    searches: z.array(SearchSchema).max(10),
    after: z.array(added),
    steps: z.array(StepSchema).max(10),
    outcome: z.enum(Object.keys(OUTCOMES) as [Outcome, ...Outcome[]]),
    outcome_text: z.string(),
    technical: z.boolean(),
    cost_usd: money,
    cost_complete: z.boolean(),
    elapsed_ms: count,
    answer: StoredAnswerSchema,
  })
  .refine((f) => f.outcome_text === OUTCOMES[f.outcome], { message: "an outcome's text is the fixed one" })
  .refine((f) => f.technical === TECHNICAL.has(f.outcome), { message: "technical follows the outcome" })
  .refine((f) => f.answer.answer_id === f.answer_id, { message: "the facts are of the answer beside them" })
  .refine((f) => f.model_requests === f.searches.filter((s) => s.by === "Modell").length, {
    message: "the model's search requests are counted",
  })
  .refine((f) => f.model_requests <= f.allowed_searches, { message: "no more requests than allowed" })
  .refine((f) => f.model_searches === f.searches.filter((s) => s.by === "Modell" && s.status === "ranked").length, {
    message: "only the model's searches that ran are counted as run",
  })
  .refine((f) => f.searched_again === f.model_searches > 0, { message: "searched again means a model search that ran" })
  .refine((f) => f.cost_complete === f.steps.every((s) => s.cost_usd !== null), {
    message: "the cost is complete only when every step was measured",
  })
  .refine((f) => micro(f.cost_usd) === measured(f.steps), { message: "the total is the measured steps' sum" });
export type StoredAgentFacts = z.infer<typeof StoredAgentFactsSchema>;

const ORDER_SCHEMA = "evidence-order/1";
const ORDER_STATUS = {
  ordered: "Reihenfolge vom Modell, nur innerhalb gleicher Position und Rolle",
  nothing_to_order: "Nichts zu ordnen: feste Reihenfolge",
  not_configured: "Modell nicht eingerichtet oder nicht freigegeben: feste Reihenfolge",
  budget: "Kostengrenze erreicht: feste Reihenfolge",
  timeout: "Zeitlimit erreicht: feste Reihenfolge",
  late: "Ergebnis nach dem Zeitlimit: feste Reihenfolge",
  provider_error: "Modell nicht erreichbar: feste Reihenfolge",
  model_mismatch: "Antwort eines anderen Modells: feste Reihenfolge",
  refused_by_model: "Modell hat abgelehnt: feste Reihenfolge",
  incomplete: "Modellantwort unvollständig: feste Reihenfolge",
  not_a_permutation: "Ergebnis keine vollständige Umordnung: feste Reihenfolge",
  protocol_error: "Modellantwort nicht verwertbar: feste Reihenfolge",
} as const;
type OrderStatus = keyof typeof ORDER_STATUS;
const ORDER_TECHNICAL: ReadonlySet<OrderStatus> = new Set<OrderStatus>(["not_configured", "timeout", "late", "provider_error", "model_mismatch"]);
const ORIGINS = { model: "Reihenfolge vom Modell geordnet", fixed: "Feste Reihenfolge (Code)" } as const;

export const StoredOrderFactsSchema = z
  .strictObject({
    schema: z.literal(ORDER_SCHEMA),
    answer_id: z.string().regex(ANSWER_ID),
    run_id: z.string().regex(/^eo-[0-9a-f]{16}$/),
    route: z.enum(["claude", "local"]).nullable(),
    model: z.string().regex(MODEL_ID).nullable(),
    origin: z.enum(["model", "fixed"]),
    origin_text: z.string(),
    status: z.enum(Object.keys(ORDER_STATUS) as [OrderStatus, ...OrderStatus[]]),
    status_text: z.string(),
    technical: z.boolean(),
    groups: count,
    moved: count,
    steps: z.array(StepSchema).max(1),
    cost_usd: money,
    cost_complete: z.boolean(),
    elapsed_ms: count,
    content_sha256: z.string().regex(/^[0-9a-f]{64}$/),
    answer: StoredAnswerSchema,
  })
  .refine((f) => f.status_text === ORDER_STATUS[f.status], { message: "a status's text is the fixed one" })
  .refine((f) => f.origin_text === ORIGINS[f.origin], { message: "an origin's text is the fixed one" })
  .refine((f) => (f.origin === "model") === (f.status === "ordered"), { message: "only an ordering is the model's" })
  .refine((f) => f.technical === ORDER_TECHNICAL.has(f.status), { message: "technical follows the status" })
  .refine((f) => f.moved <= f.groups && (f.origin === "model" || f.moved === 0), { message: "moved groups are counted" })
  .refine((f) => f.answer.answer_id === f.answer_id, { message: "the facts are of the answer beside them" })
  .refine((f) => f.cost_complete === f.steps.every((s) => s.cost_usd !== null), {
    message: "the cost is complete only when the step was measured",
  })
  .refine((f) => micro(f.cost_usd) === measured(f.steps), { message: "the total is the measured step's" });
export type StoredOrderFacts = z.infer<typeof StoredOrderFactsSchema>;

/** The three steps of a product page's run, each with the reader of its body. */
export type StoredStep = "answer" | "search" | "agent" | "order";
export const STORED_READERS = {
  answer: StoredAnswerSchema,
  search: StoredAnswerSchema,
  agent: StoredAgentFactsSchema,
  order: StoredOrderFactsSchema,
} as const;
