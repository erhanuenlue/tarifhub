import { readdirSync, readFileSync } from "node:fs";
import path from "node:path";

import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";

import ChangeAnalystPage from "@/app/change-analyst/alle-aenderungen/page";
import { AgentSearchView } from "@/components/analyst/AgentSearchView";
import { AGENT_NOT_EVALUATED, AGENT_UNREADABLE, type AgentFacts, OUTCOMES, parseAgentFacts, usd } from "@/lib/agent-search";

import { evidenceFixtures, type RecordedAnswer } from "../evidence-expect";

/**
 * The search way "Agent" in the console: the strict schema of lib/agent-search.ts accepts the facts
 * the API reports and refuses every place a model's words could ride in (an extra field, a status
 * or outcome text, a passage, model or approval ID with a sentence in it); the view shows the facts
 * on the labelled AI surface; the product page runs the simple search by default and asks the
 * agent only when the reader chose it, and shows a fixed notice in place of facts it cannot parse.
 */
const FIXTURES = evidenceFixtures();
const COMPARISON = "c0df10eba5501262df47c730f049c6c635e1afc8eda8bfc49eaefbd3a72c0fb6";
const FALSE = "Die Position 1368.00 kostet ab sofort 99.9 TP und gilt rückwirkend ab 1. Januar 2020.";
const clone = <T,>(value: T): T => structuredClone(value);

/** Facts of a run that searched twice, beside revision 2 of a recorded answer (literal numbers). */
function factsFor(second: RecordedAnswer, id = second.answer_id): AgentFacts {
  const simple = second.search.runs[0].ranks.map((r) => ({ rank: r.rank, passage_id: r.passage_id }));
  const approvals = [...second.positions.flatMap((b) => b.elements), ...(second.pair?.elements ?? [])].flatMap((e) =>
    e.kind === "commentary" ? [e.approval] : [],
  );
  const added = (found: "alle Teile" | "kein Teil") => [...new Set(approvals)].map((approval) => ({ approval, found }));
  return {
    schema: "agent-search/1",
    answer_id: id,
    run_id: "as-00000000000000a1",
    way: "Agent: das Modell entscheidet über die Nachsuche",
    route: "claude",
    model: "claude-opus-5-5",
    searched_again: true,
    model_searches: 1,
    model_requests: 2,
    allowed_searches: 2,
    searches: [
      { number: 0, by: "Einfache Suche", status: "ranked", status_text: "ausgeführt", ranks: simple, added: added("alle Teile") },
      {
        number: 1, by: "Modell", status: "ranked", status_text: "ausgeführt",
        ranks: [{ rank: 1, passage_id: "2026-07-01/p9/s4.1/2" }, { rank: 2, passage_id: "2026-07-01/p11/s5/fn3" }],
        added: added("kein Teil"),
      },
      { number: 2, by: "Modell", status: "refused_repeat", status_text: "abgelehnt: Suche wiederholt", ranks: [], added: added("kein Teil") },
    ],
    after: added("alle Teile"),
    steps: [
      { number: 1, model: "claude-opus-5-5", input_tokens: 2140, output_tokens: 186, cache_creation_input_tokens: 0, cache_read_input_tokens: 0, latency_ms: 4200, cost_usd: 0.01228, cost_basis: "usage", stop: "tool_use" },
      { number: 2, model: "claude-opus-5-5", input_tokens: 3010, output_tokens: 154, cache_creation_input_tokens: 0, cache_read_input_tokens: 0, latency_ms: 5100, cost_usd: 0.01512, cost_basis: "usage", stop: "tool_use" },
    ],
    outcome: "searches_used",
    outcome_text: "Alle erlaubten Suchaufträge gebraucht",
    technical: false,
    cost_usd: 0.0274,
    cost_complete: true,
    elapsed_ms: 9610,
    answer: { ...clone(second), mode: "Mock", answer_id: id },
  } as AgentFacts;
}

