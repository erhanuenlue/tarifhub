import { readFileSync } from "node:fs";
import path from "node:path";

import { render, screen, within } from "@testing-library/react";
import { vi } from "vitest";

import { AgentPanel } from "@/components/analyst/AgentPanel";
import { StoredRunPage, StoredRunView } from "@/components/analyst/StoredRunView";
import { CHECK_HEADING, CHECK_SCOPE, DIFFERENCE_HEADING, FOUND_LABEL, LIST_NOTE } from "@/lib/evidence";
import {
  APPROVALS_LINE,
  finalView,
  LATER_LINE,
  parseStoredList,
  parseStoredRun,
  RUN_UNREADABLE,
  STORED_NOTICE,
  type StoredComparisonRun,
  type StoredProductRun,
  storedHref,
} from "@/lib/stored-runs";

const at = vi.hoisted(() => ({ cell: "P04" }));
vi.mock("next/navigation", () => ({ useParams: () => ({ cell: at.cell }), usePathname: () => "/change-analyst/gespeichert/" + at.cell }));

/**
 * The stored runs in the console: the API's own responses (tests/fixtures/stored-runs, written by
 * tools/commentary_rag/stored_runs.py fixture and held to the API by test_stored_runs.py) read by
 * lib/stored-runs.ts and drawn by StoredRunView. A stored answer is never accepted as a live one, a
 * stored product answer shows neither the state of a check nor a computed difference of the wording,
 * and the fixed lines say why; a stored comparison run is the agent's panel with its label
 * GESPEICHERT and no button, and it sends no request.
 */
const fixture = (name: string) =>
  JSON.parse(readFileSync(path.join(process.cwd(), "tests", "fixtures", "stored-runs", name + ".json"), "utf8"));
const LIST = fixture("list");
const P04 = fixture("P04");
const P05 = fixture("P05");
const V01 = fixture("V01");
const MANIFEST = JSON.parse(
  readFileSync(path.join(process.cwd(), "..", "..", "docs", "evidence", "2026-12-20-agent-live", "manifest.json"), "utf8"),
);

const product = (raw: unknown) => {
  const run = parseStoredRun(raw);
  if (!run || run.path !== "produkt" || run.served === null) throw new Error("not a shown product run");
  return run as StoredProductRun;
};
const comparison = (raw: unknown) => {
  const run = parseStoredRun(raw);
  if (!run || run.path !== "vergleich" || run.served === null) throw new Error("not a shown comparison run");
  return run as StoredComparisonRun;
};

describe("the list of stored runs", () => {
  it("holds the twelve cells of the manifest, each with its route, model, date and state", () => {
    const list = parseStoredList(LIST);
    expect(list).not.toBeNull();
    const cells = MANIFEST.cells as { id: string; route: "claude" | "local"; path: string }[];
    expect(list!.runs.map((r) => r.cell)).toEqual(cells.map((c) => c.id));
    for (const [i, row] of list!.runs.entries()) {
      expect(row.route).toBe(cells[i].route);
      expect(row.model).toBe(MANIFEST.routes[cells[i].route].model);
      expect([row.origin, row.state, row.date]).toEqual(["GESPEICHERT", "shown", "2026-12-20"]);
    }
  });

  it("opens a product run under the product page and a comparison run under the comparison page", () => {
    expect(storedHref({ cell: "P04", path: "produkt" })).toBe("/change-analyst/gespeichert/P04");
    expect(storedHref({ cell: "V01", path: "vergleich" })).toBe("/change-analyst/vergleichsarm/gespeichert/V01");
  });
});

