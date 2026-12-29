import { readFileSync } from "node:fs";
import path from "node:path";

import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";

import ChangeAnalystPage from "@/app/change-analyst/alle-aenderungen/page";
import { OrderLine, OrderView } from "@/components/analyst/OrderView";
import type { EvidenceAnswer } from "@/lib/evidence";
import { ORDER_EVALUATION, ORDER_STATUS, ORDER_UNREADABLE, type OrderFacts, parseOrderFacts, sameContent } from "@/lib/evidence-order";

import { evidenceFixtures, type RecordedAnswer } from "../evidence-expect";

/**
 * The model's ordering in the console: the strict schema of lib/evidence-order.ts takes only fixed
 * texts and counts; sameContent tells a reordering from a change; the product page asks for the
 * order only when the reader chose "Modell ordnet", shows revision 3 only if it says exactly what
 * the answer on screen says, and always states the order's origin.
 */
const FIXTURES = evidenceFixtures();
const COMPARISON = "c0df10eba5501262df47c730f049c6c635e1afc8eda8bfc49eaefbd3a72c0fb6";
const FALSE = "Die Position 1368.00 kostet ab sofort 99.9 TP und gilt rückwirkend ab 1. Januar 2020.";
const clone = <T,>(value: T): T => structuredClone(value);

/** Revision 2 with each commentary card followed by a second of its role (approval and text marked). */
function doubled(r: RecordedAnswer): EvidenceAnswer {
  const answer = { ...clone(r), mode: "Mock" } as unknown as EvidenceAnswer;
  for (const block of [...answer.positions, ...(answer.pair ? [answer.pair] : [])]) {
    block.elements = block.elements.flatMap((e) => (e.kind === "commentary" ? [e, { ...e, approval: e.approval + "-zweiter", text: e.text + " (zweite Karte)" }] : [e]));
  }
  return answer;
}

/** The same answer as revision 3, each pair of cards of one role swapped. */
function swapped(answer: EvidenceAnswer): EvidenceAnswer {
  const out = clone(answer);
  out.revision = 3;
  for (const block of [...out.positions, ...(out.pair ? [out.pair] : [])]) {
    for (let i = 0; i + 1 < block.elements.length; i++) {
      const [a, b] = [block.elements[i], block.elements[i + 1]];
      if (a.kind === "commentary" && b.kind === "commentary" && a.role === b.role) {
        [block.elements[i], block.elements[i + 1]] = [b, a];
        i++;
      }
    }
  }
  return out;
}

function facts(answer: EvidenceAnswer, ordered = true): OrderFacts {
  return {
    schema: "evidence-order/1", answer_id: answer.answer_id, run_id: "eo-00000000000000b1", route: "claude",
    model: "claude-opus-5-5", origin: ordered ? "model" : "fixed",
    origin_text: ordered ? "Reihenfolge vom Modell geordnet" : "Feste Reihenfolge (Code)",
    status: ordered ? "ordered" : "not_a_permutation",
    status_text: ordered ? "Reihenfolge vom Modell, nur innerhalb gleicher Position und Rolle" : "Ergebnis keine vollständige Umordnung: feste Reihenfolge",
    technical: false, groups: 3, moved: ordered ? 3 : 0,
    steps: [{ number: 1, model: "claude-opus-5-5", input_tokens: 900, output_tokens: 60, cache_creation_input_tokens: 0, cache_read_input_tokens: 0, latency_ms: 2100, cost_usd: 0.0048, cost_basis: "usage", stop: "end_turn" }],
    cost_usd: 0.0048, cost_complete: true, elapsed_ms: 2200, content_sha256: "a".repeat(64), answer,
  };
}

