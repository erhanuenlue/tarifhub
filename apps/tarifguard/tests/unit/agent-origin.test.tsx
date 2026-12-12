import { readFileSync } from "node:fs";
import path from "node:path";

import { fireEvent, render, screen } from "@testing-library/react";

import { AgentPanel } from "@/components/analyst/AgentPanel";

/**
 * Issue #136: where an agent answer came from. Only the mock's `replay` signal turns the chip into
 * a replay; an answer without it (every answer of the real API) is still one generated now.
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