describe("a stored run is never taken for a live one", () => {
  it("reads the API's stored runs", () => {
    expect(product(P04).run_id).toBe(P04.run_id);
    expect(product(P05).served.agent).toBeNull();
    expect(comparison(V01).served.run.replay).toBe(true);
  });

  it.each([
    ["the answer", (r: typeof P04) => (r.served.answer.mode = "LIVE")],
    ["the agent's nested answer", (r: typeof P04) => (r.served.agent.answer.mode = "LIVE")],
    ["the order's nested answer", (r: typeof P04) => (r.served.order.answer.mode = "LIVE")],
    ["a mock answer", (r: typeof P04) => (r.served.answer.mode = "Mock")],
  ])("refuses a product run in which %s does not say Wiedergabe", (_name, change) => {
    const run = structuredClone(P04);
    change(run);
    expect(parseStoredRun(run)).toBeNull();
  });

  it("refuses a product run whose answer has today's shape", () => {
    const run = structuredClone(P05);
    run.served.answer.positions[0].check = null;
    expect(parseStoredRun(run)).toBeNull();
  });

  it.each([
    ["without replay", (r: typeof V01) => delete r.served.run.replay],
    ["marked as the mock's test data", (r: typeof V01) => (r.served.run.mock = true)],
    ["of another model", (r: typeof V01) => (r.served.run.provider.model = "other")],
  ])("refuses a comparison run %s", (_name, change) => {
    const run = structuredClone(V01);
    change(run);
    expect(parseStoredRun(run)).toBeNull();
  });

  it("shows a withheld or changed run as its state, without a body", () => {
    expect(parseStoredRun({ ...P04, state: "withheld", served: null })?.served).toBeNull();
    expect(parseStoredRun({ ...P04, state: "changed", served: P04.served })).toBeNull();
  });
});

describe("a page asks only for the runs that open under it", () => {
  afterEach(() => vi.restoreAllMocks());
  const respond = (body: unknown) =>
    vi.spyOn(globalThis, "fetch").mockImplementation(async () => new Response(JSON.stringify(body), { headers: { "content-type": "application/json" } }));

  it.each([
    ["the product page", "produkt", "V01", V01],
    ["the comparison page", "vergleich", "P04", P04],
    ["the product page", "produkt", "V1", V01],
  ] as const)("%s (%s) sends no request for %s and says it is not shown", async (_page, path, cell, body) => {
    at.cell = cell;
    const fetch = respond(body);
    render(<StoredRunPage path={path} />);
    expect(await screen.findByTestId("stored-failure")).toHaveTextContent(RUN_UNREADABLE);
    expect(fetch).not.toHaveBeenCalled();
    expect(screen.queryByTestId("stored-run")).toBeNull();
  });

  it.each([
    ["produkt", "P04", P04],
    ["vergleich", "V01", V01],
  ] as const)("%s asks once for %s and opens it", async (path, cell, body) => {
    at.cell = cell;
    const fetch = respond(body);
    render(<StoredRunPage path={path} />);
    expect(await screen.findByTestId("stored-run")).toHaveAttribute("data-path", path);
    expect(fetch.mock.calls.map(([url]) => url)).toEqual(["/api/analyst/stored-runs/" + cell]);
  });
});

