import { screen } from "@testing-library/react";

import { answered, fixture } from "./_panel";

/**
 * Issue #136: where an agent answer came from. Only the `replay` signal turns the chip into a
 * replay: the mock sends it with its recorded runs, the real API with the stored comparison runs of
 * 20 December 2026 (its stored-runs route). An answer without it, as every run the API generates, is
 * one generated now.
 */
const DATES = fixture("analyst-dates");

afterEach(() => {
  vi.unstubAllGlobals();
});

const answer = (run: unknown) => answered(run, { recorded: 1 });

describe("the origin of an agent answer", () => {
  it("is 'neu erzeugt' for an answer that carries no replay signal", async () => {
    expect(DATES.comparison).not.toHaveProperty("replay");
    await answer(DATES.comparison);
    expect(screen.getByTestId("agent-origin").textContent).toBe("neu erzeugt");
    expect(screen.getByTestId("agent-replay-note").textContent).toContain("Die Antwort unten wird jetzt neu erzeugt.");
  });

  it("is a replay for an answer marked as stored", async () => {
    await answer({ ...DATES.comparison, replay: true });
    expect(screen.getByTestId("agent-origin").textContent).toBe("gespeicherte Antwort (Wiedergabe)");
    expect(screen.getByTestId("agent-run").textContent).not.toContain("neu erzeugt");
    expect(screen.getByTestId("agent-replay-note").textContent).not.toContain("neu erzeugt");
  });
});
