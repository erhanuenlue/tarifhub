import { z } from "zod";

import type { AgentFacts } from "@/lib/agent-search";
import type { AgentRunResponse, Anchor, PositionBrief } from "@/lib/analyst";
import type { OrderFacts } from "@/lib/evidence-order";
import {
  STORED_READERS,
  type StoredAgentFacts,
  type StoredAnswer,
  type StoredOrderFacts,
  type StoredStep,
} from "@/lib/stored-shape";

/**
 * The stored runs of 20 December 2026 (tools/commentary_rag/stored_runs.py; GET /api/v1/stored-runs
 * and /api/v1/stored-runs/{cell}): the twelve live runs of docs/evidence/2026-12-20-agent-live/,
 * served again from committed files that a list pins by SHA-256. Opening one asks no model,
 * provider or judge: the API reads files, and the console reads what the API sent.
 *
 * The API relabels a stored body and changes nothing else: each evidence answer says "Wiedergabe"
 * (it said LIVE in its file, because it was live that day), and a comparison run carries
 * replay: true. This module accepts a product run only when every body has the shape of that day
 * (lib/stored-shape.ts) and every evidence answer says "Wiedergabe", so a stored answer can never
 * be shown as a live one; the product page and the comparison page never call it.
 */

export const STORED_LIST_SCHEMA = "stored-runs/1";
export const STORED_RUN_SCHEMA = "stored-run/1";
export const STORED_ORIGIN = "GESPEICHERT";
export type StoredState = "shown" | "withheld" | "changed" | "unreadable";
export type StoredPath = "produkt" | "vergleich";

/** Why a run is not shown, in fixed words (the API sends only the state). */
export const STATE_TEXTS: Record<StoredState, string> = {
  shown: "öffnen",
  withheld: "Zurückgehalten: ein Kommentarsatz dieses Laufs ist in der geltenden Freigabedatei nicht mehr so freigegeben wie am Tag des Laufs",
  changed: "Nicht gezeigt: eine gespeicherte Datei dieses Laufs weicht von ihrer Prüfsumme ab",
  unreadable: "Nicht gezeigt: der gespeicherte Lauf entspricht nicht der Form vom 20. Dezember 2026",
};
export const LIST_UNREADABLE = "Gespeicherte Läufe nicht lesbar: sie werden nicht gezeigt";
export const RUN_UNREADABLE = "Gespeicherter Lauf nicht lesbar: er wird nicht gezeigt";
/** Beside every stored run: what it is and what opening it did not do. */
export const STORED_NOTICE =
  "Gespeicherter Lauf, nicht jetzt erzeugt: Beim Öffnen wird kein Modell, kein Anbieter und keine Prüfung gefragt. Gezeigt wird, was die Dateien dieses Laufs halten.";
/** Beside a stored product answer: what the evidence answer gained after this run. */
export const LATER_LINE =
  "«Stand des Freigabebogens» und «Unterschied im Wortlaut» kamen erst nach diesem Lauf dazu; seine Antwort enthält sie nicht.";
/** Beside a stored product answer built with other approvals than those in effect. */
export const APPROVALS_LINE =
  "Die Freigaben haben sich seit diesem Lauf geändert: Sätze und Hinweise zeigen den Stand des Laufs, nicht den heutigen.";
/** Under the list: the two pages' durations measure different spans (README of the runs). */
export const DURATION_NOTE =
  "Dauer: am 20. Dezember von den Treibern gemessen, auf der Produktseite ab dem Laden der Seite, auf dem Vergleichsweg ab dem Klick; die beiden sind nicht vergleichbar.";

export const PATH_LABELS: Record<StoredPath, string> = {
  produkt: "Produktseite, Belegantwort",
  vergleich: "Vergleichsweg, Modell schreibt",
};
export const WAY_LABELS: Record<string, string> = {
  einfach: "Einfache Suche",
  agent: "Agent",
  "Modell schreibt": "Modell schreibt",
};

/** Page and way of a run, in the same words in the list and at the head of the opened run. The
 * comparison page has one way, which its label names already. */
export function pageAndWay({ path, search_way }: { path: StoredPath; search_way?: string }): string {
  if (path === "vergleich" || !search_way) return PATH_LABELS[path];
  return `${PATH_LABELS[path]}, ${WAY_LABELS[search_way] ?? search_way}`;
}

const CELL = /^[PV]\d{2}$/;
const ISO_DATE = /^\d{4}-\d{2}-\d{2}$/;

/** The page a run opens under, read from its cell ID alone, so that a page knows before it asks
 * whether the run is its own: P01 to P08 the product page, V01 to V04 the comparison page. */
