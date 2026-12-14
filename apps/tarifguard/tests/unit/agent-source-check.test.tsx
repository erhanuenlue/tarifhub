import { readFileSync } from "node:fs";
import path from "node:path";

import { fireEvent, render, screen, within } from "@testing-library/react";

import { AgentPanel } from "@/components/analyst/AgentPanel";

/**
 * Issue #176: the source check's verdicts in the agent panel. A hand-written run (no model call)
 * over the dates fixture's passage: one claim the source check left unconfirmed, one missing
 * evidence entry it withheld because the passage states it. Expected texts are written by hand.
 */
const DATES = JSON.parse(readFileSync(path.join(process.cwd(), "tests/fixtures/analyst-dates.json"), "utf8"));
const PASSAGE = "2026-07-01/p4/s2.2/1";
const none = () => undefined;

const JUDGE = { name: "luna", model: "openai/gpt-6-luna", threshold: 0.9, latency_s: 0.4, cost_usd: 0.0003, calls: 1, failed: 0 };
const RUN = {
  ...DATES.open,
  // the fixture's passage with a document hash, so its button opens the original
  passages: DATES.open.passages.map((p: object) => ({ ...p, document_sha256: "a".repeat(64) })),
  answer: {
    status: "answered",
    claims: [
      { text: "Position 8888.00 ist in der späteren Fassung nicht mehr gelistet.", citations: [PASSAGE] },
      { text: "Die Streichung spart jährlich Kosten.", citations: [PASSAGE] },
    ],
    missing_evidence: ["Es fehlt eine Angabe, dass 8888.00 gestrichen wird."],
  },
  verification: {
    status: "contradicted",
    withheld: [
      {
        where: "missing_evidence",
        index: 0,
        text: "Es fehlt eine Angabe, dass 8888.00 gestrichen wird.",
        positions: ["8888.00"],
        kind: "gap_stated_by_source",
        reason: `Quellenprüfung: Passage ${PASSAGE} nennt, was die Aussage als fehlend bezeichnet (luna 0.95).`,
        passage_id: PASSAGE,
        probability: 0.95,
        judge: "luna",
      },
    ],
    unconfirmed: [
      {
        where: "claims",
        index: 1,
        text: "Die Streichung spart jährlich Kosten.",
        positions: [],
        kind: "not_confirmed",
        cause: "says_nothing",
        reason: "Nicht durch die Quelle bestätigt: luna nicht belegt (Bestätigung 0.10).",
      },
    ],
    checks: [],
    source_check: { status: "ran", policy: "strict", judges: [JUDGE], latency_s: 0.4, cost_usd: 0.0003 },
  },
};

afterEach(() => {
  vi.unstubAllGlobals();
});

async function answer(run: unknown) {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => ({ ok: true, json: async () => run })),
  );
  const onOpen = vi.fn();
  render(<AgentPanel positions={["8888.00"]} from="2026-01-01" to="2026-07-01" recorded={0} onOpen={onOpen} />);
  fireEvent.click(screen.getByTestId("agent-start"));
  await screen.findByTestId("agent-run");
  return onOpen;
}

