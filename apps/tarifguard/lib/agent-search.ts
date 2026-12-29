import { z } from "zod";

import { ANSWER_ID, type EvidenceAnswer, EvidenceAnswerSchema } from "@/lib/evidence";

/**
 * The search way "Agent" of the product page (tools/commentary_rag/agent_search.py, schema
 * "agent-search/1"): a language model decides whether to search the BAG commentary again, and code
 * reports what happened. The object holds only IDs, counters, ranks, usage numbers and fixed status
 * texts: the model's search words, any text it wrote and any provider error text are in no field.
 * The zod schema below refuses anything else: an unknown field, a status text other than its code's
 * fixed one, a passage ID or model ID with any character a sentence needs (a space, for one). The
 * evidence answer beside the facts is the simple search's revision 2, built before the model was
 * asked; the facts decide nothing it shows.
 */

export const AGENT_SCHEMA = "agent-search/1";
export const AGENT_WAY = "Agent: das Modell entscheidet über die Nachsuche";

/** How the run ended: a closed list, each code with its fixed text, the API's own (agent_search.py). */
export const OUTCOMES = {
  finished: "Modell hat die Suche beendet",
  searches_used: "Alle erlaubten Suchaufträge gebraucht",
  not_configured: "Modell nicht eingerichtet oder nicht freigegeben",
  search_model_unavailable: "Suchmodell nicht bereit: keine Nachsuche",
  search_unavailable: "Einfache Suche nicht ausgeführt: keine Nachsuche",
  budget: "Kostengrenze erreicht: kein weiterer Modellaufruf",
  books_other_limit: "Kostengrenze geändert, die Kostenbücher gelten noch für die alte: kein weiterer Modellaufruf",
  books_unreadable: "Kostenbücher nicht lesbar: kein weiterer Modellaufruf",
  books_unwritable: "Kostenbücher nicht beschreibbar: kein weiterer Modellaufruf",
  input_too_long: "Anfrage zu lang: kein weiterer Modellaufruf",
  timeout: "Zeitlimit erreicht",
  provider_error: "Modell nicht erreichbar",
  model_mismatch: "Antwort eines anderen Modells: nicht verwendet",
  incomplete: "Modellantwort unvollständig",
  refused_by_model: "Modell hat die Anfrage abgelehnt",
  protocol_error: "Modellantwort nicht verwertbar",
} as const;
export type Outcome = keyof typeof OUTCOMES;
/** The outcomes that are failures of the infrastructure or the state of the installation, never a
 * result of the search decision. */
export const TECHNICAL: ReadonlySet<Outcome> = new Set<Outcome>([
  "timeout",
  "provider_error",
  "model_mismatch",
  "not_configured",
  "search_model_unavailable",
  "books_other_limit",
  "books_unreadable",
  "books_unwritable",
]);

/** One search's status: a closed list, each code with its fixed text. */
export const SEARCH_STATUS = {
  ranked: "ausgeführt",
  refused_arguments: "abgelehnt: Suchauftrag ungültig",
  refused_repeat: "abgelehnt: Suche wiederholt",
  refused_editions: "abgelehnt: Fassung nicht gewählt",
  tool_error: "Fehler: Suche nicht ausgeführt",
} as const;
export type SearchStatus = keyof typeof SEARCH_STATUS;

export type Added = "alle Teile" | "einzelne Teile" | "kein Teil" | "nicht ermittelt";
export type CostBasis = "usage" | "lokal, keine Kosten" | "nicht messbar";
export type Stop = "end_turn" | "tool_use" | "max_tokens" | "refusal" | "other" | "none";

export interface AgentSearch {
  number: number;
  by: "Einfache Suche" | "Modell";
  status: SearchStatus;
  status_text: string;
  ranks: { rank: number; passage_id: string }[];
  added: { approval: string; found: Added }[];
}

export interface AgentStep {
  number: number;
  model: string;
  input_tokens: number | null;
  output_tokens: number | null;
  cache_creation_input_tokens: number | null;
  cache_read_input_tokens: number | null;
  latency_ms: number;
  cost_usd: number | null;
  cost_basis: CostBasis;
  stop: Stop;
}

export interface AgentFacts {
  schema: typeof AGENT_SCHEMA;
  answer_id: string;
  run_id: string;
  way: typeof AGENT_WAY;
  route: "claude" | "local" | null;
  model: string | null;
  /** A search the model asked for was run. */
  searched_again: boolean;
  /** The searches the model asked for that were run. */
  model_searches: number;
  /** The searches the model asked for, refused ones included (each uses one allowed request). */
  model_requests: number;
  allowed_searches: number;
  searches: AgentSearch[];
  after: { approval: string; found: Added }[];
  steps: AgentStep[];
  outcome: Outcome;
  outcome_text: string;
  technical: boolean;
  /** The measured steps' cost. */
  cost_usd: number;
  /** Every step sent was measured; else cost_usd leaves the unmeasured ones out. */
  cost_complete: boolean;
  elapsed_ms: number;
  answer: EvidenceAnswer;
}

