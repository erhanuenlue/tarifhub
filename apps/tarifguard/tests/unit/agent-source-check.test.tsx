import { answered, fixture, texts } from "./_panel";

/**
 * Issue #176 and #182: what the panel says about the source check. The response names how many
 * judges ran, never which. Expected texts are written by hand.
 */
const GATE = fixture("analyst-gate");
const DATES = fixture("analyst-dates");
const ran = (source: object) => ({
  ...GATE.run_2,
  verification: { ...GATE.run_2.verification, source_check: { ...GATE.run_2.verification.source_check, ...source } },
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("the source check in the agent panel", () => {
  it("says how many judges read the answer, how long it took and what it cost", async () => {
    await answered(ran({ latency_s: 6.2, cost_usd: 0.0351 }));
    expect(texts("agent-checks-ran")).toEqual(["Code-Prüfungen und Quellenprüfung durch 2 Prüfmodelle (6.2 s, USD 0.0351)."]);
  });

  it("says that only the code checks ran when no judge read the answer", async () => {
    await answered(GATE.run_2_source_check_off);
    expect(texts("agent-checks-ran")).toEqual(["Nur Code-Prüfungen."]);
  });

  it("never shows a replayed answer as checked now", async () => {
    await answered({ ...DATES.comparison, replay: true });
    expect(texts("agent-checks-ran")).toEqual([
      "Gespeicherte Antwort: die Prüfergebnisse sind die aufgezeichneten; bei der Wiedergabe lief keine Prüfung neu.",
    ]);
  });
});
