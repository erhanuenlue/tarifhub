import { screen, within } from "@testing-library/react";

import { MARK_MEANING } from "@/lib/analyst";

import { answered, fixture, texts } from "./_panel";

/**
 * Issue #175 / #179: the Claude route's attempts and notice, and one mark per statement from the
 * source check, in the agent panel. The runs are MOCK runs (tests/fixtures/analyst-claude-cases.json:
 * hand-written, no model or judge call). Expected texts are written by hand.
 */
const MOCK = fixture("analyst-claude-cases");
const DATES = fixture("analyst-dates");

afterEach(() => {
  vi.unstubAllGlobals();
});

const answer = (run: unknown) => answered(run);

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
    expect(screen.queryByTestId("agent-summary")).toBeNull();
    expect(screen.getByTestId("official-line-4700.00").textContent).toContain("21.6 → 16.6"); // the brief's, also without an answer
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
    expect(screen.queryByTestId("agent-summary")).toBeNull();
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
  it("marks the released statement on the AI surface and every other one outside it, by name and reason alone", async () => {
    const { run } = await answer(MOCK.marks);
    const claims = screen.getAllByTestId("agent-claim");
    expect(claims).toHaveLength(1);
    expect(claims[0].getAttribute("value")).toBe("2"); // numbered as in the model's answer
    expect(texts("agent-mark")).toEqual(["bestätigt (Prüfmodelle)"]);
    expect(texts("agent-refused")).toEqual([
      "Aussage 1: zurückgehalten. Die Angaben 4700.00 · 21.6 · 16.6 und 1 weitere stehen in keiner der zitierten Passagen.",
      "Aussage 3: zurückgehalten. Die Prüfung konnte die zitierten Passagen nicht der genannten Position zuordnen.",
      "Aussage 4: zurückgehalten. Mindestens ein Prüfmodell bewertet die Aussage als widersprüchlich zu den geprüften Belegen.",
      "Aussage 5: nicht bestätigt. Nicht alle Prüfmodelle haben die Aussage mit der erforderlichen Sicherheit bestätigt.",
    ]);
    expect(screen.getByTestId("agent-not-released").closest(".ai-content")).toBeNull();
    expect(texts("agent-mark-meaning").map((m) => m.split(":")[0])).toEqual(["bestätigt (Prüfmodelle)", "zurückgehalten", "nicht bestätigt"]);
    expect(run.textContent).not.toContain("im Notfall");
    expect(run.textContent).not.toContain("Übergangsfrist");
  });

  it("explains a statement held back as not checkable, never as contradicted alone (live run ca-20261214T232005Z-4275a8a6)", () => {
    expect(MARK_MEANING.withheld).toContain("oder die Prüfung konnte sie nicht eindeutig zuordnen");
  });
});

describe("a mock run", () => {
  it("is labelled as mock, never as generated now or as checked now", async () => {
    const { run } = await answer({ ...MOCK.marks, mock: true });
    expect(screen.getByTestId("agent-origin").textContent).toBe("Mock-Antwort (Testdaten, nicht erzeugt)");
    expect(screen.getByTestId("agent-checks-ran").textContent).toBe(
      "Mock-Antwort aus den Testdaten: kein Modell und keine Prüfung lief; die Markierungen sind die der Testdaten.",
    );
    expect(run.textContent).not.toContain("neu erzeugt");
  });
});
