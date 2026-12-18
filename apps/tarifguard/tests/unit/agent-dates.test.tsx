import { screen } from "@testing-library/react";

import { answered, fixture, texts } from "./_panel";

/**
 * Effective dates in the agent panel, over the service's own gate: tests/fixtures/analyst-dates.json
 * holds hand-written answers (no model call) as answer_gate.gate returns them
 * (tools/commentary_rag/test_answer_check.py builds the file and fails when it differs).
 * Expected texts are written by hand, never computed with the code under test.
 */
const DATES = fixture("analyst-dates");

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("an effective date in the agent's answer", () => {
  it("is never shown where the brief names no date", async () => {
    const { run } = await answered(DATES.open);
    expect(screen.queryAllByTestId("agent-claim")).toHaveLength(0);
    expect(texts("agent-refused")[1]).toBe(
      "Aussage 2: zurückgehalten. Die Prüfung konnte die Zahlen oder Daten der Aussage nicht eindeutig zuordnen.",
    );
    expect(run.textContent).not.toContain("entfällt per");
  });

  it("is shown only where it is the brief's and its passage belongs to the position", async () => {
    await answered(DATES.comparison);
    expect(texts("agent-claim-text")).toEqual(["Die Senkung der Position 4700.00 tritt per 1. Juli 2026 in Kraft."]);
    expect(texts("agent-refused")).toEqual([
      "Aussage 1: zurückgehalten. Die Angaben 4700.00 · 21.6 · 16.6 und 1 weitere stehen in keiner der zitierten Passagen.",
      "Aussage 3: zurückgehalten. Die Prüfung konnte die zitierten Passagen nicht der genannten Position zuordnen.",
    ]);
  });
});
