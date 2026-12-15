import { readFileSync } from "node:fs";
import path from "node:path";

import { fireEvent, render, screen, within } from "@testing-library/react";

import { AgentPanel } from "@/components/analyst/AgentPanel";

/**
 * Issue #175 / #179: the Claude route's attempts and notice, and one mark per statement from the
 * source check, in the agent panel. The runs are MOCK runs (tests/fixtures/analyst-claude-cases.json:
 * hand-written, no model or judge call). Expected texts are written by hand.
 */
const MOCK = JSON.parse(readFileSync(path.join(process.cwd(), "tests/fixtures/analyst-claude-cases.json"), "utf8"));
const DATES = JSON.parse(readFileSync(path.join(process.cwd(), "tests/fixtures/analyst-dates.json"), "utf8"));

afterEach(() => {
  vi.unstubAllGlobals();
});

async function answer(run: unknown) {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => ({ ok: true, json: async () => run })),
  );
  render(<AgentPanel positions={["4700.00"]} from="2026-01-01" to="2026-07-01" recorded={0} onOpen={vi.fn()} />);
  fireEvent.click(screen.getByTestId("agent-start"));
  return screen.findByTestId("agent-run");
}

const texts = (id: string) => screen.queryAllByTestId(id).map((e) => e.textContent ?? "");

const MEANING = {
  confirmed: "bestätigt: Die Quellenprüfung hat die Aussage gegen ihre Passagen gelesen, und alle Prüfer finden sie dort belegt.",
  withheld:
    "zurückgehalten: Eine Prüfung hält die Aussage zurück, weil die Belege ihr widersprechen, ihre Zitate sie nicht tragen oder der Brief sie nicht prüfen kann. Sie wird nicht als Antwort gezeigt; der Grund steht bei ihr.",
  unconfirmed:
    "nicht bestätigt: Die Quellenprüfung fand in den Passagen keine Bestätigung. Falsch ist die Aussage damit nicht, aber sie gilt nicht als belegt.",
  unchecked:
    "nicht von der Quellenprüfung gelesen: Die Quellenprüfung hat diese Aussage nicht gelesen. Die Code-Prüfungen fanden keinen Widerspruch; bestätigt ist sie damit nicht.",
};

describe("the Claude route's attempts and notice", () => {
  it("lists the one attempt of an answer at effort high, with its outcome and cost", async () => {
    await answer(MOCK.answered);
    expect(texts("agent-attempt")).toEqual(["Versuch 1: Effort high · Antwort erhalten · USD 0.0921"]);
    expect(screen.queryByTestId("agent-notice")).toBeNull();
    expect(texts("agent-claim")).toHaveLength(1);
  });

  it("lists both attempts when the answer came at effort low after high was lost to thinking", async () => {
    await answer(MOCK.low_retry);
    expect(texts("agent-attempt")).toEqual([
      "Versuch 1: Effort high · Ausgabelimit mit Nachdenken ausgeschöpft, keine Antwort · USD 0.6764",
      "Versuch 2: Effort low · Antwort erhalten · USD 0.0955",
    ]);
    expect(texts("agent-claim")[0]).toContain("Die Senkung der Position 4700.00 tritt per 1. Juli 2026 in Kraft.");
    expect(screen.queryByTestId("agent-notice")).toBeNull();
  });

  it("shows the notice instead of an answer when both attempts were lost, and no generic outcome line", async () => {
    await answer(MOCK.notice);
    expect(screen.getByTestId("agent-notice").textContent).toBe(
      "Keine Antwort: Claude hat das Ausgabelimit von 32'000 Tokens in 2 Versuchen (Effort high, dann low) mit Nachdenken ausgeschöpft, bevor die Antwort vollständig war. Alle Versuche sind verbucht.",
    );
    expect(screen.queryByTestId("agent-outcome")).toBeNull();
    expect(screen.queryAllByTestId("agent-claim")).toHaveLength(0);
    expect(screen.queryByTestId("agent-marks")).toBeNull();
    expect(texts("agent-attempt")).toEqual([
      "Versuch 1: Effort high · Ausgabelimit mit Nachdenken ausgeschöpft, keine Antwort · USD 0.6764",
      "Versuch 2: Effort low · Ausgabelimit mit Nachdenken ausgeschöpft, keine Antwort · USD 0.6764",
    ]);
  });

  it("shows the notice instead of an empty answer", async () => {
    await answer(MOCK.empty);
    expect(screen.getByTestId("agent-notice").textContent).toBe(
      "Keine Antwort: Claude hat eine Antwort ohne eine Aussage und ohne einen offenen Punkt geliefert (keine Aussage, nichts belegt). Sie wird nicht als Antwort gezeigt. Alle Versuche sind verbucht.",
    );
    expect(screen.queryByTestId("agent-status")).toBeNull();
    expect(texts("agent-attempt")[1]).toBe("Versuch 2: Effort low · Antwort erhalten · USD 0.0444");
  });

  it("names the effort of each generation call", async () => {
    await answer(MOCK.low_retry);
    const calls = within(screen.getByTestId("agent-tools")).getAllByTestId("agent-call").map((c) => c.textContent);
    expect(calls[0]).toContain("Effort high");
    expect(calls[1]).toContain("Effort low");
  });

  it("lists no attempts on the local route", async () => {
    await answer(DATES.comparison);
    expect(screen.queryByTestId("agent-attempts")).toBeNull();
  });
});