describe("the strict schema of the agent's facts", () => {
  const good = () => factsFor(FIXTURES["test-pair-a"][1]);

  it("accepts the facts of a run beside its answer", () => {
    expect(parseAgentFacts(good())).not.toBeNull();
  });

  it.each([
    ["an extra field at the top", (f: Record<string, unknown>) => (f.reasoning = FALSE)],
    ["the model's search words in a search", (f: AgentFacts) => ((f.searches[1] as unknown as Record<string, unknown>).query = FALSE)],
    ["a status text of its own", (f: AgentFacts) => (f.searches[1].status_text = FALSE)],
    ["an outcome text of its own", (f: AgentFacts) => (f.outcome_text = FALSE)],
    ["a sentence as a passage ID", (f: AgentFacts) => (f.searches[1].ranks[0].passage_id = FALSE)],
    ["a sentence as the model ID", (f: AgentFacts) => (f.steps[0].model = FALSE)],
    ["a sentence as an approval ID", (f: AgentFacts) => f.searches[0].added.length && (f.searches[0].added[0].approval = FALSE)],
    ["a cost basis without its cost", (f: AgentFacts) => (f.steps[0].cost_usd = null)],
    ["a technical flag the outcome does not give", (f: AgentFacts) => (f.technical = true)],
    ["a refused search counted as run", (f: AgentFacts) => (f.model_searches = 2)],
    ["a search request not counted", (f: AgentFacts) => (f.model_requests = 1)],
    ["searched again without a search that ran", (f: AgentFacts) => ((f.model_searches = 0), (f.searches[1].status = "refused_repeat"), (f.searches[1].status_text = "abgelehnt: Suche wiederholt"))],
    ["a complete cost beside a step not measured", (f: AgentFacts) => ((f.steps[1].cost_usd = null), (f.steps[1].cost_basis = "nicht messbar"), (f.cost_usd = 0.01228))],
    ["a total that is not the steps' sum", (f: AgentFacts) => (f.cost_usd = 0.0137)],
    // review recheck point 4: the total is the steps' sum to the micro-dollar, in whole micro-dollars
    ["a total one micro-dollar above the steps' sum", (f: AgentFacts) => (f.cost_usd = 0.027401)],
    ["a total half a micro-dollar above the steps' sum", (f: AgentFacts) => (f.cost_usd = 0.0274005)],
    ["a step cost finer than a micro-dollar", (f: AgentFacts) => ((f.steps[0].cost_usd = 0.0122805), (f.cost_usd = 0.0274005))],
    ["the answer of another ID", (f: AgentFacts) => (f.answer.answer_id = "ea-ffffffffffffffff")],
    ["an answer that claims a model", (f: AgentFacts) => ((f.answer as unknown as Record<string, unknown>).model = "claude-opus-5-5")],
  ])("refuses %s", (_, tamper) => {
    const facts = good();
    tamper(facts as never);
    expect(parseAgentFacts(facts)).toBeNull();
  });

  it("knows each outcome with its fixed text", () => {
    expect(Object.keys(OUTCOMES)).toHaveLength(16);
    expect(usd(0.0274)).toBe("USD 0.0274");
    expect(usd(0)).toBe("USD 0.00");
  });
});

