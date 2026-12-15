import { screen } from "@testing-library/react";

import { answered, fixture } from "./_panel";

/**
 * Issue #136: where an agent answer came from. Only the mock's `replay` signal turns the chip into
 * a replay; an answer without it (every answer of the real API) is still one generated now.
 */
const DATES = fixture("analyst-dates");

afterEach(() => {
  vi.unstubAllGlobals();
});

const answer = (run: unknown) => answered(run, { recorded: 1 });

describe("the origin of an agent answer", () => {
  it("is 'neu erzeugt' for an answer that carries no mock signal", async () => {
    expect(DATES.comparison).not.toHaveProperty("replay");
    await answer(DATES.comparison);
    expect(screen.getByTestId("agent-origin").textContent).toBe("neu erzeugt");
    expect(screen.getByTestId("agent-replay-note").textContent).toContain("Die Antwort unten wird jetzt neu erzeugt.");
  });

  it("is a replay for an answer the mock marks as stored", async () => {
    await answer({ ...DATES.comparison, replay: true });
    expect(screen.getByTestId("agent-origin").textContent).toBe("gespeicherte Antwort (Wiedergabe)");
    expect(screen.getByTestId("agent-run").textContent).not.toContain("neu erzeugt");
    expect(screen.getByTestId("agent-replay-note").textContent).not.toContain("neu erzeugt");
  });
});
