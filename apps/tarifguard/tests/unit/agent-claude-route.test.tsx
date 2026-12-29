import { cleanup, screen, within } from "@testing-library/react";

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
    // an attempt refused before it is sent is listed too, and no book holds it
    expect(texts("agent-attempts")[0]).toContain("Versuche auf der Claude-Route (verbucht ist jeder gesendete):");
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

  it("says why the books refused an attempt, in the words of the product page", async () => {
    const refused = (detail: string) => ({ effort: "low", outcome: "refused", detail, cost_usd: 0, searches: 0 });
    await answer({ ...MOCK.low_retry, attempts: ["admission_budget", "budget", "budget_changed", "ledger_damaged", "books_unreadable", "locked", "already_run"].map(refused) });
    expect(texts("agent-attempt")).toEqual([
      "Versuch 1: Effort low · Kostengrenze erreicht: kein weiterer Modellaufruf · USD 0.0000",
      "Versuch 2: Effort low · Kostengrenze erreicht: kein weiterer Modellaufruf · USD 0.0000",
      "Versuch 3: Effort low · Kostengrenze geändert, die Kostenbücher gelten noch für die alte: kein weiterer Modellaufruf · USD 0.0000",
      "Versuch 4: Effort low · Kostenbücher nicht lesbar: kein weiterer Modellaufruf · USD 0.0000",
      "Versuch 5: Effort low · Kostenbücher nicht lesbar: kein weiterer Modellaufruf · USD 0.0000",
      "Versuch 6: Effort low · Kostenbücher nicht beschreibbar: kein weiterer Modellaufruf · USD 0.0000",
      "Versuch 7: Effort low · Lauf schon verbucht: kein weiterer Modellaufruf · USD 0.0000",
    ]);
  });

  it("says that the books could not be written, and so does the end of the run beside its searches", async () => {
    const stopped = (detail: string) => ({ effort: "high", outcome: "persistence_error", detail, cost_usd: 0, searches: 0 });
    const search = { source: "passage_index", revision: 1, database: "postgresql" };
    const run = { ...MOCK.low_retry, evidence: { ...MOCK.low_retry.evidence, search } };
    await answer({ ...run, outcome: "refused", detail: "admission_budget", answer: null, attempts: ["books_not_saved", "reservation_not_saved", "release_not_saved", "settlement_not_saved", "response_not_saved"].map(stopped) });
    const says = "Kostenbücher nicht beschreibbar: kein weiterer Modellaufruf";
    expect(texts("agent-attempt")).toEqual([
      ...[1, 2, 3, 4].map((n) => `Versuch ${n}: Effort high · ${says} · USD 0.0000`), "Versuch 5: Effort high · Lauf nicht aufgezeichnet: kein weiterer Modellaufruf · USD 0.0000",
    ]);
    expect(screen.getByTestId("agent-search-source").textContent).toContain("Ende des Laufs: Kostengrenze erreicht: kein weiterer Modellaufruf");
    cleanup();
    await answer(run);
    expect(screen.getByTestId("agent-search-source").textContent).toMatch(/Ende des Laufs: Antwort erhalten$/);
    cleanup();
    await answer({ ...run, outcome: "persistence_error", detail: "request_not_saved", answer: null });
    expect(screen.getByTestId("agent-outcome").textContent).toBe(
      "Keine angenommene Antwort: Lauf nicht aufgezeichnet: kein weiterer Modellaufruf. Der Lauf ist nicht vollständig verbucht und aufgezeichnet.",
    );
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

/** The searches as the page shows them: the chip, the heading, where and how many, the words. */
function searchesShown() {
  const tools = screen.getByTestId("agent-tools");
  return {
    chip: screen.getByTestId("agent-searches").textContent,
    heading: [...tools.querySelectorAll("p.font-medium")].map((p) => p.textContent ?? "").find((t) => t.startsWith("Suchen des Modells")),
    limit: /höchstens [^;]+/.exec(within(tools).getByTestId("agent-search-source").textContent ?? "")?.[0],
    attempts: within(tools)
      .queryAllByTestId("agent-attempt-searches")
      .map((a) => [within(a).getByTestId("agent-attempt-heading").textContent, [...a.querySelectorAll(".ai-content")].map((s) => /"query":"([^"]+)"/.exec(s.textContent ?? "")?.[1])]),
  };
}

type Run = typeof MOCK.both_searched;
/** The mock run with other searches: how many each attempt asked for, beside the service's own. */
function searching([first, second]: [number, number], service = 0): Run {
  const run: Run = structuredClone(MOCK.both_searched);
  const ask = (attempt: number, n: number) => ({ attempt, record: {}, arguments: { query: `Suche ${attempt}.${n}` } });
  run.searches = [
    ...Array.from({ length: first }, (_, i) => ask(1, i + 1)),
    ...Array.from({ length: second }, (_, i) => ask(2, i + 1)),
  ];
  run.attempts[0].searches = first;
  run.attempts[1].searches = second;
  run.evidence.agent_search_rounds = 2 - service;
  run.evidence.searches = { budget: 2, service, model: first + second, left: 2 - service - second, attempts: 2 };
  return run;
}

describe("the searches of a run with several attempts", () => {
  it("shows every attempt's searches, the lost one's too, with the limit per attempt", async () => {
    await answer(MOCK.both_searched);
    expect(searchesShown()).toEqual({
      chip: "Suchen: Modell 3 in 2 Versuchen, Dienst 0, höchstens 2 je Versuch",
      heading: "Suchen des Modells: 3 in 2 Versuchen",
      limit: "höchstens 2 Suchen des Modells je Versuch",
      attempts: [
        ["Versuch 1 (Effort high): 2 Suchen", ["4700.00 Auftragstaxe Senkung", "Neugeborenen-Screening Vergütung"]],
        ["Versuch 2 (Effort low): 1 Suche", ["4700.00 Inkrafttreten"]],
      ],
    });
    expect(screen.getByTestId("agent-panel").textContent).toContain("(höchstens zwei Suchen je Versuch)");
    // what a search found stands under the last attempt: the lost one's passages were not given on
    const [lost, last] = screen.getAllByTestId("agent-attempt-searches");
    expect(lost.textContent).not.toContain("gefunden");
    expect(last.textContent).toContain("gefunden: 2026-07-01/p5/s2.4/3 (S. 5)");
    expect(screen.getByTestId("agent-tools").textContent).not.toContain("2026-07-01/p9/s4.1/2");
  });

  it.each([
    [[1, 0], 0, ["1 Suche", "keine Suche"], "höchstens 2 Suchen des Modells je Versuch"],
    [[1, 1], 0, ["1 Suche", "1 Suche"], "höchstens 2 Suchen des Modells je Versuch"],
    [[2, 2], 0, ["2 Suchen", "2 Suchen"], "höchstens 2 Suchen des Modells je Versuch"],
    [[1, 1], 1, ["1 Suche", "1 Suche"], "höchstens 1 Suche des Modells je Versuch"],
  ] as [[number, number], number, string[], string][])("counts %j beside %i of the service once, each under its attempt", async (asked, service, counts, limit) => {
    await answer(searching(asked, service));
    const shown = searchesShown();
    const total = asked[0] + asked[1];
    expect(shown.chip).toBe(`Suchen: Modell ${total} in 2 Versuchen, Dienst ${service}, höchstens 2 je Versuch`);
    expect(shown.heading).toBe(`Suchen des Modells: ${total} in 2 Versuchen`);
    expect(shown.limit).toBe(limit);
    expect(shown.attempts).toEqual([
      [`Versuch 1 (Effort high): ${counts[0]}`, ["Suche 1.1", "Suche 1.2"].slice(0, asked[0])],
      [`Versuch 2 (Effort low): ${counts[1]}`, ["Suche 2.1", "Suche 2.2"].slice(0, asked[1])],
    ]);
  });

  it("names an attempt that asked for none where no attempt searched", async () => {
    await answer(MOCK.notice);
    expect(searchesShown().chip).toBe("Suchen: Modell 0 in 2 Versuchen, Dienst 0, höchstens 2 je Versuch");
    expect(texts("agent-attempt-heading")).toEqual(["Versuch 1 (Effort high): keine Suche", "Versuch 2 (Effort low): keine Suche"]);
  });

  it.each([
    ["counted per attempt", 1],
    ["recorded before the count", undefined],
  ])("keeps the texts of a run with one attempt, %s", async (_name, attempts) => {
    const run: Run = searching([1, 0]);
    run.attempts = [{ ...run.attempts[1], effort: "high" }];
    run.evidence.searches = { budget: 2, service: 0, model: 1, left: 1, ...(attempts ? { attempts } : {}) };
    await answer(run);
    expect(searchesShown()).toEqual({
      chip: "Suchen: Modell 1, Dienst 0 von 2",
      heading: "Suchen des Modells: 1",
      limit: "höchstens 2 Suchen",
      attempts: [],
    });
    expect(screen.getByTestId("agent-tools").textContent).toContain('{"query":"Suche 1.1"}');
    expect(screen.getByTestId("agent-tools").textContent).toContain("gefunden: 2026-07-01/p5/s2.4/3 (S. 5)");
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