describe("the order's facts and content", () => {
  const second = doubled(FIXTURES["test-pair-a"][1]);

  it("accepts the facts of an ordering and refuses free texts and an extra field", () => {
    expect(parseOrderFacts(facts(swapped(second)))).not.toBeNull();
    expect(parseOrderFacts({ ...facts(swapped(second)), status_text: FALSE })).toBeNull();
    expect(parseOrderFacts({ ...facts(swapped(second)), raw: FALSE })).toBeNull();
    expect(parseOrderFacts({ ...facts(swapped(second)), origin: "fixed", origin_text: "Feste Reihenfolge (Code)" })).toBeNull();
    // a cost said to be complete beside a step not measured, and a total that is not the step's
    const unmeasured = facts(swapped(second));
    unmeasured.steps[0] = { ...unmeasured.steps[0], cost_usd: null, cost_basis: "nicht messbar" };
    expect(parseOrderFacts({ ...unmeasured, cost_usd: 0 })).toBeNull();
    expect(parseOrderFacts({ ...unmeasured, cost_usd: 0, cost_complete: false })).not.toBeNull();
    expect(parseOrderFacts({ ...facts(swapped(second)), cost_usd: 0.0096 })).toBeNull();
  });

  // audit of 22 December 2026, B3: each reason a call is not admitted has its own text
  it.each([
    ["claude", "budget", "Kostengrenze erreicht: feste Reihenfolge"],
    ["claude", "books_other_limit", "Kostengrenze geändert, die Kostenbücher gelten noch für die alte: feste Reihenfolge (technischer Fehler, kein Ergebnis)"],
    ["local", "books_other_limit", "Kostengrenze geändert, die Kostenbücher gelten noch für die alte: feste Reihenfolge (technischer Fehler, kein Ergebnis)"],
    ["claude", "books_unreadable", "Kostenbücher nicht lesbar: feste Reihenfolge (technischer Fehler, kein Ergebnis)"],
    ["local", "books_unreadable", "Kostenbücher nicht lesbar: feste Reihenfolge (technischer Fehler, kein Ergebnis)"],
    ["claude", "books_unwritable", "Kostenbücher nicht beschreibbar: feste Reihenfolge (technischer Fehler, kein Ergebnis)"],
    ["local", "books_unwritable", "Kostenbücher nicht beschreibbar: feste Reihenfolge (technischer Fehler, kein Ergebnis)"],
    ["claude", "input_too_long", "Anfrage zu lang: feste Reihenfolge"],
  ] as const)("on the route %s says why no call was admitted: %s", (route, status, text) => {
    const refused = {
      ...facts({ ...second, revision: 3 }, false), route, status, status_text: ORDER_STATUS[status],
      technical: status.startsWith("books_"), steps: [], cost_usd: 0,
    };
    expect(parseOrderFacts({ ...refused, status_text: ORDER_STATUS.timeout })).toBeNull();
    expect(parseOrderFacts({ ...refused, technical: !refused.technical })).toBeNull();
    const parsed = parseOrderFacts(refused);
    if (!parsed) throw new Error("the facts do not parse");
    render(<OrderView facts={parsed} />);
    expect(screen.getByTestId("order-status").textContent).toBe(text);
    expect(screen.getByTestId("order-origin").textContent).toBe("Feste Reihenfolge (Code)");
    expect(screen.queryByTestId("order-step")).toBeNull();
  });

  it("one line above the answer names the origin before the order arrives and after, and leads to the facts", () => {
    const { rerender } = render(<OrderLine facts={null} />);
    expect(screen.getByTestId("order-origin").textContent).toBe("Feste Reihenfolge (Code)");
    const parsed = parseOrderFacts(facts(swapped(second)));
    rerender(<OrderLine facts={parsed} />);
    expect(screen.getByTestId("order-line").textContent).toBe("Reihenfolge vom Modell geordnet · Einzelheiten");
    expect(screen.getByRole("link").getAttribute("href")).toBe("#reihenfolge");
  });

  // review recheck point 4: the total is the step's cost to the micro-dollar, in whole micro-dollars
  it("refuses a total off by a micro-dollar or less, and a cost finer than a micro-dollar", () => {
    expect(parseOrderFacts({ ...facts(swapped(second)), cost_usd: 0.004801 })).toBeNull();
    expect(parseOrderFacts({ ...facts(swapped(second)), cost_usd: 0.0048005 })).toBeNull();
    const finer = facts(swapped(second));
    finer.steps[0] = { ...finer.steps[0], cost_usd: 0.0048005 };
    expect(parseOrderFacts({ ...finer, cost_usd: 0.0048005 })).toBeNull();
  });

  it("tells a reordering from a change of a sentence", () => {
    expect(sameContent(second, swapped(second))).toBe(true);
    const changed = swapped(second);
    const card = changed.positions.flatMap((b) => b.elements).find((e) => e.kind === "commentary");
    if (!card || card.kind !== "commentary") throw new Error("no commentary card");
    card.text = FALSE;
    expect(sameContent(second, changed)).toBe(false);
  });

  it("takes two sentences of the role folge in another order and refuses every other change of them", () => {
    const single = doubled(FIXTURES["test-4700.00"][1]);
    const folge = (a: EvidenceAnswer) =>
      a.positions[0].elements.flatMap((e, i) => (e.kind === "commentary" && e.role === "folge" ? [{ e, i }] : []));
    expect(folge(single)).toHaveLength(2);
    const other = swapped(single);
    expect(folge(other).map((x) => x.e.approval)).toEqual(folge(single).map((x) => x.e.approval).reverse());
    expect(sameContent(single, other)).toBe(true);
    expect(parseOrderFacts(facts(other))).not.toBeNull();

    const change = (edit: (a: EvidenceAnswer) => void) => {
      const out = swapped(single);
      edit(out);
      return sameContent(single, out);
    };
    expect(change((a) => void a.positions[0].elements.splice(folge(a)[0].i, 1))).toBe(false); // one left out
    expect(change((a) => void (a.positions[0].elements[folge(a)[0].i] = folge(a)[1].e))).toBe(false); // one twice
    expect(change((a) => void Object.assign(folge(a)[0].e, { role: "grund", role_heading: "Grund der Änderung" }))).toBe(false);
    expect(change((a) => void (folge(a)[0].e.bridges[0].label = FALSE))).toBe(false);
    expect(change((a) => void (folge(a)[0].e.sources[0].page = 5))).toBe(false);
  });
});

