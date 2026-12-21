import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import path from "node:path";

import { AgentFactsSchema } from "@/lib/agent-search";
import { EvidenceAnswerSchema } from "@/lib/evidence";
import { OrderFactsSchema } from "@/lib/evidence-order";
import { STORED_READERS, type StoredStep } from "@/lib/stored-shape";

/**
 * The readers of the stored runs of 20 December 2026 (docs/evidence/2026-12-20-agent-live/). Each of
 * the eight product cells holds three bodies the API sent that day: the evidence answer, its search
 * (an evidence answer) or the agent's facts, and the model's order; the facts nest an evidence answer
 * each. PR #229 changed the evidence answer afterwards under the same schema name, and the live
 * readers refuse all 24 bodies. lib/stored-shape.ts reads exactly the shape of that day, frozen with
 * the stored files (its SHA-256 stands in their list), and refuses an answer of today's shape.
 */
const REPO = path.join(process.cwd(), "..", "..");
const FOLDER = path.join(REPO, "docs", "evidence", "2026-12-20-agent-live");
const read = (file: string) => JSON.parse(readFileSync(file, "utf8"));
const MANIFEST = read(path.join(FOLDER, "manifest.json")) as { cells: { id: string; path: string }[] };
const PRODUCT = MANIFEST.cells.filter((c) => c.path === "produkt").map((c) => c.id);

type Served = Record<string, { status: number; body: Record<string, unknown> }>;
function bodies(cell: string): [StoredStep, Record<string, unknown>][] {
  const served = read(path.join(FOLDER, "answers", cell + ".json")).served as Served;
  return Object.entries(served).map(([key, value]) => [key.split("/").pop() as StoredStep, value.body]);
}
const ALL_24 = PRODUCT.flatMap((cell) => bodies(cell).map(([step, body]) => [cell, step, body] as const));
const LIVE = { answer: EvidenceAnswerSchema, search: EvidenceAnswerSchema, agent: AgentFactsSchema, order: OrderFactsSchema };

describe("the stored runs' bodies", () => {
  it("are 24: three per product cell", () => {
    expect(PRODUCT).toEqual(["P01", "P02", "P03", "P04", "P05", "P06", "P07", "P08"]);
    expect(ALL_24).toHaveLength(24);
  });

  it.each(ALL_24.map(([cell, step, body]) => [`${cell} ${step}`, step, body] as const))(
    "%s: the stored reader reads it",
    (_name, step, body) => {
      const parsed = STORED_READERS[step].safeParse(body);
      expect(parsed.success, JSON.stringify(parsed.error?.issues.slice(0, 3))).toBe(true);
    },
  );

  it.each(ALL_24.map(([cell, step, body]) => [`${cell} ${step}`, step, body] as const))(
    "%s: the live reader refuses it, as before, and only for the nested answer",
    (_name, step, body) => {
      const parsed = LIVE[step].safeParse(body);
      expect(parsed.success).toBe(false);
      if (step === "agent" || step === "order") {
        expect(parsed.error?.issues.every((issue) => issue.path[0] === "answer")).toBe(true);
      }
    },
  );

  it("an answer of today's shape is refused by the stored reader", () => {
    const today = read(path.join(process.cwd(), "tests", "fixtures", "evidence", "test-pair-a.json")) as unknown[];
    expect(today.length).toBeGreaterThan(0);
    for (const answer of today) {
      expect(EvidenceAnswerSchema.safeParse(answer).success).toBe(true);
      expect(STORED_READERS.search.safeParse(answer).success).toBe(false);
    }
    const [, facts] = bodies("P02").find(([step]) => step === "agent")!;
    expect(STORED_READERS.agent.safeParse({ ...facts, answer: today[today.length - 1] }).success).toBe(false);
  });

  it("is strict: an unknown key, a filled-in check, a coerced number or a free notice text is refused", () => {
    const [, answer] = bodies("P03").find(([step]) => step === "search")!;
    const changes: ((a: Record<string, unknown> & { positions: Record<string, unknown>[]; notices: unknown[] }) => void)[] = [
      (a) => Object.assign(a, { extra: 1 }),
      (a) => Object.assign(a.positions[0], { check: null }),
      (a) => Object.assign(a, { revision: "2" }),
      (a) => a.notices.push({ kind: "notice", code: "no_reason", text: "Frei geschrieben", position: null, column: null, reference: null }),
    ];
    for (const change of changes) {
      const copy = structuredClone(answer) as Parameters<(typeof changes)[number]>[0];
      change(copy);
      expect(STORED_READERS.search.safeParse(copy).success).toBe(false);
    }
  });

  it("the reader is frozen with the stored files: its SHA-256 stands in their list", () => {
    const pins = read(path.join(FOLDER, "stored-runs.json")) as { readers: Record<string, string> };
    const file = "apps/tarifguard/lib/stored-shape.ts";
    expect(createHash("sha256").update(readFileSync(path.join(REPO, file))).digest("hex")).toBe(pins.readers[file]);
  });
});
