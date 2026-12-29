import { answered, fixture, texts } from "./_panel";

/**
 * Issue #176 and #182: what the panel says about the source check. The response names how many
 * judges ran, never which. Expected texts are written by hand.
 */
const GATE = fixture("analyst-gate");
const SECOND = GATE.second_check;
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

  /** The run with a second check, its figures and its mode as given here. */
  const second = (check: object) => ({
    ...SECOND,
    verification: {
      ...SECOND.verification,
      source_check: { ...SECOND.verification.source_check, latency_s: 6.2, cost_usd: 0.0351 },
      second_check: { ...SECOND.verification.second_check, latency_s: 16.2, cost_usd: 0.4113, ...check },
    },
  });
  const TODAY = "Code-Prüfungen und Quellenprüfung durch 2 Prüfmodelle (6.2 s, USD 0.0351).";

  it("says how many statements the second check read when it decides (#184)", async () => {
    await answered(second({}));
    expect(texts("agent-checks-ran")).toEqual([TODAY + " Zweite Prüfung von 9 Aussagen (16.2 s, USD 0.4113)."]);
  });

  it("says that an enforced second check did not run, or had nothing to read", async () => {
    await answered(second({ status: "failed" }));
    expect(texts("agent-checks-ran")).toEqual([TODAY + " Die zweite Prüfung lieferte kein verwertbares Ergebnis."]);
    document.body.innerHTML = "";
    await answered(second({ status: "not_asked", asked: 0 }));
    expect(texts("agent-checks-ran").slice(-1)).toEqual([TODAY + " Für die zweite Prüfung blieb keine Aussage."]);
  });

  it("claims no second check where it decides nothing: in shadow, in baseline and in an older record", async () => {
    const silent = { status: null, asked: null, withheld: null, latency_s: null, cost_usd: null };
    await answered(second({ mode: "shadow", ...silent }));
    expect(texts("agent-checks-ran")).toEqual([TODAY + " Eine zweite Prüfung läuft zur Beobachtung mit und entscheidet hier nichts."]);
    document.body.innerHTML = "";
    await answered(second({ mode: "shadow", ...silent, status: "ran", latency_s: 14, cost_usd: 0.5239 }));
    expect(texts("agent-checks-ran").slice(-1)).toEqual([TODAY + " Eine zweite Prüfung läuft zur Beobachtung mit und entscheidet hier nichts (14.0 s, USD 0.5239)."]);
    document.body.innerHTML = "";
    await answered(second({ mode: "baseline", ...silent }));
    expect(texts("agent-checks-ran").slice(-1)).toEqual([TODAY]);
    document.body.innerHTML = "";
    const older = second({});
    const { second_check: _, ...verification } = older.verification;
    await answered({ ...older, verification });
    expect(texts("agent-checks-ran").slice(-1)).toEqual([TODAY]);
  });

  it("never shows a replayed answer as checked now", async () => {
    await answered({ ...DATES.comparison, replay: true });
    expect(texts("agent-checks-ran")).toEqual([
      "Gespeicherte Antwort: die Prüfergebnisse sind die aufgezeichneten; bei der Wiedergabe lief keine Prüfung neu.",
    ]);
  });
});
