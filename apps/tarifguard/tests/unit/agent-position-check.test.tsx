import { screen } from "@testing-library/react";

import { TracePanel, traceRows } from "@/components/ai/Panels";
import { costOf } from "@/lib/ai-run";
import { type AgentRunResponse, type AgentSecondCheck, checksRanText, MARK_MEANING, markMeaning } from "@/lib/analyst";

import { accounting } from "../../e2e-live/live-run";
import V02 from "../fixtures/stored-runs/V02.json";
import { answered, fixture, texts } from "./_panel";

/**
 * The third check, «does the statement apply to the position asked about?»: what a page says where it decides, and that it
 * says nothing where it does not. The response carries its entry only when it is enforced. Expected texts are written by hand,
 * in the words Erhan approved.
 */
const RUN = V02.served.run as unknown as AgentRunResponse;
const GATE = fixture("analyst-gate");
const ENTRY: AgentSecondCheck = { mode: "enforced", status: "ran", asked: 9, withheld: 1, latency_s: 12, cost_usd: 0.1 };
const REASON = "Die Prüfung konnte nicht bestätigen, dass die Aussage für die gefragte Position gilt";
const HELD = { where: "claims", index: 5, name: "Aussage 6", mark: "unconfirmed", cause: "position_unconfirmed", reason: REASON };
const JUDGES = " Danach hat das zweite Prüfmodell sie als vollständig belegt bewertet und ihre Belege wörtlich aus diesen Passagen zitiert.";

const withEntry = (entry: Partial<AgentSecondCheck>, more: object = {}) => ({
  ...GATE.second_check,
  verification: {
    ...GATE.second_check.verification,
    source_check: { ...GATE.second_check.verification.source_check, latency_s: 6.2, cost_usd: 0.0351 },
    second_check: { ...GATE.second_check.verification.second_check, latency_s: 16.2, cost_usd: 0.4113 },
    position_check: { ...ENTRY, ...entry },
    ...more,
  },
});
const TWO = "Code-Prüfungen und Quellenprüfung durch 2 Prüfmodelle (6.2 s, USD 0.0351). Zweite Prüfung von 9 Aussagen (16.2 s, USD 0.4113).";

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("where the third check decides", () => {
  it("the line below the answer names it after the second one", async () => {
    await answered(withEntry({}), { code: "1368.00" });
    expect(texts("agent-checks-ran")).toEqual([TWO + " Dritte Prüfung von 9 Aussagen (12.0 s, USD 0.1000)."]);
  });

  it("the line says one statement, none, and a check that brought nothing", () => {
    const { source_check: source, second_check: second } = withEntry({}).verification;
    const said = (entry: Partial<AgentSecondCheck>) => checksRanText(source, false, false, second, { ...ENTRY, ...entry }).slice(TWO.length);
    expect(said({ asked: 1 })).toBe(" Dritte Prüfung von 1 Aussage (12.0 s, USD 0.1000).");
    expect(said({ asked: 0, status: "not_asked" })).toBe(" Für die dritte Prüfung blieb keine Aussage.");
    expect(said({ status: "failed" })).toBe(" Die dritte Prüfung lieferte kein verwertbares Ergebnis.");
  });

  it("the legend says what «bestätigt» and «nicht bestätigt» stand for", async () => {
    await answered(withEntry({}), { code: "1368.00" });
    expect(texts("agent-mark-meaning")).toContain(
      "bestätigt (Prüfmodelle): " + MARK_MEANING.judges + JUDGES + " Eine dritte Prüfung hat bestätigt, dass die Aussage für die gefragte Position gilt.",
    );
    expect(texts("agent-mark-meaning")).toContain(
      "nicht bestätigt: Nicht alle Prüfmodelle haben die Aussage mit der erforderlichen Sicherheit bestätigt, oder die Zahlenprüfung konnte eine ihrer Angaben nicht bestätigen, " +
        "oder das zweite Prüfmodell bewertet sie nicht als vollständig belegt, oder die zweite Prüfung lieferte kein verwertbares Ergebnis, " +
        "oder die dritte Prüfung konnte nicht bestätigen, dass sie für die gefragte Position gilt. Sie ist nicht Teil der Antwort.",
    );
    for (const mark of ["brief", "withheld", "unchecked"] as const) expect(markMeaning(mark, "enforced", "enforced")).toBe(MARK_MEANING[mark]);
  });

  it("a statement it withholds stands there with the approved reason", async () => {
    await answered(withEntry({}, { not_released: [HELD] }), { code: "1368.00" });
    expect(texts("agent-refused")).toEqual([`Aussage 6: nicht bestätigt. ${REASON}.`]);
  });

  it("«Trace und Kosten» has a third check row, and the sum counts it", () => {
    const run = { ...RUN, verification: { ...RUN.verification, position_check: ENTRY } };
    const rows = traceRows(run).filter((r) => r.name.includes("Prüfung"));
    expect(rows.map((r) => Object.values(r).join(" | "))).toEqual([
      "Erste Prüfung, je Aussage | gpt-6-luna und gpt-6.3-astra | – | 8.1 s | 0.080",
      "Zweite Prüfung, je Aussage | gpt-6.3-astra | – | 14.0 s | 0.524",
      "Dritte Prüfung, gefragte Position | ein Prüfmodell | – | 12.0 s | 0.100",
    ]);
    expect(costOf(run)).toBeCloseTo(costOf(RUN) + 0.1, 9);
  });
});