/* ------------------------------------------------------------------------------------------- */

type Reply = { ok: boolean; status: number; body: unknown };
interface Pending {
  url: string;
  resolve: (reply: Reply) => void;
}

function api() {
  const pending: Pending[] = [];
  const all: string[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn((url: string) => {
      all.push(url);
      const respond = (r: Reply) => ({ ok: r.ok, status: r.status, json: async () => r.body });
      if (url === "/api/analyst/comparisons") {
        return Promise.resolve(
          respond({ ok: true, status: 200, body: [{ comparison_key: COMPARISON, from_edition: "2026-01-01", to_edition: "2026-07-01", created_at: "2026-12-19", job_id: "imp-1", summary: {}, current: true }] }),
        );
      }
      return new Promise((resolve) => pending.push({ url, resolve: (r) => resolve(respond(r)) }));
    }),
  );
  return { pending, all };
}

async function next(pending: Pending[], url: RegExp): Promise<Pending> {
  await waitFor(() => expect(pending.some((p) => url.test(p.url))).toBe(true));
  return pending.splice(pending.findIndex((p) => url.test(p.url)), 1)[0];
}

/** Asks pair A; revision 1 and the doubled revision 2 answered. */
async function askPairA(pending: Pending[], second: EvidenceAnswer) {
  fireEvent.change(screen.getByLabelText("Frage"), { target: { value: "pair-a" } });
  fireEvent.click(screen.getByTestId("ask"));
  const first = { ...clone(FIXTURES["test-pair-a"][0]), mode: "Mock" };
  await act(async () => (await next(pending, /evidence-answers$/)).resolve({ ok: true, status: 200, body: first }));
  await act(async () => (await next(pending, /\/search$/)).resolve({ ok: true, status: 200, body: second }));
  await waitFor(() => expect(screen.getByTestId("evidence-answer").getAttribute("data-revision")).toBe("2"));
}

const approvals = () => Array.from(document.querySelectorAll('[data-testid="evidence-answer"] [data-testid="card"]')).map((c) => c.textContent);