describe("a stored product run", () => {
  it("ends where the product page ended: the order's revision 3", () => {
    const view = finalView(product(P04).served);
    expect(view.answer.revision).toBe(3);
    expect(view.order?.status).toBe("ordered");
    expect(finalView(product(P05).served).order?.status).toBe("nothing_to_order");
  });

  it("carries the label GESPEICHERT with route, model, date and ID, and the fixed lines", () => {
    render(<StoredRunView run={product(P04)} />);
    const label = screen.getByTestId("stored-label");
    expect(label).toHaveAttribute("data-origin", "GESPEICHERT");
    expect(within(label).getByTestId("stored-origin")).toHaveTextContent("GESPEICHERT");
    expect(within(label).getByTestId("stored-route")).toHaveTextContent("Claude API");
    expect(within(label).getByTestId("stored-model")).toHaveTextContent("claude-opus-5-5");
    expect(within(label).getByTestId("stored-date")).toHaveTextContent("20. Dezember 2026");
    expect(within(label).getByTestId("stored-id")).toHaveTextContent(P04.run_id);
    expect(screen.getByTestId("stored-notice")).toHaveTextContent(STORED_NOTICE);
    expect(screen.getByTestId("stored-later")).toHaveTextContent(LATER_LINE);
    expect(screen.getByTestId("stored-approvals")).toHaveTextContent(APPROVALS_LINE); // pair A: Z05 approved since
    expect(screen.queryByText("LIVE")).toBeNull();
  });

  it.each([
    ["P04", P04, "Produktseite, Belegantwort, Agent, Paar A (4700.00 und 1368.00)"],
    ["P05", P05, "Produktseite, Belegantwort, Einfache Suche, Paar B (1012.00 und 1745.00)"],
  ])("%s names its page, way and pair at the head", (_cell, raw, where) => {
    render(<StoredRunView run={product(raw)} />);
    expect(screen.getByTestId("stored-where").textContent).toBe(where);
  });

  it.each([["P04", P04], ["P05", P05]])("%s shows no state of a check and no difference of the wording", (_cell, raw) => {
    render(<StoredRunView run={product(raw)} />);
    const answer = screen.getByTestId("evidence-answer");
    expect(answer).toHaveAttribute("data-revision", "3");
    expect(within(answer).getByTestId("answer-mode")).toHaveTextContent("Wiedergabe");
    expect(answer.querySelector('[data-kind="check"]')).toBeNull();
    expect(answer.querySelector('[data-testid="text-difference"]')).toBeNull();
    expect(answer.querySelector('[data-testid="notice-check"]')).toBeNull();
    expect(answer.textContent).not.toContain(CHECK_HEADING);
    expect(answer.querySelector('[data-testid="history"], [data-testid="closed-role"]')).toBeNull(); // nothing of it was closed that day
    // the line beside it names that block by its heading of today
    expect(screen.getByTestId("stored-later").textContent).toBe(
      "«Stand des Freigabebogens» und «Unterschied im Wortlaut» kamen erst nach diesem Lauf dazu; seine Antwort enthält sie nicht.",
    );
    expect(answer.textContent).not.toContain(DIFFERENCE_HEADING);
  });

  it.each([["P04", P04], ["P05", P05]])("%s shows neither of the fixed lines that came later, and that day's label of the search", (_cell, raw) => {
    render(<StoredRunView run={product(raw)} />);
    const answer = screen.getByTestId("evidence-answer");
    const quotes = within(answer).getAllByTestId("commentary-text").map((q) => q.textContent ?? "");
    if (raw === P04) expect(quotes.filter((q) => q.includes("•"))).toHaveLength(2); // T15, under 1368.00 and the pair
    expect(within(answer).queryAllByTestId("list-note")).toHaveLength(0);
    expect(within(answer).queryAllByTestId("check-scope")).toHaveLength(0);
    for (const line of [LIST_NOTE, CHECK_SCOPE, FOUND_LABEL]) expect(answer.textContent).not.toContain(line);
    for (const found of within(answer).getAllByTestId("commentary-found")) {
      expect(found.textContent).toMatch(/^Von der Suche gefunden: (alle Teile|einzelne Teile|kein Teil|nicht ermittelt)$/);
    }
  });

  it("P04 shows each neighbouring sentence whole, as that day: the line that points above came later", () => {
    render(<StoredRunView run={product(P04)} />);
    const { answer } = finalView(product(P04).served);
    const blocks = [...answer.positions.map((b) => b.elements), answer.pair?.elements ?? []];
    const bridges = blocks.flatMap((elements) => elements.flatMap((e) => (e.kind === "commentary" ? e.bridges : [])));
    const shown = screen.getAllByTestId("bridge").map((b) => within(b).queryByTestId("bridge-text")?.textContent ?? null);
    expect(shown).toEqual(bridges.map((b) => b.text));
    // two of them are the neighbours of a card whose sentence stands above it in the same block
    const repeated = blocks.flatMap((elements) =>
      elements.flatMap((e, i) =>
        e.kind === "commentary" ? e.bridges.filter((b) => elements.slice(0, i).some((x) => x.kind === "commentary" && x.text === b.text)) : [],
      ),
    );
    expect(repeated).toHaveLength(2);
    expect(screen.getByTestId("evidence-answer").textContent).not.toContain("steht weiter oben");
  });

  it("pair B's text cards stand with both wordings, without the computed difference, and its approvals changed since", () => {
    render(<StoredRunView run={product(P05)} />);
    const texts = screen.getByTestId("evidence-answer").querySelectorAll('[data-kind="text"]');
    expect(texts.length).toBeGreaterThan(0);
    for (const card of texts) {
      expect(within(card as HTMLElement).getByTestId("text-from").textContent).toContain("01.02.2022");
      expect(within(card as HTMLElement).getByTestId("text-to").textContent).toContain("01.02.2026");
    }
    // since 24 December its sentence is approved as a description, here it stands under the heading of its day
    expect(screen.getByTestId("stored-approvals").textContent).toBe(APPROVALS_LINE);
    expect(screen.getByTestId("evidence-answer").textContent).toContain("Grund der Änderung");
    expect(screen.getByTestId("stored-later")).toBeInTheDocument();
  });

  it("an agent run shows its stored search facts and its order, with today's fixed sentences", () => {
    render(<StoredRunView run={product(P04)} />);
    const facts = screen.getByTestId("agent-facts");
    expect(facts).toHaveAttribute("data-run-id", P04.served.agent.run_id);
    expect(within(facts).getByTestId("agent-model")).toHaveTextContent("claude-opus-5-5");
    expect(facts.closest(".ai-content")).not.toBeNull();
    expect(facts.textContent).toContain("Hier arbeitet ein Sprachmodell (KI). Es entscheidet, ob und mit welchen Suchwörtern");
    expect(facts.textContent).not.toContain("Das Modell entscheidet nur, ob im Kommentar nachgesucht wird");
    expect(screen.queryByTestId("mock-values")).toBeNull(); // a real run: its time and cost are those of the day
    expect(screen.getByTestId("model-part").textContent).toContain("Danach entscheidet ein Sprachmodell");
    expect(screen.getByTestId("order-facts")).toHaveAttribute("data-status", "ordered");
  });
});