describe("one mark per statement", () => {
  it("marks every statement in the answer's order, outside the AI surface, and explains each mark used", async () => {
    const run = await answer(MOCK.marks);
    expect(texts("agent-mark")).toEqual([
      "Aussage 1: zurückgehalten",
      "Aussage 2: bestätigt",
      "Aussage 3: zurückgehalten",
      "Aussage 4: zurückgehalten",
      "Aussage 5: nicht bestätigt",
      "Fehlende Evidenz 1: bestätigt",
    ]);
    expect(screen.getByTestId("agent-marks").closest(".ai-content")).toBeNull();
    expect(texts("agent-mark-meaning")).toEqual([MEANING.confirmed, MEANING.withheld, MEANING.unconfirmed]);
    // only the confirmed statements are shown as the answer, numbered as in the answer
    const claims = screen.getAllByTestId("agent-claim");
    expect(claims).toHaveLength(1);
    expect(claims[0].getAttribute("value")).toBe("2");
    expect(run.textContent).toContain("Der Kommentar nennt keine Übergangsfrist für die Senkung.");
  });

  it("names the statement beside each withheld and unconfirmed one", async () => {
    await answer(MOCK.marks);
    const held = within(screen.getByTestId("agent-withheld")).getAllByRole("listitem");
    expect(held.map((h) => h.querySelector("[data-testid=agent-statement-number]")?.textContent)).toEqual([
      "Aussage 1",
      "Aussage 3",
      "Aussage 4",
    ]);
    expect(held[2].textContent).toContain("Grund: Quellenprüfung: Passage 2026-07-01/p4/s2.4/1 widerspricht der Aussage (luna 0.93).");
    const open = within(screen.getByTestId("agent-unconfirmed")).getAllByRole("listitem");
    expect(open[0].querySelector("[data-testid=agent-statement-number]")?.textContent).toBe("Aussage 5");
    expect(open[0].querySelector("[data-testid=agent-statement-number]")?.closest(".ai-content")).toBeNull();
  });

  it("marks a shown statement as not read by the source check when the check did not run", async () => {
    await answer(DATES.comparison);
    expect(texts("agent-mark")).toEqual([
      "Aussage 1: zurückgehalten",
      "Aussage 2: nicht von der Quellenprüfung gelesen",
      "Aussage 3: zurückgehalten",
    ]);
    expect(texts("agent-mark-meaning")).toEqual([MEANING.withheld, MEANING.unchecked]);
  });

  it("never explains a statement withheld as uncheckable as contradicted (live run ca-20261214T232005Z-4275a8a6)", async () => {
    const uncheckable = {
      ...MOCK.answered,
      verification: {
        ...MOCK.answered.verification,
        status: "contradicted",
        withheld: [
          {
            where: "missing_evidence", index: 0, text: "x", positions: [], kind: "uncheckable",
            reason: "Die Aussage lässt offen, zu welcher Position der Taxpunkt-Schritt gehört; er ist nicht geprüft.",
          },
        ],
      },
    };
    await answer(uncheckable);
    expect(texts("agent-mark")).toEqual(["Aussage 1: bestätigt", "Fehlende Evidenz 1: zurückgehalten"]);
    const withheld = texts("agent-mark-meaning").find((m) => m.startsWith("zurückgehalten"));
    expect(withheld).toBe(MEANING.withheld);
    expect(withheld).toContain("der Brief sie nicht prüfen kann");
  });

  it("marks nothing as confirmed when every judge failed", async () => {
    const failed = {
      ...MOCK.answered,
      verification: {
        ...MOCK.answered.verification,
        unconfirmed: [
          { where: "claims", index: 0, text: "x", positions: [], kind: "not_confirmed", cause: "call_failed", reason: "r" },
          { where: "missing_evidence", index: 0, text: "y", positions: [], kind: "not_confirmed", cause: "call_failed", reason: "r" },
        ],
        source_check: { ...MOCK.answered.verification.source_check, status: "failed", statements: undefined },
      },
    };
    await answer(failed);
    expect(texts("agent-mark")).toEqual(["Aussage 1: nicht bestätigt", "Fehlende Evidenz 1: nicht bestätigt"]);
  });
});

describe("a mock run", () => {
  it("is labelled as mock, never as generated now or as checked now", async () => {
    const run = await answer({ ...MOCK.marks, mock: true });
    expect(screen.getByTestId("agent-origin").textContent).toBe("Mock-Antwort (Testdaten, nicht erzeugt)");
    expect(screen.getByTestId("agent-checks-ran").textContent).toBe(
      "Mock-Antwort aus den Testdaten: kein Modell und keine Prüfung lief; die Markierungen sind die der Testdaten.",
    );
    expect(run.textContent).not.toContain("neu erzeugt");
  });
});