/* ----------------------------------------------------------------------------------------------
 * The strict schema
 * -------------------------------------------------------------------------------------------- */

/** A passage of the index: edition, page, section, occurrence (corpus.py, product_passages.py). */
export const PASSAGE_ID = /^\d{4}-\d{2}-\d{2}\/p\d{1,4}\/s[0-9A-Za-z.-]{1,32}\/(fn)?\d{1,4}$/;
/** A model ID as the API's configuration names it (claude-opus-5-5, qwen3.5:9b-q4_K_M). */
export const MODEL_ID = /^[A-Za-z0-9][A-Za-z0-9._:/-]{0,79}$/;
/** An approval's ID (approval_sheet.py): no space, no sentence. */
export const APPROVAL_ID = /^[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}$/;
const RUN_ID = /^as-[0-9a-f]{16}$/;

const count = z.number().int().nonnegative();
const tokens = count.nullable();
/** USD in whole micro-dollars, as the API measures and books them: no amount finer than that. */
export const money = z.number().nonnegative().finite().refine((v) => micro(v) !== null, {
  message: "an amount in whole micro-dollars",
});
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

export const StepSchema = z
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

export const AgentFactsSchema: z.ZodType<AgentFacts> = z
  .strictObject({
    schema: z.literal(AGENT_SCHEMA),
    answer_id: z.string().regex(ANSWER_ID),
    run_id: z.string().regex(RUN_ID),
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
    answer: EvidenceAnswerSchema,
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

/**
 * An amount in whole micro-dollars, or null when it is not one. The integer is exact: dividing it
 * back gives the same number only for an amount with at most six decimals.
 */
export function micro(usd: number): number | null {
  const whole = Math.round(usd * 1_000_000);
  return whole / 1_000_000 === usd ? whole : null;
}

/** The measured steps' cost in whole micro-dollars (a step not measured adds nothing), summed exactly. */
export function measured(steps: AgentStep[]): number | null {
  let sum = 0;
  for (const s of steps) {
    if (s.cost_usd === null) continue;
    const amount = micro(s.cost_usd);
    if (amount === null) return null;
    sum += amount;
  }
  return sum;
}

/** The total cost as shown: incomplete when a step sent could not be measured. */
export function costText(cost: number, steps: AgentStep[], complete: boolean): string {
  if (complete) return usd(cost);
  const missing = steps.filter((s) => s.cost_usd === null).length;
  return `${usd(cost)} (unvollständig: ${missing} ${missing === 1 ? "Schritt" : "Schritte"} nicht messbar)`;
}

/** The facts, or null when the response is not of this schema. */
export function parseAgentFacts(raw: unknown): AgentFacts | null {
  const parsed = AgentFactsSchema.safeParse(raw);
  return parsed.success ? parsed.data : null;
}

/* ----------------------------------------------------------------------------------------------
 * What the page shows
 * -------------------------------------------------------------------------------------------- */

export type SearchWay = "einfach" | "agent";
export const SEARCH_WAYS: { id: SearchWay; label: string }[] = [
  { id: "einfach", label: "Einfache Suche" },
  { id: "agent", label: "Agent" },
];

export const ROUTE_LABELS = { claude: "Claude API", local: "lokales Modell" } as const;

/** USD with up to six decimals, as measured (no rounding beyond the micro-dollar). */
export function usd(value: number): string {
  return "USD " + value.toFixed(6).replace(/0{1,4}$/, "");
}

/** Every search decision shows the fixed-order test results for six questions: both routes on 21 December, the local
 * route's new model on 24 December. Claude was not measured again. */
export const AGENT_NOT_EVALUATED =
  "Im Test vom 21. Dezember 2026 mit sechs Fragen und fester Reihenfolge fand der Agent mit Claude in 9 von 18 Läufen und mit dem damaligen lokalen Modell Qwen3-4B in 0 von 18 Läufen für mehr Sätze alle Belege. Das neue lokale Modell Qwen3.5-9B erreichte das am 24. Dezember 2026 in 6 von 18 Läufen, mit denselben Fragen und mehr freigegebenen Sätzen. Die Belegantwort blieb in allen Läufen gleich.";

/** Shown in place of a response that is not of the schema "agent-search/1". */
export const AGENT_UNREADABLE = "Suchentscheid nicht lesbar: er entspricht nicht dem Format agent-search/1 und wird nicht gezeigt";