describe("where it does not decide", () => {
  it("the stored run V02 opens with two check rows and its sum of before", () => {
    expect(RUN.verification.position_check).toBeUndefined();
    expect(traceRows(RUN).filter((r) => r.name.includes("Prüfung"))).toHaveLength(2);
    expect(costOf(RUN).toFixed(2)).toBe("0.76");
  });

  it("no text of the page names it", async () => {
    await answered(withEntry({}, { position_check: undefined }), { code: "1368.00" });
    expect(texts("agent-checks-ran")).toEqual([TWO]);
    expect(document.body.textContent).not.toMatch(/dritte Prüfung/i);
    for (const mark of ["judges", "brief", "withheld", "unconfirmed", "unchecked"] as const)
      for (const mode of [undefined, "baseline", "shadow"] as const) {
        expect(markMeaning(mark, "enforced", mode)).toBe(markMeaning(mark, "enforced"));
        expect(markMeaning(mark, undefined, mode)).toBe(MARK_MEANING[mark]);
      }
  });
});

describe("the accounting of a paid browser run", () => {
  /** The checks of a run record as the API writes them, shortened to what the accounting reads. */
  const record = {
    provider: { route: "claude", model: "claude-opus-5-5" }, calls: [], attempts: [], cost_usd: 0.16,
    verification: { source_check: { judges: [{ model: "openai/gpt-6-luna", calls: 2, failed: 0, cost_usd: 0.03 }] } },
    second_check: { mode: "enforced", variant: "V1b", model: "gpt-6.3-astra", statements: [{ attempts: [{ cost_usd: 0.05, error: null }] }] },
  };
  const third = {
    mode: "enforced", question: "k1-v1", model: "gpt-6.3-astra",
    statements: [
      { outcome: "confirmed", cost_usd: 0.02, attempts: [{ error: "busy" }, { error: null }] },
      { outcome: "by_code", cost_usd: 0, attempts: [] },
    ],
  };

  it("counts the third check when the record holds one", () => {
    const [before, after] = [accounting(record), accounting({ ...record, position_check: third })];
    expect(after.accounts.at(-1)).toEqual({
      provider: "openai", who: "third check k1-v1 gpt-6.3-astra (enforced)", requests: 2, attempts: 2, failed: 1, cost_usd: 0.02,
    });
    expect(after.total_usd).toBeCloseTo(before.total_usd + 0.02, 9);
    expect(after.by_provider.openai.requests).toBe(before.by_provider.openai.requests + 2);
  });

  it("is the one of before without it, and where it stands on baseline", () => {
    expect(accounting({ ...record, position_check: { mode: "baseline" } })).toEqual(accounting(record));
  });
});

it("the panel draws the third row", async () => {
  const { render } = await import("@testing-library/react");
  render(<TracePanel run={{ ...RUN, verification: { ...RUN.verification, position_check: ENTRY } }} of="Gespeicherter Lauf" onClose={() => {}} />);
  expect(screen.getByTestId("trace").textContent).toContain("Dritte Prüfung, gefragte Position");
});