describe("the view of the agent's facts", () => {
  it("shows the search decision on the labelled AI surface, numbers and fixed texts only", () => {
    const facts = parseAgentFacts(factsFor(FIXTURES["test-pair-a"][1]));
    if (!facts) throw new Error("the facts do not parse");
    const { container } = render(<AgentSearchView facts={facts} />);
    const surface = container.querySelector(".ai-content");
    expect(surface).not.toBeNull();
    const view = within(surface as HTMLElement);
    expect(view.getByTestId("agent-route").textContent).toBe("Claude API");
    expect(view.getByTestId("agent-model").textContent).toBe("claude-opus-5-5");
    // the model asked twice; its second request repeated the first and was refused: one search ran
    expect(view.getByTestId("agent-searched-again").textContent).toBe("ja, 1 Nachsuche ausgeführt");
    expect(view.getByTestId("agent-requests").textContent).toBe("2 von 2 erlaubten Suchaufträgen");
    expect(view.getByTestId("agent-outcome").textContent).toBe("Alle erlaubten Suchaufträge gebraucht");
    expect(view.getByTestId("agent-cost").textContent).toBe("USD 0.0274");
    expect(view.getAllByTestId("agent-search").map((s) => s.getAttribute("data-status"))).toEqual(["ranked", "ranked", "refused_repeat"]);
    expect(view.getAllByTestId("agent-search-status").map((s) => s.textContent)).toEqual(["ausgeführt", "ausgeführt", "abgelehnt: Suche wiederholt"]);
    const steps = view.getAllByTestId("agent-step");
    expect(steps.map((s) => within(s).getByTestId("step-input").textContent)).toEqual(["2140", "3010"]);
    expect(steps.map((s) => within(s).getByTestId("step-output").textContent)).toEqual(["186", "154"]);
    expect(steps.map((s) => within(s).getByTestId("step-cost").textContent)).toEqual(["USD 0.01228", "USD 0.01512"]);
    expect(steps.map((s) => within(s).getByTestId("step-latency").textContent)).toEqual(["4.2 s", "5.1 s"]);
    expect(view.getByTestId("agent-elapsed").textContent).toBe("9.6 s");
    expect(surface?.textContent).not.toMatch(/\d ms/);
    // one line per search, which says what came of it; its passages and sentences are closed
    for (const search of view.getAllByTestId("agent-search")) {
      const [part, ...more] = Array.from(search.querySelectorAll("details"));
      expect([part.open, more.length]).toEqual([false, 0]);
      expect(part.querySelector("summary")?.contains(within(search).getByTestId("agent-search-status"))).toBe(true);
      for (const id of search.querySelectorAll('[data-testid="agent-rank"], [data-testid="agent-added"], [data-testid="agent-no-ranks"]')) {
        expect(id.closest("details")).toBe(part);
        expect(id.closest("summary")).toBeNull();
      }
    }
    // the result, whether it searched again, the cost and the run are never closed
    for (const id of ["agent-outcome", "agent-searched-again", "agent-requests", "agent-cost", "agent-run-id", "agent-not-evaluated"]) {
      expect(view.getByTestId(id).closest("details"), id).toBeNull();
    }
    expect(surface?.textContent).toContain(
      "Hier arbeitet ein Sprachmodell (KI). Es entscheidet, ob und mit welchen Suchwörtern im Kommentar nachgesucht wird, auf Wunsch auch in welchen Ausgaben. Es schreibt keinen Satz dieser Seite; die Belegantwort oben steht vor seinem Entscheid fest und bleibt gleich. Alle Angaben hier hat Code gezählt.",
    );
    const measured = view.getByTestId("agent-not-evaluated");
    expect(measured.parentElement?.textContent).toBe("Was bringt die Nachsuche? " + AGENT_NOT_EVALUATED);
    expect(view.getByTestId("agent-run-id").compareDocumentPosition(measured) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it("says a run without a model is a technical failure, not a result", () => {
    const facts = factsFor(FIXTURES["test-1368.00"][1]);
    const none = {
      ...facts, route: null, model: null, searched_again: false, model_searches: 0, model_requests: 0, searches: [facts.searches[0]],
      steps: [], outcome: "not_configured", outcome_text: OUTCOMES.not_configured, technical: true, cost_usd: 0, elapsed_ms: 0,
    };
    const parsed = parseAgentFacts(none);
    if (!parsed) throw new Error("the facts do not parse");
    render(<AgentSearchView facts={parsed} />);
    expect(screen.getByTestId("agent-outcome").textContent).toBe(
      "Modell nicht eingerichtet oder nicht freigegeben (technischer Fehler, kein Ergebnis)",
    );
    expect(screen.getByTestId("agent-no-steps").textContent).toBe("Kein Modellaufruf");
    expect(screen.getByTestId("agent-searched-again").textContent).toBe("nein, 0 Nachsuchen ausgeführt");
  });

  // audit of 22 December 2026, B3: each reason a call is not admitted has its own text
  it.each([
    ["claude", "budget", "Kostengrenze erreicht: kein weiterer Modellaufruf"],
    ["claude", "books_other_limit", "Kostengrenze geändert, die Kostenbücher gelten noch für die alte: kein weiterer Modellaufruf (technischer Fehler, kein Ergebnis)"],
    ["local", "books_other_limit", "Kostengrenze geändert, die Kostenbücher gelten noch für die alte: kein weiterer Modellaufruf (technischer Fehler, kein Ergebnis)"],
    ["claude", "books_unreadable", "Kostenbücher nicht lesbar: kein weiterer Modellaufruf (technischer Fehler, kein Ergebnis)"],
    ["local", "books_unreadable", "Kostenbücher nicht lesbar: kein weiterer Modellaufruf (technischer Fehler, kein Ergebnis)"],
    ["claude", "books_unwritable", "Kostenbücher nicht beschreibbar: kein weiterer Modellaufruf (technischer Fehler, kein Ergebnis)"],
    ["local", "books_unwritable", "Kostenbücher nicht beschreibbar: kein weiterer Modellaufruf (technischer Fehler, kein Ergebnis)"],
    ["claude", "input_too_long", "Anfrage zu lang: kein weiterer Modellaufruf"],
  ] as const)("on the route %s says why no call was admitted: %s", (route, outcome, text) => {
    const facts = factsFor(FIXTURES["test-1368.00"][1]);
    const refused = {
      ...facts, route, searched_again: false, model_searches: 0, model_requests: 0, searches: [facts.searches[0]], steps: [],
      outcome, outcome_text: OUTCOMES[outcome], technical: outcome.startsWith("books_"), cost_usd: 0, elapsed_ms: 0,
    };
    expect(parseAgentFacts({ ...refused, outcome_text: OUTCOMES.finished })).toBeNull();
    expect(parseAgentFacts({ ...refused, technical: !refused.technical })).toBeNull();
    const parsed = parseAgentFacts(refused);
    if (!parsed) throw new Error("the facts do not parse");
    render(<AgentSearchView facts={parsed} />);
    expect(screen.getByTestId("agent-outcome").textContent).toBe(text);
    expect(screen.getByTestId("agent-no-steps").textContent).toBe("Kein Modellaufruf");
  });

  it("says a total cost that leaves out a step it could not measure is incomplete", () => {
    const facts = factsFor(FIXTURES["test-pair-a"][1]);
    facts.steps[1] = { ...facts.steps[1], input_tokens: null, output_tokens: null, cost_usd: null, cost_basis: "nicht messbar", stop: "none" };
    const parsed = parseAgentFacts({ ...facts, cost_usd: 0.01228, cost_complete: false });
    if (!parsed) throw new Error("the facts do not parse");
    render(<AgentSearchView facts={parsed} />);
    expect(screen.getByTestId("agent-cost").textContent).toBe("USD 0.01228 (unvollständig: 1 Schritt nicht messbar)");
    expect(screen.getAllByTestId("step-cost").map((c) => c.textContent)).toEqual(["USD 0.01228", "nicht messbar"]);
  });
});

/* ---------------------------------------------------------------------------------------------
 * The product page with the API stubbed
 * ------------------------------------------------------------------------------------------- */

type Reply = { ok: boolean; status: number; body: unknown };
interface Pending {
  url: string;
  body: unknown;
  resolve: (reply: Reply) => void;
}

function api() {
  const pending: Pending[] = [];
  const all: string[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn((url: string, init?: RequestInit) => {
      all.push(url);
      const respond = (r: Reply) => ({ ok: r.ok, status: r.status, json: async () => r.body });
      if (url === "/api/analyst/comparisons") {
        return Promise.resolve(
          respond({ ok: true, status: 200, body: [{ comparison_key: COMPARISON, from_edition: "2026-01-01", to_edition: "2026-07-01", created_at: "2026-12-19", job_id: "imp-1", summary: {}, current: true }] }),
        );
      }
      return new Promise((resolve) => pending.push({ url, body: init?.body ? JSON.parse(String(init.body)) : undefined, resolve: (r) => resolve(respond(r)) }));
    }),
  );
  return { pending, all };
}

async function next(pending: Pending[], url: RegExp): Promise<Pending> {
  await waitFor(() => expect(pending.some((p) => url.test(p.url))).toBe(true));
  return pending.splice(pending.findIndex((p) => url.test(p.url)), 1)[0];
}

async function ask(pending: Pending[], selection: string, first: RecordedAnswer, mode = "Mock") {
  fireEvent.change(screen.getByLabelText("Frage"), { target: { value: selection } });
  fireEvent.click(screen.getByTestId("ask"));
  await act(async () => (await next(pending, /evidence-answers$/)).resolve({ ok: true, status: 200, body: { ...clone(first), mode } }));
  await waitFor(() => expect(screen.getByTestId("evidence-answer").getAttribute("data-revision")).toBe("1"));
}

const CODE =
  "Diese Antwort baut Code, kein Sprachmodell (KI), aus amtlichen Werten und Sätzen des BAG. Ein Taxpunkt (TP) ist ein Franken." +
  "Warum Code? Früher schrieb ein Modell die Antwort. Von 71 Aussagen, die unsere Prüfung durchliess, waren 35 nicht voll belegt " +
  "(sechs Auswahlen von Positionen, Urteil des Autors, 19. Dezember 2026). Zur Messung";
const DECIDES_MOCK = "Danach folgt ein Suchentscheid aus Testdaten, kein LLM wird gefragt. Diese Antwort bleibt gleich.";
const MOCK_NOTE = "MOCK (Testdaten). Kein LLM-Aufruf, verrechnet wurde nichts. Zeit, Tokens und Kosten sind Beispielwerte.";
/** The same decision as the real API sends it. */
const live = (second: RecordedAnswer): AgentFacts => {
  const facts = factsFor(second);
  return { ...facts, answer: { ...facts.answer, mode: "LIVE" } };
};
const DECIDES = "Danach entscheidet ein Sprachmodell, ob und womit im Kommentar des BAG nachgesucht wird. Diese Antwort bleibt gleich.";

describe("who works, above the answer", () => {
  afterEach(() => vi.unstubAllGlobals());
  /** What the lines say; what only keeps its place is not said. */
  const said = () => {
    const lines = screen.getByTestId("who-writes").cloneNode(true) as HTMLElement;
    for (const hidden of lines.querySelectorAll(".invisible")) hidden.remove();
    return lines.textContent!.trimEnd();
  };
  const link = () => screen.getByText("Zum Suchentscheid");

  async function asked(way: "einfach" | "agent", mode = "Mock") {
    const { pending } = api();
    render(<ChangeAnalystPage />);
    await waitFor(() => expect(screen.getByTestId("ask")).toBeEnabled());
    fireEvent.click(screen.getByTestId("way-" + way));
    const [first, second] = FIXTURES["test-pair-a"];
    expect(screen.queryByTestId("who-writes")).toBeNull();
    await ask(pending, "pair-a", first, mode);
    const reply = await next(pending, way === "agent" ? /\/agent$/ : /\/search$/);
    const done = async (r: Reply) => {
      await act(async () => reply.resolve(r));
      await waitFor(() => expect(screen.getByTestId("answer-phase").getAttribute("data-phase")).toBe("done"));
    };
    return { second, done };
  }

  it("«Einfache Suche»: code alone, before and after the search, above the answer and not in it", async () => {
    const { second, done } = await asked("einfach");
    expect(said()).toBe(CODE);
    await done({ ok: true, status: 200, body: { ...clone(second), mode: "Mock" } });
    expect(said()).toBe(CODE);
    const lines = screen.getByTestId("who-writes");
    const answer = screen.getByTestId("evidence-answer");
    expect(answer.contains(lines)).toBe(false);
    expect(lines.compareDocumentPosition(answer) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(within(lines).getByRole("link", { name: "Zur Messung" }).getAttribute("href")).toBe("/change-analyst?ansicht=messung&teil=entwurf");
  });

  it("«Agent»: what the model decides while it searches, and the link once its decision stands", async () => {
    const { second, done } = await asked("agent", "LIVE");
    expect(said()).toBe(CODE + DECIDES);
    expect(link()).toHaveClass("invisible"); // it keeps its place, so that the answer below does not move when it comes
    await done({ ok: true, status: 200, body: live(second) });
    expect(said()).toBe(CODE + DECIDES + " Zum Suchentscheid");
    expect(link()).not.toHaveClass("invisible");
    const target = link().getAttribute("href");
    expect(document.querySelector(target!)).toBe(screen.getByTestId("agent-facts"));
    // a decision a model made carries no word of the mock
    expect(screen.queryByTestId("mock-values")).toBeNull();
    expect(screen.getByTestId("agent-facts").textContent).toContain("Hier arbeitet ein Sprachmodell (KI).");
  });

  it("«Agent» in the mock: test data, no model asked, time and cost only examples", async () => {
    const { second, done } = await asked("agent");
    expect(said()).toBe(CODE + DECIDES_MOCK);
    expect(link()).toHaveClass("invisible");
    await done({ ok: true, status: 200, body: factsFor(second) });
    expect(said()).toBe(CODE + DECIDES_MOCK + " Zum Suchentscheid");
    const facts = screen.getByTestId("agent-facts");
    const note = within(facts).getByTestId("mock-values");
    expect(note.textContent).toBe(MOCK_NOTE);
    // before the first value, on the same surface, and never closed
    expect(note.compareDocumentPosition(within(facts).getByTestId("agent-route")) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(note.closest("details")).toBeNull();
    expect(facts.textContent).not.toContain("Hier arbeitet");
    expect(facts.textContent).not.toContain("hat Code gezählt");
    expect(facts.textContent).toContain("Im echten Betrieb entscheidet ein LLM, ob und mit welchen Suchwörtern im Kommentar nachgesucht wird");
    // the values themselves stay
    expect(within(facts).getByTestId("agent-cost").textContent).toBe("USD 0.0274");
  });

  it("«Agent» without a decision of a model does not say that one decides", async () => {
    const { second, done } = await asked("agent", "LIVE");
    await done({ ok: true, status: 200, body: {
      ...live(second), route: null, model: null, searched_again: false, model_searches: 0, model_requests: 0,
      searches: [factsFor(second).searches[0]], steps: [], outcome: "not_configured", outcome_text: OUTCOMES.not_configured, technical: true, cost_usd: 0,
    } });
    expect(screen.getByTestId("agent-outcome")).toBeInTheDocument();
    expect(said()).toBe(CODE);
    expect(screen.getByTestId("model-part")).toHaveClass("invisible"); // its place stays
    // and the search decision says of no model that it works here
    const facts = screen.getByTestId("agent-facts");
    expect(facts.textContent).not.toContain("Hier arbeitet");
    expect(facts.textContent).toContain("Das Modell entscheidet, ob und mit welchen Suchwörtern im Kommentar nachgesucht wird");
    expect(within(facts).queryByTestId("mock-values")).toBeNull();
    expect(facts.closest(".ai-content")).not.toBeNull();
  });

  it.each(["stale-comparison", "missing-position"])("%s: said of an answer that shows something, not of one that was withheld whole", async (name) => {
    const { pending } = api();
    render(<ChangeAnalystPage />);
    await waitFor(() => expect(screen.getByTestId("ask")).toBeEnabled());
    const first = clone(FIXTURES[name][0]);
    const asked = (first.question as { positions: string[] }).positions;
    fireEvent.change(screen.getByLabelText("Frage"), { target: { value: asked.length > 1 ? "pair-a" : asked[0] } });
    fireEvent.click(screen.getByTestId("ask"));
    await act(async () => (await next(pending, /evidence-answers$/)).resolve({ ok: true, status: 200, body: { ...first, mode: "Mock" } }));
    await screen.findByTestId("evidence-answer");
    expect(screen.queryAllByTestId("who-writes")).toHaveLength(name === "stale-comparison" ? 0 : 1);
  });

  it("«Agent» whose request fails: code alone, and the reason below", async () => {
    const { done } = await asked("agent");
    await done({ ok: false, status: 503, body: null });
    expect(screen.getByTestId("search-failure")).toBeInTheDocument();
    expect(said()).toBe(CODE);
  });
});

describe("the product page's search way", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("runs the simple search by default and never asks the agent", async () => {
    const { pending, all } = api();
    render(<ChangeAnalystPage />);
    await waitFor(() => expect(screen.getByTestId("ask")).toBeEnabled());
    expect((screen.getByTestId("way-einfach") as HTMLInputElement).checked).toBe(true);
    expect((screen.getByTestId("way-agent") as HTMLInputElement).checked).toBe(false);
    const [first, second] = FIXTURES["test-pair-a"];
    await ask(pending, "pair-a", first);
    await act(async () => (await next(pending, /\/search$/)).resolve({ ok: true, status: 200, body: { ...clone(second), mode: "Mock" } }));
    await waitFor(() => expect(screen.getByTestId("evidence-answer").getAttribute("data-revision")).toBe("2"));
    expect(all.filter((u) => /\/agent/.test(u))).toEqual([]);
    expect(screen.queryByTestId("agent-facts")).toBeNull();
  });

  it("with the agent chosen asks for its decision and shows revision 2 beside the facts", async () => {
    const { pending, all } = api();
    render(<ChangeAnalystPage />);
    await waitFor(() => expect(screen.getByTestId("ask")).toBeEnabled());
    fireEvent.click(screen.getByTestId("way-agent"));
    const [first, second] = FIXTURES["test-pair-a"];
    await ask(pending, "pair-a", first);
    const agent = await next(pending, /\/agent$/);
    expect(agent.body).toEqual({});
    expect(agent.url).toBe("/api/analyst/evidence-answers/" + first.answer_id + "/agent");
    await act(async () => agent.resolve({ ok: true, status: 200, body: factsFor(second) }));
    await waitFor(() => expect(screen.getByTestId("evidence-answer").getAttribute("data-revision")).toBe("2"));
    expect(screen.getByTestId("agent-facts").closest(".ai-content")).not.toBeNull();
    expect(screen.getByTestId("agent-not-evaluated").textContent).toBe(
      "Im Test vom 21. Dezember 2026 mit sechs Fragen und fester Reihenfolge fand der Agent mit Claude in 9 von 18 Läufen und mit dem damaligen lokalen Modell Qwen3-4B in 0 von 18 Läufen für mehr Sätze alle Belege. Das neue lokale Modell Qwen3.5-9B erreichte das am 24. Dezember 2026 in 6 von 18 Läufen, mit denselben Fragen und mehr freigegebenen Sätzen. Die Belegantwort blieb in allen Läufen gleich.",
    );
    expect(screen.getByTestId("agent-searched-again").textContent).toBe("ja, 1 Nachsuche ausgeführt");
    expect(all.filter((u) => /\/search$|agent-runs/.test(u))).toEqual([]);
  });

  it("shows a fixed notice in place of facts it cannot parse, and none of their words", async () => {
    const { pending } = api();
    render(<ChangeAnalystPage />);
    await waitFor(() => expect(screen.getByTestId("ask")).toBeEnabled());
    fireEvent.click(screen.getByTestId("way-agent"));
    const [first, second] = FIXTURES["test-pair-a"];
    await ask(pending, "pair-a", first);
    const injected = factsFor(second) as unknown as Record<string, unknown>;
    injected.reasoning = FALSE;
    (injected.searches as Record<string, unknown>[])[1].status_text = FALSE;
    await act(async () => (await next(pending, /\/agent$/)).resolve({ ok: true, status: 200, body: injected }));
    expect((await screen.findByTestId("search-failure")).textContent).toBe("Suche: " + AGENT_UNREADABLE);
    expect(document.body.textContent).not.toContain("99.9");
    expect(document.body.textContent).not.toContain("rückwirkend");
    expect(screen.getByTestId("evidence-answer").getAttribute("data-revision")).toBe("1");
    expect(screen.queryByTestId("agent-facts")).toBeNull();
  });

  it("links the marked comparison page where a model writes the answer", async () => {
    api();
    render(<ChangeAnalystPage />);
    await waitFor(() => expect(screen.getByTestId("ask")).toBeEnabled());
    const link = within(screen.getByTestId("comparison-link")).getByRole("link", { name: "Modell schreibt (Vergleichsweg)" });
    expect(link.getAttribute("href")).toBe("/change-analyst/vergleichsarm");
  });
});

describe("the numbers of the fixed sentence", () => {
  type Run = { way: string; route?: string; arm?: string; stage?: string; agent: Pick<AgentFacts, "searches" | "after"> };
  const EVIDENCE = path.join(process.cwd(), "..", "..", "docs", "evidence");
  const read = (...file: string[]) => JSON.parse(readFileSync(path.join(EVIDENCE, ...file), "utf8"));
  const complete = (rows: { approval: string; found: string }[]) => rows.filter((r) => r.found === "alle Teile").length;
  /** Of the runs with the agent: those with more sentences complete after it than after search 0, and all of them. */
  const found = (runs: Run[]) => {
    const agents = runs.filter((r) => r.way === "agent");
    return [agents.filter((r) => complete(r.agent.after) > complete(r.agent.searches[0].added)).length, agents.length];
  };

  it("are what the recorded runs of 21 and 24 December give", () => {
    const answers = path.join("2026-12-21-search-ways", "answers");
    const first: Run[] = readdirSync(path.join(EVIDENCE, answers)).map((name) => read(answers, name));
    const second: Run[] = read("2026-12-24-local-model-switch", "runs-page.json").runs;
    const counts = [
      found(first.filter((r) => r.route === "claude")),
      found(first.filter((r) => r.route === "local")),
      found(second.filter((r) => r.arm === "new" && r.stage === "r3")),
    ];
    expect(counts).toEqual([[9, 18], [0, 18], [6, 18]]);
    expect([...AGENT_NOT_EVALUATED.matchAll(/(\d+) von (\d+) Läufen/g)].map((m) => [Number(m[1]), Number(m[2])])).toEqual(counts);
  });
});