describe("the source check in the agent panel", () => {
  it("says which checks ran and shows only the confirmed claim as the answer", async () => {
    await answer(RUN);
    expect(screen.getByTestId("agent-checks-ran").textContent).toBe(
      "Code-Prüfungen und Quellenprüfung: luna (0.4 s, USD 0.0003).",
    );
    const shown = screen.getAllByTestId("agent-claim").map((c) => c.textContent ?? "");
    expect(shown).toHaveLength(1);
    expect(shown[0]).toContain("Position 8888.00 ist in der späteren Fassung nicht mehr gelistet.");
    expect(screen.getByTestId("agent-run").textContent).not.toContain("Fehlende Evidenz laut Agent");
  });

  it("lists the unconfirmed claim apart, with its passage and the reason, on the AI surface", async () => {
    const onOpen = await answer(RUN);
    const list = screen.getByTestId("agent-unconfirmed");
    expect(list.textContent).toContain("Nicht durch die Quelle bestätigt");
    const items = within(list).getAllByRole("listitem");
    expect(items).toHaveLength(1);
    expect(items[0].querySelector(".ai-content")?.textContent).toBe("Die Streichung spart jährlich Kosten.");
    expect(items[0].textContent).toContain("Grund: Nicht durch die Quelle bestätigt: luna nicht belegt (Bestätigung 0.10).");
    fireEvent.click(within(items[0]).getByTestId("agent-unconfirmed-passage"));
    expect(onOpen).toHaveBeenCalledWith(expect.objectContaining({ page: 4, mode: "text" }));
  });

  it("shows the withheld entry with the passage the source check found and its probability", async () => {
    const onOpen = await answer(RUN);
    const held = within(screen.getByTestId("agent-withheld")).getAllByRole("listitem");
    expect(held).toHaveLength(1);
    expect(held[0].querySelector(".line-through")?.textContent).toBe("Es fehlt eine Angabe, dass 8888.00 gestrichen wird.");
    expect(held[0].textContent).toContain(`Passage ${PASSAGE} nennt, was die Aussage als fehlend bezeichnet (luna 0.95)`);
    fireEvent.click(within(held[0]).getByTestId("agent-withheld-passage"));
    expect(onOpen).toHaveBeenCalledWith(expect.objectContaining({ page: 4 }));
  });

  it("says that only the code checks ran when no judge key is set", async () => {
    await answer({
      ...DATES.open,
      verification: { ...DATES.open.verification, unconfirmed: [], source_check: { status: "off", reason: "no judge key set", judges: [] } },
    });
    expect(screen.getByTestId("agent-checks-ran").textContent).toBe(
      "Nur Code-Prüfungen (Quellenprüfung aus: kein Schlüssel gesetzt).",
    );
    expect(screen.queryByTestId("agent-unconfirmed")).toBeNull();
  });

  it("never shows a replayed answer as checked by judges now", async () => {
    await answer({ ...DATES.open, replay: true });
    expect(screen.getByTestId("agent-checks-ran").textContent).toBe(
      "Nur Code-Prüfungen (gespeicherte Antwort: die Quellenprüfung lief bei der Wiedergabe nicht).",
    );
  });

  it("says that a replayed answer's judge verdicts are the recorded ones (review of PR #177)", async () => {
    await answer({ ...RUN, replay: true });
    const line = screen.getByTestId("agent-checks-ran").textContent;
    expect(line).toBe(
      "Gespeicherte Antwort: Code-Prüfungen und Quellenprüfung (luna) wie aufgezeichnet; bei der Wiedergabe nicht neu ausgeführt.",
    );
    // the line and the recorded verdicts shown below it agree
    expect(screen.getByTestId("agent-withheld").textContent).toContain("luna 0.95");
  });

  it("opens each passage of a group the source check read together (review of PR #177)", async () => {
    const SECOND = "2026-07-01/p4/s2.2/2";
    const onOpen = await answer({
      ...RUN,
      passages: [...RUN.passages, { ...RUN.passages[0], passage_id: SECOND, page: 5 }],
      verification: {
        ...RUN.verification,
        withheld: [
          {
            ...RUN.verification.withheld[0],
            kind: "source_contradicts",
            passage_id: PASSAGE,
            passage_ids: [PASSAGE, SECOND],
          },
        ],
      },
    });
    const buttons = within(screen.getByTestId("agent-withheld")).getAllByTestId("agent-withheld-passage");
    expect(buttons.map((b) => b.textContent)).toEqual(["S. 4Ranking", "S. 5Ranking"]);
    fireEvent.click(buttons[1]);
    expect(onOpen).toHaveBeenCalledWith(expect.objectContaining({ page: 5 }));
  });
});
