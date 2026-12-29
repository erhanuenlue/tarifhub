import { z } from "zod";

import { type AgentStep, measured, micro, MODEL_ID, money, StepSchema } from "@/lib/agent-search";
import { ANSWER_ID, type EvidenceAnswer, EvidenceAnswerSchema } from "@/lib/evidence";

/**
 * The model's ordering of the evidence answer (tools/commentary_rag/evidence_order.py, schema
 * "evidence-order/1"): a model may change the order of the commentary sentences under the same
 * position and role, nothing else. The facts say where the order comes from and why, with fixed
 * texts only; the model's raw output is in no field. The page shows the ordered answer only when
 * it says exactly what the answer on screen says (sameContent): the same blocks with the same
 * elements, byte for byte, in any order within a block.
 */
export const ORDER_SCHEMA = "evidence-order/1";

/** Where the order comes from and why: a closed list, each code with its fixed text, the API's own
 * (evidence_order.py). */
export const ORDER_STATUS = {
  ordered: "Reihenfolge vom Modell, nur innerhalb gleicher Position und Rolle",
  nothing_to_order: "Nichts zu ordnen: feste Reihenfolge",
  not_configured: "Modell nicht eingerichtet oder nicht freigegeben: feste Reihenfolge",
  budget: "Kostengrenze erreicht: feste Reihenfolge",
  books_other_limit: "Kostengrenze geändert, die Kostenbücher gelten noch für die alte: feste Reihenfolge",
  books_unreadable: "Kostenbücher nicht lesbar: feste Reihenfolge",
  books_unwritable: "Kostenbücher nicht beschreibbar: feste Reihenfolge",
  input_too_long: "Anfrage zu lang: feste Reihenfolge",
  timeout: "Zeitlimit erreicht: feste Reihenfolge",
  late: "Ergebnis nach dem Zeitlimit: feste Reihenfolge",
  provider_error: "Modell nicht erreichbar: feste Reihenfolge",
  model_mismatch: "Antwort eines anderen Modells: feste Reihenfolge",
  refused_by_model: "Modell hat abgelehnt: feste Reihenfolge",
  incomplete: "Modellantwort unvollständig: feste Reihenfolge",
  not_a_permutation: "Ergebnis keine vollständige Umordnung: feste Reihenfolge",
  protocol_error: "Modellantwort nicht verwertbar: feste Reihenfolge",
} as const;
export type OrderStatus = keyof typeof ORDER_STATUS;
const TECHNICAL: ReadonlySet<OrderStatus> = new Set<OrderStatus>([
  "not_configured",
  "timeout",
  "late",
  "provider_error",
  "model_mismatch",
  "books_other_limit",
  "books_unreadable",
  "books_unwritable",
]);
export const ORIGINS = { model: "Reihenfolge vom Modell geordnet", fixed: "Feste Reihenfolge (Code)" } as const;

export interface OrderFacts {
  schema: typeof ORDER_SCHEMA;
  answer_id: string;
  run_id: string;
  route: "claude" | "local" | null;
  model: string | null;
  origin: "model" | "fixed";
  origin_text: string;
  status: OrderStatus;
  status_text: string;
  technical: boolean;
  groups: number;
  moved: number;
  steps: AgentStep[];
  /** The measured step's cost. */
  cost_usd: number;
  /** The step sent was measured (or none was sent). */
  cost_complete: boolean;
  elapsed_ms: number;
  content_sha256: string;
  answer: EvidenceAnswer;
}

const count = z.number().int().nonnegative();

export const OrderFactsSchema: z.ZodType<OrderFacts> = z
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
    answer: EvidenceAnswerSchema,
  })
  .refine((f) => f.status_text === ORDER_STATUS[f.status], { message: "a status's text is the fixed one" })
  .refine((f) => f.origin_text === ORIGINS[f.origin], { message: "an origin's text is the fixed one" })
  .refine((f) => (f.origin === "model") === (f.status === "ordered"), { message: "only an ordering is the model's" })
  .refine((f) => f.technical === TECHNICAL.has(f.status), { message: "technical follows the status" })
  .refine((f) => f.moved <= f.groups && (f.origin === "model" || f.moved === 0), { message: "moved groups are counted" })
  .refine((f) => f.answer.answer_id === f.answer_id, { message: "the facts are of the answer beside them" })
  .refine((f) => f.cost_complete === f.steps.every((s) => s.cost_usd !== null), {
    message: "the cost is complete only when the step was measured",
  })
  .refine((f) => micro(f.cost_usd) === measured(f.steps), { message: "the total is the measured step's" });

export function parseOrderFacts(raw: unknown): OrderFacts | null {
  const parsed = OrderFactsSchema.safeParse(raw);
  return parsed.success ? parsed.data : null;
}

/** What an answer says, whatever the order of the elements within each block. */
function content(answer: EvidenceAnswer): string {
  const blocks = [...answer.positions, ...(answer.pair ? [answer.pair] : [])].map((b) => ({
    ...b,
    elements: b.elements.map((e) => JSON.stringify(e)).sort(),
  }));
  const { revision: _revision, created_at: _created, positions: _positions, pair: _pair, ...rest } = answer;
  return JSON.stringify({ rest, blocks });
}

/** The two answers say the same: the same blocks with the same elements, byte for byte. */
export function sameContent(a: EvidenceAnswer, b: EvidenceAnswer): boolean {
  return content(a) === content(b);
}

export type OrderWay = "fest" | "modell";
export const ORDER_WAYS: { id: OrderWay; label: string }[] = [
  { id: "fest", label: "Feste Reihenfolge" },
  { id: "modell", label: "Modell ordnet" },
];

/** Shown with every ordering the model was asked for: what the author's blind comparison found
 * (docs/evidence/2026-12-26-model-order/result.json; a test holds the sentence to it). */
export const ORDER_EVALUATION =
  "Am 26. Dezember 2026 vom Autor verglichen, ohne Angabe der Herkunft: In 2 von 3 Vergleichen war die Reihenfolge des Modells besser lesbar, in 1 die feste, in 0 gab es keinen Unterschied. Wenige Fälle, ein Bewerter. Die feste Reihenfolge bleibt die Vorgabe. Der Inhalt bleibt gleich.";

/** What changed after that comparison: the sentences a model may move are bound to the ones they point back to, and each of the
 * three compared orders parted some of them (test_evidence_order.py holds the sentence to orders.json). */
export const ORDER_SINCE = "Seither bleiben Sätze zusammen, die aufeinander verweisen. Keine der drei Reihenfolgen entstünde heute so.";

export const ORDER_UNREADABLE = "Reihenfolge nicht übernommen: die Antwort entspricht nicht dem Format evidence-order/1 oder ändert mehr als die Reihenfolge";
