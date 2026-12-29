import { screen } from "@testing-library/react";

import { answerProblemsText } from "@/lib/analyst";

import { answered, fixture } from "./_panel";

/**
 * Issue #163: a refused answer names its failing checks by kind and count under the panel's
 * "no accepted answer" label; an accepted answer, or a run recorded before the kinds, shows none.
 */
const DATES = fixture("analyst-dates");

afterEach(() => {
  vi.unstubAllGlobals();
});

const answer = (run: unknown) => answered(run, { recorded: 1 });

const refused = {
  ...DATES.comparison,
  outcome: "invalid_answer",
  detail: "schema_invalid",
  answer: null,
  answer_problems: { missing_key: 3, unexpected_key: 4, schema_copied: 1 },
};

describe("the failing checks of a refused answer", () => {
  it("are named by kind and count under the 'no accepted answer' label", async () => {
    await answer(refused);
    const outcome = screen.getByTestId("agent-outcome");
    expect(outcome.textContent).toContain("Keine angenommene Antwort: Modellantwort nicht verwertbar. Der Lauf ist trotzdem vollständig");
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
