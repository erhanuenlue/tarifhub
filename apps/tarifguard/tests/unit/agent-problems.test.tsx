import { readFileSync } from "node:fs";
import path from "node:path";

import { fireEvent, render, screen } from "@testing-library/react";

import { AgentPanel } from "@/components/analyst/AgentPanel";
import { answerProblemsText } from "@/lib/analyst";

/**
 * Issue #163: a refused answer names its failing checks by kind and count under the panel's
 * "no accepted answer" label; an accepted answer, or a run recorded before the kinds, shows none.
 */
const DATES = JSON.parse(readFileSync(path.join(process.cwd(), "tests/fixtures/analyst-dates.json"), "utf8"));
const none = () => undefined;

afterEach(() => {
  vi.unstubAllGlobals();
});

async function answer(run: unknown) {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => ({ ok: true, json: async () => run })),
  );
  render(<AgentPanel positions={["4700.00"]} from="2026-01-01" to="2026-07-01" recorded={1} onOpen={none} />);
  fireEvent.click(screen.getByTestId("agent-start"));
  return screen.findByTestId("agent-run");
}

const refused = {
  ...DATES.comparison,
  outcome: "invalid_answer",
  status: null,
  detail: "schema_invalid",
  answer: null,
  answer_problems: { missing_key: 3, unexpected_key: 4, schema_copied: 1 },
};

describe("the failing checks of a refused answer", () => {
  it("are named by kind and count under the 'no accepted answer' label", async () => {
    await answer(refused);
    const outcome = screen.getByTestId("agent-outcome");
    expect(outcome.textContent).toContain("Keine angenommene Antwort: invalid_answer (schema_invalid)");
    const problems = screen.getByTestId("agent-answer-problems");
    expect(outcome.contains(problems)).toBe(true);
    expect(problems.textContent).toBe(
      "Fehlgeschlagene Prüfungen: Feld fehlt 3 · unerwartetes Feld 4 · Form des Schemas statt einer Antwort 1",
    );
  });

  it("show an unknown kind by its code", () => {
    expect(answerProblemsText({ later_kind: 2 })).toBe("Fehlgeschlagene Prüfungen: later_kind 2");
  });

  it("are absent for an accepted answer and for a run recorded before them", async () => {
    await answer(DATES.comparison);
    expect(screen.queryByTestId("agent-answer-problems")).toBeNull();
    expect(answerProblemsText(null)).toBe("");
    expect(answerProblemsText(undefined)).toBe("");
  });
});