describe("the product page's order", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("keeps the fixed order by default, says so and asks no model", async () => {
    const { pending, all } = api();
    render(<ChangeAnalystPage />);
    await waitFor(() => expect(screen.getByTestId("ask")).toBeEnabled());
    expect((screen.getByTestId("order-fest") as HTMLInputElement).checked).toBe(true);
    await askPairA(pending, doubled(FIXTURES["test-pair-a"][1]));
    await waitFor(() => expect(screen.getByTestId("answer-phase").getAttribute("data-phase")).toBe("done"));
    expect(screen.getByTestId("order-origin").textContent).toBe("Feste Reihenfolge (Code)");
    expect(all.filter((u) => /\/order$/.test(u))).toEqual([]);
  });

  it("shows revision 3 in the model's order when it only reorders, and states its origin", async () => {
    const { pending } = api();
    render(<ChangeAnalystPage />);
    await waitFor(() => expect(screen.getByTestId("ask")).toBeEnabled());
    fireEvent.click(screen.getByTestId("order-modell"));
    const second = doubled(FIXTURES["test-pair-a"][1]);
    await askPairA(pending, second);
    const before = approvals();
    const third = swapped(second);
    await act(async () => (await next(pending, /\/order$/)).resolve({ ok: true, status: 200, body: facts(third) }));
    await waitFor(() => expect(screen.getByTestId("evidence-answer").getAttribute("data-revision")).toBe("3"));
    expect(screen.getByTestId("order-origin").textContent).toBe("Reihenfolge vom Modell geordnet");
    expect(screen.getByTestId("order-facts").closest(".ai-content")).not.toBeNull();
    expect(screen.getByTestId("order-evaluation").textContent).toBe(
      "Am 26. Dezember 2026 vom Autor verglichen, ohne Angabe der Herkunft: In 2 von 3 Vergleichen war die Reihenfolge des Modells besser lesbar, in 1 die feste, in 0 gab es keinen Unterschied. Wenige Fälle, ein Bewerter. Die feste Reihenfolge bleibt die Vorgabe. Der Inhalt bleibt gleich.",
    );
    expect(screen.getByTestId("order-since").textContent).toBe(
      "Seither bleiben Sätze zusammen, die aufeinander verweisen. Keine der drei Reihenfolgen entstünde heute so.",
    );
    expect(approvals()).not.toEqual(before);
    expect([...approvals()].sort()).toEqual([...before].sort());
  });

  it("refuses a revision 3 that changes a sentence, and its words are nowhere", async () => {
    const { pending } = api();
    render(<ChangeAnalystPage />);
    await waitFor(() => expect(screen.getByTestId("ask")).toBeEnabled());
    fireEvent.click(screen.getByTestId("order-modell"));
    const second = doubled(FIXTURES["test-pair-a"][1]);
    await askPairA(pending, second);
    const third = swapped(second);
    const card = third.positions.flatMap((b) => b.elements).find((e) => e.kind === "commentary");
    if (card && card.kind === "commentary") card.text = FALSE;
    await act(async () => (await next(pending, /\/order$/)).resolve({ ok: true, status: 200, body: facts(third) }));
    expect((await screen.findByTestId("order-failure")).textContent).toBe("Reihenfolge: " + ORDER_UNREADABLE);
    expect(screen.getByTestId("evidence-answer").getAttribute("data-revision")).toBe("2");
    expect(document.body.textContent).not.toContain("99.9");
    expect(screen.getByTestId("order-origin").textContent).toBe("Feste Reihenfolge (Code)");
  });
});

describe("the sentence on the comparison of both orders", () => {
  const read = (name: string) =>
    JSON.parse(readFileSync(path.join(process.cwd(), "..", "..", "docs", "evidence", "2026-12-26-model-order", name), "utf8"));

  it("says what order_code.py counted from the author's verdicts, on the day he gave them", () => {
    const { comparisons, model, fixed, same, undecided } = read("result.json").total;
    const day = new Intl.DateTimeFormat("de-CH", { day: "numeric", month: "long", year: "numeric", timeZone: "Europe/Zurich" });
    expect(comparisons).toBe(model + fixed + same + undecided);
    expect(ORDER_EVALUATION).toBe(
      `Am ${day.format(new Date(read("verdict.json").exported))} vom Autor verglichen, ohne Angabe der Herkunft: ` +
        `In ${model} von ${comparisons} Vergleichen war die Reihenfolge des Modells besser lesbar, in ${fixed} die feste, ` +
        `in ${same} gab es keinen Unterschied${undecided ? `, ${undecided} nicht entscheidbar` : ""}. ` +
        "Wenige Fälle, ein Bewerter. Die feste Reihenfolge bleibt die Vorgabe. Der Inhalt bleibt gleich.",
    );
  });
});