export function pathOfCell(cell: string): StoredPath | null {
  if (!CELL.test(cell)) return null;
  return cell.startsWith("V") ? "vergleich" : "produkt";
}

const FiguresSchema = z.strictObject({
  model_searches: z.number().int().nonnegative().nullable(),
  model_requests: z.number().int().nonnegative().nullable(),
  steps: z.number().int().nonnegative(),
  input_tokens: z.number().int().nonnegative(),
  output_tokens: z.number().int().nonnegative(),
  model_usd: z.number().nonnegative(),
  judges_usd: z.number().nonnegative(),
  cost_complete: z.boolean(),
  elapsed_ms: z.number().int().nonnegative(),
});
export type StoredFigures = z.infer<typeof FiguresSchema>;

const RowSchema = z.strictObject({
  cell: z.string().regex(CELL),
  origin: z.literal(STORED_ORIGIN),
  state: z.enum(["shown", "withheld", "changed", "unreadable"]),
  approvals_changed: z.boolean(),
  page: z.enum(["/change-analyst", "/change-analyst/vergleichsarm"]).optional(),
  path: z.enum(["produkt", "vergleich"]).optional(),
  pair: z.enum(["A", "B"]).optional(),
  positions: z.array(z.string().regex(/^\d{4}\.\d{2}$/)).min(1).max(2).optional(),
  route: z.enum(["claude", "local"]).optional(),
  model: z.string().optional(),
  search_way: z.string().optional(),
  order_way: z.string().nullable().optional(),
  run_id: z.string().nullable().optional(),
  date: z.string().regex(ISO_DATE).nullable().optional(),
  figures: FiguresSchema.nullable().optional(),
});
export type StoredRow = z.infer<typeof RowSchema>;

export const StoredListSchema = z.strictObject({
  schema: z.literal(STORED_LIST_SCHEMA),
  date: z.string().regex(ISO_DATE),
  runs: z.array(RowSchema).max(12),
});
export type StoredList = z.infer<typeof StoredListSchema>;

/** The list, or null when the response is not one. */
export function parseStoredList(raw: unknown): StoredList | null {
  const parsed = StoredListSchema.safeParse(raw);
  return parsed.success ? parsed.data : null;
}

/** Where a stored run opens: a product run under the product page, a comparison run (where a model
 * wrote) under the comparison page. */
export function storedHref(row: Pick<StoredRow, "cell" | "path">): string {
  return row.path === "vergleich" ? "/change-analyst/vergleichsarm/gespeichert/" + row.cell : "/change-analyst/gespeichert/" + row.cell;
}

/* ---------------------------------------------------------------------------------------------
 * One stored run
 * ------------------------------------------------------------------------------------------- */

export interface StoredBrief {
  comparison_key: string;
  code: string;
  from_edition: string;
  to_edition: string;
  item: PositionBrief;
  anchors: Anchor[];
}

export interface StoredProductBodies {
  answer: StoredAnswer;
  search: StoredAnswer | null;
  agent: StoredAgentFacts | null;
  order: StoredOrderFacts | null;
}

type Shown = StoredRow & { state: "shown"; run_id: string; date: string; route: "claude" | "local"; model: string };
export type StoredProductRun = Shown & { path: "produkt"; served: StoredProductBodies };
export type StoredComparisonRun = Shown & { path: "vergleich"; served: { run: AgentRunResponse; briefs: StoredBrief[] } };
export type StoredRun = StoredProductRun | StoredComparisonRun | (StoredRow & { served: null });

const BriefSchema = z.strictObject({
  comparison_key: z.string().regex(/^[0-9a-f]{64}$/),
  code: z.string().regex(/^\d{4}\.\d{2}$/),
  from_edition: z.string().regex(ISO_DATE),
  to_edition: z.string().regex(ISO_DATE),
  item: z.record(z.string(), z.unknown()),
  anchors: z.array(z.record(z.string(), z.unknown())),
});

/** What a stored comparison run must carry to be shown as one: replayed, never a mock. */
const ComparisonRunSchema = z
  .object({
    run_id: z.string().regex(/^ca-\d{8}T\d{6}Z-[0-9a-f]{8}$/),
    created_at: z.string(),
    provider: z.object({ route: z.enum(["claude", "local"]), model: z.string() }).passthrough(),
    replay: z.literal(true),
  })
  .passthrough()
  .refine((run) => !("mock" in run), { message: "a stored run is never the console's test data" });

const EnvelopeSchema = RowSchema.extend({
  schema: z.literal(STORED_RUN_SCHEMA),
  served: z.unknown(),
});

