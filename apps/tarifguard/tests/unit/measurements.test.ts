import { writeFileSync } from "node:fs";
import path from "node:path";

import { MEASURED } from "@/lib/measurements";

import { FILES, onDisk, readMeasurements } from "../measurements-source";

/** lib/measurements.json holds exactly what the committed evidence says. Run with WRITE_MEASUREMENTS=1 to write it afresh. */
describe("the numbers of the view «Messung»", () => {
  it("are those the committed evidence gives", () => {
    const fresh = readMeasurements();
    if (process.env.WRITE_MEASUREMENTS === "1") writeFileSync(path.join(__dirname, "../../lib/measurements.json"), JSON.stringify(fresh, null, 1) + "\n");
    expect(MEASURED).toEqual(JSON.parse(JSON.stringify(fresh)));
  });

  it("say what the ticket of 28 December 2026 names", () => {
    const m = readMeasurements();
    expect(m.search).toEqual({ of: 76, words: 68, ours: 73, reranked: 74 });
    expect(m.agent.small).toEqual({ evidenceCases: 4, evidenceOf: 13, evidence: [7, 11, 13], cases: 5, solved: [3, 4, 5] });
    expect(m.agent.large).toEqual({ of: 19, fixed: 18, agent: 18, extended: 18 });
    expect(m.agent.page).toEqual({ same: 36, of: 36 });
    expect([m.draft.full, m.draft.notFull, m.draft.statements, m.draft.noLink]).toEqual([36, 35, 71, 33]);
    expect(m.check.judges.map((j) => [j.model, j.kappa])).toEqual([["gpt-6.2-astra", 0.69], ["gemini-4-carbon", 0.41], ["jev-1.14.0", 0.26], ["gpt-6-luna", 0.13]]);
    expect(m.check.specialist).toEqual({ model: "gpt-6.2-astra", kappa: 0.36 });
    expect(m.check.remeasured).toEqual({ model: "gpt-6.3-astra", day: "2026-12-28", kappas: [0.83, 0.69, 0.69], meets: 3 });
    expect(m.check.fresh).toEqual({ answers: 100, day: "2026-12-29", kappas: [0.26, 0.39, 0.33] });
    expect(m.check.claude).toEqual({ answers: 40, author: [29, 6, 5], specialist: [21, 9, 10] });
    expect(m.check.statements).toEqual({ falseOnes: 40, falseThrough: 0, trueOnes: 11, trueHeld: 2, passes: 3, models: ["gpt-6-luna", "gpt-6.3-astra"] });
    expect([m.check.alone.model, m.check.alone.passes, m.check.alone.of]).toEqual(["gpt-6.3-astra", 2, 3]);
    expect([m.answer.first, m.answer.again, m.answer.fresh, m.answer.third, m.answer.wrongInFirst]).toEqual([[12, 20], [15, 20], [0, 5], [18, 18], 1]);
    expect(m.training).toEqual({ of: 17, runs: [[2, 0], [0, 7], [1, 10]], untrained: 0, untrainedForgiven: 4 });
  });

  it.each([
    ["a search result", FILES.SEARCH, (t: string) => t.replaceAll('"H": 73', '"H": 75')],
    ["the row of the small trial", FILES.PHASE3, (t: string) => t.replace("| Gold evidence items in context (4 cases, of 13) | 7 |", "| Gold items | 7 |")],
    ["the row of the larger trial", FILES.CHAPTER, (t: string) => t.replace("| Cases solved | 18 of 19 |", "| Cases | 18 of 19 |")],
    ["the count of the search ways", FILES.WAYS, (t: string) => t.replace("Agent-Antworten stimmen damit überein", "Antworten")],
    ["entry 14", FILES.RATINGS, (t: string) => t.replaceAll("36 belegt, 31 teilweise, 4 nicht belegt", "37 belegt, 31 teilweise, 4 nicht belegt")],
    ["a judge's kappa", FILES.Z4, (t: string) => t.replace("| astra | reasoning | 0.90 | 0.69 |", "| astra | reasoning | 0.90 | 0.75 |")],
    ["the second rating", FILES.RATINGS_2, (t: string) => t.replace('"kappa": 0.36', '"kappa": 0.46')],
    ["the false reason", FILES.CAUSAL, (t: string) => t.replace("- **b45**", "- **b46**")],
    ["a kappa of the re-measurement", FILES.REMEASURED, (t: string) => t.replace(/"kappa": (-?)0\.\d/g, '"kappa": $10.0')],
    ["a pass that meets the thresholds", FILES.REMEASURED, (t: string) => t.replace(/("meets_both_thresholds": \{\s*"passes": )\d/, "$19")],
    ["a pass of the re-measurement", FILES.REMEASURED, (t: string) => t.replace('"pass": 3', '"pass": 2')],
    ["a kappa on the new answers", FILES.MORE, (t: string) => t.replace('"kappa": 0.25816', '"kappa": 0.65816')],
    ["the model of the new answers", FILES.MORE, (t: string) => t.replaceAll('"gpt-6.3-astra": 160', '"gpt-6.4-astra": 160')],
    ["the training runs", FILES.TRAINING, (t: string) => t.replace("| V2 seed 1 | 7 of 17 | 7 of 17 | 7 |", "")],
  ] as [string, string, (text: string) => string][])("stops when %s is no longer there", (_, file, change) => {
    const text = onDisk(file);
    expect(change(text), "the change has to hit").not.toBe(text);
    expect(() => readMeasurements((f) => (f === file ? change(text) : onDisk(f)))).toThrow();
  });
});
