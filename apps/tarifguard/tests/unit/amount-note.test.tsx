import { screen } from "@testing-library/react";

import type { AgentRunResponse } from "@/lib/analyst";

import { answered, fixture, texts } from "./_panel";

/**
 * Below a model's statements stands one sentence on the two faults with amounts that no check finds yet, and on which
 * answer is valid. /change-analyst says it in the same words at «Entwurf» and «Prüfung» (e2e/ai-page.spec.ts).
 */
const GATE = fixture("analyst-gate");
const NOTE =
  "Ein Sprachmodell kann einen Betrag der falschen Position zuordnen oder einen Vorschlag als Entscheid darstellen. " +
  "Gültig ist die Antwort, die Code baut.";

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("the sentence on faults with amounts", () => {
  for (const replay of [undefined, true])
    it(`stands once below the statements of a ${replay ? "stored" : "new"} run, outside the AI surface`, async () => {
      await answered({ ...(GATE.passages as AgentRunResponse), replay });
      expect(texts("agent-amount-note")).toEqual([NOTE]);
      const note = screen.getByTestId("agent-amount-note");
      expect(note.closest(".ai-content")).toBeNull();
      const last = screen.getAllByTestId("agent-claim").at(-1)!;
      expect(last.compareDocumentPosition(note) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    });

  it("is absent where no statement is shown", async () => {
    await answered(GATE.nothing_released);
    expect(screen.getByTestId("agent-nothing")).toBeInTheDocument();
    expect(texts("agent-amount-note")).toEqual([]);
  });

  it("is absent when only code confirmed the statement, even with a commentary citation", async () => {
    await answered(GATE.run_2_source_check_off);
    expect(screen.getByTestId("agent-claim")).toHaveTextContent("kein Prüfmodell hat sie gelesen");
    expect(screen.getByTestId("agent-citation")).toBeInTheDocument();
    expect(texts("agent-amount-note")).toEqual([]);
  });
});