/** V02 to V04 as the API serves them: the row of the list, the pinned response and briefs of the
 * evidence folder, and the one key the API adds (stored_runs.py). */
const RUNS = path.join(process.cwd(), "..", "..", "docs", "evidence", "2026-12-20-agent-live", "stored");
const pinned = (name: string) => JSON.parse(readFileSync(path.join(RUNS, name + ".json"), "utf8"));
const storedComparison = (cell: string) => {
  const row = LIST.runs.find((r: { cell: string }) => r.cell === cell);
  const briefs = row.positions.map((code: string) => pinned("briefs/" + code));
  return comparison({ schema: "stored-run/1", ...row, served: { run: { ...pinned("runs/" + cell), replay: true }, briefs } });
};

describe("the searches of a stored comparison run", () => {
  // word for word what the page showed on 20 December 2026
  it.each([
    ["V01", 0],
    ["V02", 1],
    ["V03", 0],
    ["V04", 0],
  ])("%s keeps the sentence and the numbers of its day", (cell, asked) => {
    render(<StoredRunView run={storedComparison(cell)} />);
    const panel = screen.getByTestId("agent-panel");
    expect(panel.textContent).toContain("sucht der Dienst nach (höchstens zwei Suchen insgesamt). Werte entscheidet er nie.");
    expect(panel.textContent).not.toContain("je Versuch");
    expect(screen.getByTestId("agent-searches").textContent).toBe(`Suchen: Modell ${asked}, Dienst 0 von 2`);
    expect(panel.textContent).toContain(`Suchen des Modells: ${asked}Gesucht in:`);
    expect(panel.textContent).toContain("; höchstens 2 Suchen; Ende des Laufs: ");
    expect(screen.queryByTestId("agent-attempt-searches")).toBeNull();
  });
});

const POINTER = " Wo die amtlichen Belege enden, steht in der Karte der Position unter «Offene Punkte».";

describe("the open points beside a stored comparison run (A-07)", () => {
  it("V02 shows the open points of both briefs, each under its position, and the note that names them", () => {
    render(<StoredRunView run={storedComparison("V02")} />);
    for (const [code, count] of [["4700.00", 4], ["1368.00", 1]] as const) {
      const card = within(screen.getByRole("article", { name: "Position " + code }));
      expect(card.getByRole("heading", { name: /^Offene Punkte/ })).toBeInTheDocument();
      const points = card.getAllByRole("listitem").map((li) => li.textContent);
      expect(points).toHaveLength(count);
      expect(points).toEqual(pinned("briefs/" + code).item.open_points);
    }
    expect(screen.getByTestId("agent-missing-evidence").textContent).toBe(
      "2 Hinweise des Modells auf fehlende Belege wurden nicht übernommen." + POINTER,
    );
  });

  it.each([
    ["V03", 5],
    ["V04", 4],
  ])("%s, whose briefs have no open point, shows the count alone and no such section", (cell, count) => {
    render(<StoredRunView run={storedComparison(cell)} />);
    expect(screen.getByTestId("agent-missing-evidence").textContent).toBe(
      count + " Hinweise des Modells auf fehlende Belege wurden nicht übernommen.",
    );
    expect(screen.queryByTestId("open-points")).toBeNull();
    expect(screen.queryByText(/Offene Punkte/)).toBeNull();
  });
});