/** Every evidence answer of a product run's bodies, the nested ones included. */
function answersOf(bodies: StoredProductBodies): StoredAnswer[] {
  return [bodies.answer, bodies.search, bodies.agent?.answer, bodies.order?.answer].filter((a): a is StoredAnswer => !!a);
}

/** The run, or null when the response is not a stored run the console may show as one. */
export function parseStoredRun(raw: unknown): StoredRun | null {
  const envelope = EnvelopeSchema.safeParse(raw);
  if (!envelope.success) return null;
  const { schema: _schema, served, ...row } = envelope.data;
  if (row.state !== "shown") return served === null ? { ...row, served: null } : null;
  if (!row.path || !row.route || !row.model || !row.run_id || !row.date || !served || typeof served !== "object") return null;
  if (row.path === "produkt") {
    const raw = served as Record<StoredStep, unknown>;
    const bodies: Partial<StoredProductBodies> = {};
    for (const step of ["answer", "search", "agent", "order"] as StoredStep[]) {
      if (raw[step] === null || raw[step] === undefined) {
        if (step === "answer") return null;
        (bodies as Record<string, unknown>)[step] = null;
        continue;
      }
      const parsed = STORED_READERS[step].safeParse(raw[step]);
      if (!parsed.success) return null;
      (bodies as Record<string, unknown>)[step] = parsed.data;
    }
    const product = bodies as StoredProductBodies;
    const answers = answersOf(product);
    // a stored answer is never shown as live: the API says "Wiedergabe" for each
    if (answers.some((a) => a.mode !== "Wiedergabe")) return null;
    if (answers.some((a) => a.answer_id !== row.run_id)) return null;
    if (!product.answer.created_at.startsWith(row.date)) return null;
    return { ...row, path: "produkt", served: product } as StoredProductRun;
  }
  const comparison = served as { run?: unknown; briefs?: unknown };
  const run = ComparisonRunSchema.safeParse(comparison.run);
  const briefs = z.array(BriefSchema).min(1).max(2).safeParse(comparison.briefs);
  if (!run.success || !briefs.success) return null;
  if (run.data.run_id !== row.run_id || !run.data.created_at.startsWith(row.date)) return null;
  if (run.data.provider.route !== row.route || run.data.provider.model !== row.model) return null;
  return {
    ...row,
    path: "vergleich",
    served: { run: run.data as unknown as AgentRunResponse, briefs: briefs.data as unknown as StoredBrief[] },
  } as StoredComparisonRun;
}

/* ---------------------------------------------------------------------------------------------
 * The view of a product run: what the product page showed at the end of that run
 * ------------------------------------------------------------------------------------------- */

/** What an answer says, whatever the order of the elements within each block (lib/evidence-order.ts). */
function content(answer: StoredAnswer): string {
  const blocks = [...answer.positions, ...(answer.pair ? [answer.pair] : [])].map((b) => ({
    ...b,
    elements: b.elements.map((e) => JSON.stringify(e)).sort(),
  }));
  const { revision: _revision, created_at: _created, positions: _positions, pair: _pair, ...rest } = answer;
  return JSON.stringify({ rest, blocks });
}

const replaces = (current: StoredAnswer, next: StoredAnswer) =>
  next.answer_id === current.answer_id && next.revision > current.revision;

export interface StoredProductView {
  answer: StoredAnswer;
  agent: StoredAgentFacts | null;
  order: StoredOrderFacts | null;
}

/**
 * The answer the product page ended with, by its own rules (app/change-analyst/alle-aenderungen/page.tsx): revision 1,
 * then the search's or the agent's revision 2 if it replaces it, then the model's order if it is a
 * later revision that says exactly the same.
 */
export function finalView(bodies: StoredProductBodies): StoredProductView {
  let answer = bodies.answer;
  const second = bodies.agent?.answer ?? bodies.search;
  if (second && replaces(answer, second)) answer = second;
  let order: StoredOrderFacts | null = null;
  if (bodies.order && replaces(answer, bodies.order.answer) && content(answer) === content(bodies.order.answer)) {
    answer = bodies.order.answer;
    order = bodies.order;
  }
  return { answer, agent: bodies.agent, order };
}

/** The facts as AgentSearchView and OrderView read them: every field but the nested answer, which
 * neither view reads; the fields are checked against the live types when this file compiles. */
export function agentForView(facts: StoredAgentFacts): AgentFacts {
  const { answer: _answer, ...rest } = facts;
  const fields: Omit<AgentFacts, "answer"> = rest;
  return fields as AgentFacts;
}

export function orderForView(facts: StoredOrderFacts): OrderFacts {
  const { answer: _answer, ...rest } = facts;
  const fields: Omit<OrderFacts, "answer"> = rest;
  return fields as OrderFacts;
}
