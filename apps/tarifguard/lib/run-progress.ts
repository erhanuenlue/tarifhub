import { z } from "zod";

/**
 * What an agent run has done so far, as GET /api/v1/agent-runs/progress/{token} says it
 * (tools/commentary_rag/run_progress.py). The page chooses the token, a random UUID, and sends it with
 * POST agent-runs. Every step carries its time since the start of the run; none carries a statement's
 * wording, what a statement cites, a verdict or an expected total, and a response that holds a field
 * this schema does not know is refused whole.
 */
const time = z.number().int().nonnegative();
const PassageSchema = z.strictObject({
  passage_id: z.string(),
  how: z.enum(["brief", "validity", "continuation", "followup", "initial", "search"]),
  edition: z.string(),
  page: z.number().int().positive(),
  section: z.string().nullable(),
  document_sha256: z.string().nullable(),
  text: z.string(),
});
export type ProgressPassage = z.infer<typeof PassageSchema>;

const StepSchema = z.discriminatedUnion("step", [
  z.strictObject({ step: z.literal("waiting"), at_ms: time }),
  z.strictObject({ step: z.literal("loading"), at_ms: time }),
  z.strictObject({ step: z.literal("code_search"), at_ms: time, position: z.string(), passages: z.array(z.string()) }),
  z.strictObject({ step: z.literal("start"), at_ms: time, passages: z.array(PassageSchema) }),
  z.strictObject({ step: z.literal("call"), at_ms: time, may_search: z.boolean() }),
  z.strictObject({ step: z.literal("search"), at_ms: time, query: z.string().nullable(), passages: z.array(PassageSchema) }),
  z.strictObject({ step: z.literal("again"), at_ms: time }),
  z.strictObject({ step: z.literal("written"), at_ms: time, statements: z.number().int().nonnegative() }),
  z.strictObject({ step: z.literal("checking"), at_ms: time, models: z.number().int().nonnegative() }),
  z.strictObject({ step: z.literal("reply"), at_ms: time }),
  z.strictObject({ step: z.literal("done"), at_ms: time }),
  z.strictObject({ step: z.literal("failed"), at_ms: time, code: z.string() }),
]);
export type ProgressStep = z.infer<typeof StepSchema>;

const ProgressSchema = z.strictObject({ elapsed_ms: time, steps: z.array(StepSchema) });
export type Progress = z.infer<typeof ProgressSchema>;

/** The steps so far, or null when the response is not one. */
export function parseProgress(raw: unknown): Progress | null {
  const parsed = ProgressSchema.safeParse(raw);
  return parsed.success ? parsed.data : null;
}

/** How often the page asks, and after how many answers in a row without steps it says that none come. */
export const ASK_EVERY_MS = 500;
export const SILENT_AFTER = 6;