describe("who wrote the answer of a stored run", () => {
  it.each([
    ["P04", P04, true],
    ["P05", P05, false],
  ])("%s: code, and only the run of «Agent» names the model that decided about the search", (_cell, raw, agent) => {
    render(<StoredRunView run={product(raw)} />);
    const lines = screen.getByTestId("who-writes");
    expect(lines.textContent).toContain("Diese Antwort baut Code, kein Sprachmodell (KI), aus amtlichen Werten und Sätzen des BAG.");
    expect(within(lines).queryAllByTestId("model-part")).toHaveLength(agent ? 1 : 0);
    expect(within(lines).queryAllByRole("link", { name: "Zum Suchentscheid" })).toHaveLength(agent ? 1 : 0);
    expect(screen.getByTestId("evidence-answer").contains(lines)).toBe(false);
  });

  it.each(["V01", "V02", "V03", "V04"])("%s: a model, said above everything the run shows", (cell) => {
    render(<StoredRunView run={storedComparison(cell)} />);
    const line = screen.getByTestId("who-writes");
    expect(line.textContent).toBe(
      "Diese Antwort hat ein Sprachmodell (KI) geschrieben. Auch eine bestätigte Aussage kann falsch oder unvollständig belegt sein.",
    );
    expect(screen.getByTestId("stored-head").contains(line)).toBe(true);
    expect(document.body.textContent).not.toContain("baut Code");
  });
});

describe("a stored comparison run", () => {
  it("V02: the model's answer stands before «Offene Punkte», and before what the run was and cost", () => {
    render(<StoredRunView run={storedComparison("V02")} />);
    const inOrder = [
      screen.getByTestId("run-label"),
      screen.getAllByTestId("agent-claim")[0],
      screen.getByTestId("agent-run-id"),
      screen.getByTestId("agent-attempts"),
      screen.getByTestId("agent-tools"),
      screen.getByRole("article", { name: "Position 4700.00" }),
      screen.getByRole("article", { name: "Position 1368.00" }),
    ];
    for (const [i, element] of inOrder.slice(1).entries()) {
      expect(inOrder[i].compareDocumentPosition(element) & Node.DOCUMENT_POSITION_FOLLOWING, String(i)).toBeTruthy();
    }
    for (const id of ["agent-run-id", "agent-origin", "agent-provider", "agent-cost", "agent-searches"]) {
      expect(screen.getByTestId(id).closest("details"), id).toBeNull();
    }
  });

  it("is the agent's panel with the label GESPEICHERT, the replay chip, no button and no request", () => {
    const fetch = vi.spyOn(globalThis, "fetch");
    render(<StoredRunView run={comparison(V01)} />);
    const panel = screen.getByTestId("agent-panel");
    expect(within(panel).getByTestId("run-label")).toHaveAttribute("data-origin", "GESPEICHERT");
    expect(within(panel).getByTestId("run-origin")).toHaveTextContent("GESPEICHERT");
    expect(within(panel).getByTestId("run-label-id")).toHaveTextContent(V01.run_id);
    expect(within(panel).getByTestId("agent-origin")).toHaveTextContent("gespeicherte Antwort (Wiedergabe)");
    expect(within(panel).getByTestId("agent-checks-ran").textContent).toMatch(/aufgezeichnet|gespeichert/);
    expect(within(panel).queryByTestId("agent-start")).toBeNull();
    expect(within(panel).getAllByTestId("agent-claim")).toHaveLength(V01.served.run.verification.released);
    for (const claim of within(panel).getAllByTestId("agent-claim")) expect(claim.closest(".ai-content")).not.toBeNull();
    expect(screen.queryByTestId("stored-later")).toBeNull();
    // the comparison page has one way, named once
    expect(screen.getByTestId("stored-where").textContent).toBe("Vergleichsweg, Modell schreibt, Paar A (4700.00 und 1368.00)");
    expect(fetch).not.toHaveBeenCalled();
    fetch.mockRestore();
  });

  it("the live panel keeps its button and starts no run by itself", () => {
    const fetch = vi.spyOn(globalThis, "fetch");
    const { briefs } = comparison(V01).served;
    render(
      <AgentPanel
        positions={briefs.map((b) => b.code)}
        from="2026-01-01"
        to="2026-07-01"
        recorded={0}
        items={briefs.map((b) => b.item)}
        anchors={briefs.flatMap((b) => b.anchors)}
        onOpen={() => undefined}
      />,
    );
    expect(screen.getByTestId("agent-start")).toBeInTheDocument();
    expect(screen.queryByTestId("agent-run")).toBeNull();
    expect(fetch).not.toHaveBeenCalled();
    fetch.mockRestore();
  });
});
