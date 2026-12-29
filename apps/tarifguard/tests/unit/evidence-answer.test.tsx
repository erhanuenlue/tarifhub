import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";

import ChangeAnalystPage from "@/app/change-analyst/alle-aenderungen/page";
import { EvidenceAnswerView } from "@/components/analyst/EvidenceAnswerView";
import { EvidenceSourceViewer } from "@/components/analyst/EvidenceSourceViewer";
import { TERMS } from "@/components/analyst/terms";
import { type EvidenceAnswer, EvidenceAnswerSchema, footnoteWords, NOTICES, parseEvidenceAnswer, type SourceRef } from "@/lib/evidence";

import {
  evidenceFixtures,
  expectedApprovals,
  expectedCards,
  LIST_LINE,
  mismatches,
  readCards,
  type RecordedAnswer,
  SCOPE_LINE,
} from "../evidence-expect";

/**
 * The evidence answer (Belegantwort) in the console: the strict schema of lib/evidence.ts accepts
 * every answer the real API recorded (tests/fixtures/evidence) and refuses an unknown field or a
 * free notice text; the view shows every card of every recorded answer in the server's order with
 * the sources the fixture names (expectations from tests/evidence-expect.ts, derived from the
 * fixture alone); and the product page shows revision 1, then revision 2 of the same answer only,
 * drops late answers of an earlier question and never shows a text a service wrote in an error.
 */
const FIXTURES = evidenceFixtures();
const ALL: [string, RecordedAnswer][] = Object.entries(FIXTURES).flatMap(([name, revisions]) =>
  revisions.map((r) => [`${name} r${r.revision}`, r] as [string, RecordedAnswer]),
);
const COMPARISON = "c0df10eba5501262df47c730f049c6c635e1afc8eda8bfc49eaefbd3a72c0fb6";
const clone = <T,>(value: T): T => structuredClone(value);

function show(answer: unknown) {
  const parsed = parseEvidenceAnswer(answer);
  if (!parsed) throw new Error("the fixture does not parse");
  const { container } = render(<EvidenceAnswerView answer={parsed} onOpen={() => undefined} />);
  return container;
}

/** Throws with the list of differences when the view does not show what the fixture says. */
function check(container: HTMLElement, recorded: RecordedAnswer) {
  const wrong = mismatches(readCards(container), expectedCards(recorded));
  if (wrong.length) throw new Error(wrong.join("\n"));
}

describe("the strict schema of the evidence answer", () => {
  it.each(ALL)("accepts the recorded answer %s", (_, answer) => {
    const parsed = EvidenceAnswerSchema.safeParse(answer);
    expect(parsed.success, parsed.success ? "" : JSON.stringify(parsed.error.issues.slice(0, 3))).toBe(true);
  });

  it("refuses an unknown field, at the top and deep inside", () => {
    const top = { ...clone(FIXTURES["test-pair-a"][1]), extra: 1 };
    expect(parseEvidenceAnswer(top)).toBeNull();
    const deep = clone(FIXTURES["test-pair-a"][1]) as unknown as EvidenceAnswer;
    (deep.positions[0].elements[0] as unknown as { sources: Record<string, unknown>[] }).sources[0].note = "x";
    expect(parseEvidenceAnswer(deep)).toBeNull();
  });

  it("refuses a free notice text, a free source label and a free role heading", () => {
    const answer = clone(FIXTURES["test-pair-a"][1]);
    const notices = answer.positions.flatMap((b) => b.elements).filter((e) => e.kind === "notice");
    expect(notices.length).toBeGreaterThan(0);
    const free = clone(answer);
    const at = free.positions[0].elements.findIndex((e) => e.kind === "notice");
    free.positions[0].elements[at] = { ...free.positions[0].elements[at], text: "Der Grund ist die Teuerung." };
    expect(parseEvidenceAnswer(free)).toBeNull();

    const label = clone(answer);
    (label.positions[0].elements[0] as { sources: { label: string }[] }).sources[0].label = "Quelle";
    expect(parseEvidenceAnswer(label)).toBeNull();

    const heading = clone(answer);
    const commentary = heading.positions[0].elements.find((e) => e.kind === "commentary") as { role_heading: string };
    commentary.role_heading = "Warum";
    expect(parseEvidenceAnswer(heading)).toBeNull();
  });

  // the server's side of the same list: tools/commentary_rag/test_evidence_answer.py
  it("knows the role folge with its one heading and refuses another heading or an unknown role", () => {
    const answer = clone(FIXTURES["test-4700.00"][1]);
    const card = answer.positions[0].elements.find((e) => e.kind === "commentary" && e.role === "folge") as {
      role: string;
      role_heading: string;
      text: string;
    };
    expect(card.role_heading).toBe("Folge und weiteres Vorgehen laut Kommentar");
    const view = within(show(answer));
    const shown = view.getAllByTestId("card").filter((c) => c.getAttribute("data-role") === "folge");
    expect(shown).toHaveLength(1);
    expect(within(shown[0]).getByTestId("commentary-heading").textContent).toBe("Folge und weiteres Vorgehen laut Kommentar");
    expect(within(shown[0]).getByTestId("commentary-text").textContent).toBe(card.text);
    // after the entry into force, before the history (its notice in this TEST answer)
    const order = view.getAllByTestId("card").map((c) => c.getAttribute("data-role") ?? c.getAttribute("data-code") ?? c.getAttribute("data-kind"));
    expect(order.slice(order.indexOf("folge") - 1, order.indexOf("folge") + 2)).toEqual(["inkrafttreten", "folge", "no_history"]);

    for (const heading of ["Grund der Änderung", "Folge", "Folge und weiteres Vorgehen", ""]) {
      card.role_heading = heading;
      expect(parseEvidenceAnswer(answer), heading).toBeNull();
    }
    card.role_heading = "Folge und weiteres Vorgehen laut Kommentar";
    for (const role of ["grund", "folgen", "Folge", "naechster_schritt", ""]) {
      card.role = role;
      expect(parseEvidenceAnswer(answer), role).toBeNull();
    }
    card.role = "folge";
    expect(parseEvidenceAnswer(answer)).not.toBeNull();
  });

  it("shows no card and no notice for the role folge where nothing is approved under it", () => {
    for (const name of ["empty-4700.00", "test-1368.00", "test-1012.00"]) {
      const text = show(FIXTURES[name][1]).textContent;
      expect(text, name).not.toContain("Folge und weiteres Vorgehen");
    }
  });

  it("knows the section bridge e, shows its label and sources, and still refuses an unknown kind", () => {
    const answer = clone(FIXTURES["test-4700.00"][1]);
    const card = answer.positions[0].elements.find((e) => e.kind === "commentary") as { bridges: { kind: string; label: string }[] };
    card.bridges[0].kind = "e";
    card.bridges[0].label =
      "Abschnittsbrücke: Der Titel von Abschnitt 2.4 «Tarifanpassung» nennt keine Position. Ein anderer Satz " +
      "dieses Abschnitts nennt 4700.00 mit der Bezeichnung. Das zeigt, dass der Gegenstand des Abschnitts diese " +
      "Position einschliesst, nicht, dass der Satz allein von dieser Position spricht.";
    const view = within(show(answer));
    const bridge = view.getAllByTestId("bridge").find((b) => b.getAttribute("data-bridge-kind") === "e");
    expect(bridge?.textContent).toContain("nicht, dass der Satz allein von dieser Position spricht");
    card.bridges[0].kind = "i";
    expect(parseEvidenceAnswer(answer)).toBeNull();
  });

  it("shows the text card's computed difference and refuses words its cells do not hold", () => {
    const answer = clone(FIXTURES["test-1012.00"][1]);
    const view = within(show(answer));
    expect(view.getByTestId("text-run").textContent).toBe("«01.02.2022» → «01.02.2026»");
    expect(view.getByTestId("text-difference").textContent).toContain("berechnet");
    const text = answer.positions[0].elements.find((e) => e.kind === "text") as {
      difference: { state: string; runs: { before: string; after: string }[]; text: string | null };
    };
    const foreign = clone(answer);
    (foreign.positions[0].elements.find((e) => e.kind === "text") as typeof text).difference.runs[0].after = "01.07.2026";
    expect(parseEvidenceAnswer(foreign)).toBeNull();
    // a part of a word is no word of the cell: «Labor» stands only inside «Laboruntersuchungen»
    const partial = clone(answer);
    (partial.positions[0].elements.find((e) => e.kind === "text") as typeof text).difference.runs = [
      { before: "Labor", after: "Patient" },
    ];
    expect(parseEvidenceAnswer(partial)).toBeNull();
    const free = clone(answer);
    Object.assign((free.positions[0].elements.find((e) => e.kind === "text") as typeof text).difference, {
      state: "several", runs: [], text: "Ganz anders",
    });
    expect(parseEvidenceAnswer(free)).toBeNull();
  });

  it("states the check of each block and the case of each role notice, with counts only", () => {
    const view = within(show(FIXTURES["test-4700.00"][1]));
    const check = view.getAllByTestId("card").find((c) => c.getAttribute("data-kind") === "check");
    expect(check?.getAttribute("data-check")).toBe("incomplete");
    const counts = within(check as HTMLElement).getAllByTestId("check-count").map((c) => c.textContent);
    expect(counts[0]).toBe("22 Sätze im Freigabebogen");
    expect(within(check as HTMLElement).getByTestId("check-scope").textContent).toBe(SCOPE_LINE);
    for (const notice of view.getAllByTestId("notice-check")) expect(notice.getAttribute("data-check")).toBe("incomplete");
    const empty = within(show(FIXTURES["empty-4700.00"][1]));
    const unchecked = empty.getAllByTestId("card").find((c) => c.getAttribute("data-kind") === "check");
    expect(unchecked?.getAttribute("data-check")).toBe("not_checked");
    expect(within(unchecked as HTMLElement).queryAllByTestId("check-count")).toHaveLength(0);
    expect(within(unchecked as HTMLElement).queryByTestId("check-scope")).toBeNull(); // no counts, no line
  });

  it("calls no answer completely checked: the state is the one of the approval sheet", () => {
    for (const [name, answer] of ALL) {
      expect(JSON.stringify(answer), name).not.toMatch(/ollständig geprüft|Stand der Prüfung/);
      const shown = show(answer).textContent ?? "";
      expect(shown, name).not.toMatch(/ollständig geprüft|Stand der Prüfung/);
    }
    const answer = clone(FIXTURES["test-pair-b"][1]);
    expect(answer.pair?.check?.state).toBe("complete");
    const check = within(show(answer)).getAllByTestId("card").filter((c) => c.getAttribute("data-kind") === "check")[0];
    expect(check?.textContent).toContain("Stand des Freigabebogens");
    expect(within(check as HTMLElement).getByTestId("check-text").textContent).toBe(
      "Im Freigabebogen entschieden: Zu jedem Satz, der hierzu im Bogen steht, liegt ein Entscheid vor",
    );
  });

  it("says beside every count of the sheet that it does not say whether the answer is complete", () => {
    for (const [name, answer] of ALL) {
      const container = show(answer);
      const checks = Array.from(container.querySelectorAll('[data-kind="check"]'));
      const counted = checks.filter((c) => c.querySelector('[data-testid="check-counts"]'));
      const lines = Array.from(container.querySelectorAll('[data-testid="check-scope"]')).map((l) => l.textContent);
      expect(lines, name).toEqual(counted.map(() => SCOPE_LINE));
      for (const c of counted) expect(c.querySelector('[data-testid="check-scope"]'), name).not.toBeNull();
      // the sheet's sentences and the search's hits; only the fixed text of an empty sheet says the word
      const empty = "Nichts gefunden: der Freigabebogen fand keinen Satz des Kommentars zu dieser Frage";
      expect((container.textContent ?? "").split(empty).join(""), name).not.toContain("gefunden");
    }
  });

  it("names one sentence on the sheet in the singular, and every other number as before", () => {
    const founds = (answer: unknown) =>
      within(show(answer)).getAllByTestId("check-count").filter((c) => c.getAttribute("data-count") === "found").map((c) => c.textContent);
    // the pair 1012.00 and 1745.00 has one sentence of its own on the sheet, each position two
    expect(founds(FIXTURES["test-pair-b"][1])).toEqual(["1 Satz im Freigabebogen", "2 Sätze im Freigabebogen", "2 Sätze im Freigabebogen"]);
    const none = clone(FIXTURES["test-pair-b"][1]);
    const counts = Object.fromEntries(Object.keys(none.pair?.check?.counts as object).map((k) => [k, 0]));
    Object.assign(none.pair?.check as object, {
      state: "nothing_found",
      text: "Nichts gefunden: der Freigabebogen fand keinen Satz des Kommentars zu dieser Frage",
      counts,
    });
    none.pair!.elements = none.pair!.elements.filter((e) => e.kind !== "notice");
    expect(founds(none)[0]).toBe("0 Sätze im Freigabebogen");
  });

  it("refuses a check whose text, state or counts are not the fixed ones", () => {
    type Check = { state: string; text: string; counts: Record<string, number> };
    const spoiled = (change: (check: Check) => void) => {
      const answer = clone(FIXTURES["test-4700.00"][1]);
      change(answer.positions[0].check as unknown as Check);
      return parseEvidenceAnswer(answer);
    };
    expect(spoiled(() => undefined)).not.toBeNull();
    // no text of an earlier day is a text of today: those of 23 December 2026 ...
    expect(
      spoiled((c) => (c.text = "Unvollständig geprüft: nicht jeder Satz, der hierzu im Freigabebogen steht, konnte vorgelegt oder entschieden werden")),
    ).toBeNull();
    expect(
      spoiled((c) => (c.text = "Vollständig geprüft: jeder Satz, der hierzu im Freigabebogen steht, wurde gelesen und entschieden")),
    ).toBeNull();
    // ... nor the text of the other state
    expect(
      spoiled((c) => (c.text = "Im Freigabebogen entschieden: Zu jedem Satz, der hierzu im Bogen steht, liegt ein Entscheid vor")),
    ).toBeNull();
    // ... nor the one until 22 December 2026
    expect(spoiled((c) => (c.text = "Unvollständig geprüft: nicht jeder gefundene Satz konnte vorgelegt oder entschieden werden"))).toBeNull();
    // nor one that speaks of the whole sheet: the counts are of this block's rows only
    expect(spoiled((c) => (c.text = "Unvollständig geprüft: nicht jeder Satz im Freigabebogen konnte vorgelegt oder entschieden werden"))).toBeNull();
    expect(spoiled((c) => (c.text = "Alles geprüft"))).toBeNull();
    expect(spoiled((c) => (c.state = "geprüft"))).toBeNull();
    expect(spoiled((c) => (c.counts.found += 1))).toBeNull();
    expect(spoiled((c) => (c.counts.outside = 0))).toBeNull();
    expect(spoiled((c) => delete c.counts.undecided)).toBeNull();
  });

  it("says under a quoted list, and only there, that not every item has to concern the position", () => {
    const answer = clone(FIXTURES["test-pair-a"][1]);
    const cards = [...(answer.pair?.elements ?? []), ...answer.positions.flatMap((b) => b.elements)].filter((e) => e.kind === "commentary");
    expect(cards.length).toBeGreaterThan(2);
    expect(within(show(answer)).queryAllByTestId("list-note")).toHaveLength(0);
    const list = cards[1] as { text: string };
    list.text = "Die Gründe sind folgende: • Der erste. • Der zweite.";
    const quoted = within(show(answer)).getAllByTestId("card").filter((c) => c.getAttribute("data-kind") === "commentary");
    expect(quoted.map((c) => within(c).queryByTestId("list-note")?.textContent ?? null)).toEqual(
      cards.map((c) => (c === list ? LIST_LINE : null)),
    );
    expect(within(quoted[1]).getByTestId("commentary-text").textContent).toBe(list.text); // the quote stays whole and bare
  });

  it("refuses an answer that claims a model, another schema or a mode of its own", () => {
    const answer = FIXTURES["test-4700.00"][0];
    expect(parseEvidenceAnswer({ ...answer, model: "claude" })).toBeNull();
    expect(parseEvidenceAnswer({ ...answer, schema: "evidence-answer/2" })).toBeNull();
    expect(parseEvidenceAnswer({ ...answer, mode: "Konsole" })).toBeNull();
    expect(parseEvidenceAnswer({ ...answer, answer_id: "ea-../x" })).toBeNull();
  });

  it("knows each notice code with its fixed text, as the fixtures carry them", () => {
    for (const [, answer] of ALL) {
      const all = [...answer.notices, ...answer.positions.flatMap((b) => b.elements), ...(answer.pair?.elements ?? [])];
      for (const e of all.filter((x) => x.kind === "notice")) {
        expect(NOTICES[e.code as keyof typeof NOTICES]).toBe(e.text);
      }
    }
  });
});

describe("the overview at the top of the answer", () => {
  /** The pair's TEST answer with every form of a statement: the TEST approvals give no offset, total or
   * evaluation, so these three are written here, each resting on sentences the answer shows. */
  function everyForm() {
    const answer = clone(FIXTURES["test-pair-a"][1]);
    const cards = [...answer.pair!.elements, ...answer.positions[0].elements].filter((e) => e.kind === "commentary");
    const on = (...at: number[]) => ({
      frozen: [],
      approvals: at.map((i) => cards[i].approval),
      sources: at.flatMap((i) => cards[i].sources as SourceRef[]),
    });
    answer.overview!.statements.push(
      { form: "offset", positions: ["1368.00", "4700.00"], label: null, text: "Die Erhöhung gleicht die tiefere Auftragstaxe aus.", ...on(0) },
      { form: "total", positions: ["1368.00", "4700.00"], label: "berechnet", ...on(1, 0),
        text: "Verrechnet das Labor pro Auftrag beide Positionen je einmal, bleibt die Vergütung bei CHF 81 pro Analyse: vorher 59.4 + 21.6, neu 64.4 + 16.6 Taxpunkte." },
      { form: "evaluation", positions: ["1368.00"], label: null, ...on(1),
        text: "Der Tarif bleibt bis 30. Juni 2028 in Evaluation und muss im Rahmen der Tarifrevision transAL-2 neu berechnet werden." },
    );
    return answer;
  }
  const lines = (container: HTMLElement) =>
    Array.from(container.querySelectorAll('[data-testid="statement-line"]')).map((e) => e.textContent?.trim());

  it("draws the values side by side, under each its own change, then what holds for both", () => {
    const answer = everyForm();
    const container = show(answer);
    check(container, answer);
    const [one, two] = within(container).getAllByTestId("overview-position");
    expect(lines(one)).toEqual(["Ab dem 1. Juli 2026 steigt der Tarif um 5.0 Taxpunkte, von 59.4 auf 64.4. berechnet"]);
    expect(lines(two)).toEqual(["Ab dem 1. Juli 2026 sinkt der Tarif um 5.0 Taxpunkte, von 21.6 auf 16.6. berechnet"]);
    expect(within(container).getAllByTestId("position-name").map((e) => e.textContent)).toEqual([
      expect.stringMatching(/^Neugeborenen-Screening.* \(1368\.00\)$/),
      "Auftragstaxe (4700.00)",
    ]);
    const [offset, total, evaluation] = lines(container).slice(2);
    expect(offset).toBe("Die Erhöhung gleicht die tiefere Auftragstaxe aus.");
    // the condition and the word "berechnet" belong to the total
    expect(total).toMatch(/^Verrechnet das Labor pro Auftrag beide Positionen je einmal, bleibt .*Taxpunkte\. berechnet$/);
    expect(evaluation).toMatch(/^Neugeborenen-Screening.* \(1368\.00\): Der Tarif bleibt bis 30\. Juni 2028 in Evaluation/);
  });

  it("shows official values in the certified style, computed ones not, and the records of a position not asked", () => {
    const answer = everyForm();
    const certified = (container: HTMLElement) =>
      Array.from(container.querySelectorAll('[data-testid="statement-line"]')).map((line) =>
        Array.from(line.querySelectorAll(".value-certified")).map((e) => e.textContent),
      );
    expect(certified(show(answer))).toEqual([["59.4", "64.4"], ["21.6", "16.6"], [], ["59.4", "21.6", "64.4", "16.6"], []]);
    // 1368.00 asked alone: the values of 4700.00 stand in the offset only, so it carries their records
    const alone = clone(answer);
    const value = alone.positions[1].elements[0];
    Object.assign(alone, { question: { ...(alone.question as object), positions: ["1368.00"] }, positions: [alone.positions[0]], pair: null });
    const card = alone.positions[0].elements.find((e) => e.kind === "commentary")!;
    alone.overview!.statements = [
      { ...answer.overview!.statements[2], approvals: [card.approval], frozen: value.frozen,
        text: "Die Erhöhung gleicht die tiefere Auftragstaxe aus (Position 4700.00, von 21.6 auf 16.6 Taxpunkte)." },
    ];
    const container = show(alone);
    check(container, alone);
    expect(certified(container)).toEqual([["21.6", "16.6"]]);
    const chips = container.querySelectorAll('[data-kind="statement"] [data-testid="frozen-record"]');
    expect(Array.from(chips).map((e) => (e as HTMLElement).dataset.edition)).toEqual(["2026-01-01", "2026-07-01"]);
    const without = clone(alone);
    without.overview!.statements[0].frozen = [];
    expect(() => check(show(without), alone)).toThrow(/frozen records/);
  });

  it("refuses a text that is no fixed form and a statement that does not say what it rests on", () => {
    expect(parseEvidenceAnswer(everyForm())).not.toBeNull();
    const [step, , offset, total] = [0, 1, 2, 3];
    const total_text = String(everyForm().overview!.statements[total].text);
    const cases: [string, number, Record<string, unknown>][] = [
      ["a free text", step, { text: "Der Tarif steigt stark." }],
      ["a sentence added", step, { text: "Ab dem 1. Juli 2026 steigt der Tarif um 5.0 Taxpunkte, von 59.4 auf 64.4. Das ist günstig." }],
      ["another word", step, { text: "Ab dem 1. Juli 2026 steigt der Preis um 5.0 Taxpunkte, von 59.4 auf 64.4." }],
      ["a total without its condition", total, { text: total_text.replace(/^.* je einmal, bleibt/, "Es bleibt") }],
      ["a total not marked as computed", total, { label: null }],
      ["an offset marked as computed", offset, { label: "berechnet" }],
      ["a date without its sentence", step, { approvals: [] }],
      ["a total on one sentence", total, { approvals: (everyForm().overview!.statements[total].approvals as string[]).slice(0, 1) }],
      ["no original", offset, { sources: [] }],
      ["a sentence not shown", offset, { approvals: ["block1-x:Z99"] }],
      ["an unknown form", step, { form: "advice" }],
      ["an unknown field", step, { note: "x" }],
    ];
    for (const [name, at, change] of cases) {
      const spoiled = everyForm();
      Object.assign(spoiled.overview!.statements[at], change);
      expect(parseEvidenceAnswer(spoiled), name).toBeNull();
    }
    const { overview: _, ...without } = everyForm();
    expect(parseEvidenceAnswer(without)).toBeNull();
  });

  it("stands first, the pair before its positions, and only the history, the links and the originals are closed", () => {
    const container = show(FIXTURES["test-pair-a"][1]);
    const order = Array.from(container.querySelectorAll("[data-block]")).map((e) => e.getAttribute("data-block"));
    expect(order).toEqual(["overview", "pair", "1368.00", "4700.00"]);
    const closed = Array.from(container.querySelectorAll("details"));
    expect(closed.filter((d) => d.open)).toEqual([]);
    expect(new Set(closed.map((d) => d.dataset.testid))).toEqual(new Set(["overview-sources", "history", "proof", "answer-details"]));
    const open = (selector: string) => Array.from(container.querySelectorAll(selector)).filter((e) => !e.closest("details"));
    // notices and the state of the sheet stay in sight, the version codes stand under the «Belege» of their value
    expect(open('[data-kind="notice"], [data-kind="check"]')).toHaveLength(container.querySelectorAll('[data-kind="notice"], [data-kind="check"]').length);
    expect(open('[data-testid="frozen-record"]')).toEqual([]);
    const values = Array.from(container.querySelectorAll('[data-kind="value"]'));
    expect(values).toHaveLength(2);
    for (const value of values) {
      expect(value.querySelectorAll(':scope > [data-testid="overview-sources"] [data-testid="frozen-record"]')).toHaveLength(2);
      expect(value.querySelectorAll(".value-certified")).toHaveLength(2);
    }
    // and so do the sentence and its original, of every sentence that is no history
    const quotes = Array.from(container.querySelectorAll('[data-kind="commentary"]')).filter((e) => e.getAttribute("data-role") !== "vorgeschichte");
    expect(quotes.length).toBeGreaterThan(2);
    for (const quote of quotes) {
      expect(quote.parentElement?.closest("details")).toBeNull();
      expect(Array.from(quote.querySelectorAll('[data-testid="source"]')).some((e) => !e.closest("details"))).toBe(true);
    }
  });

  it("says on the closed line of the history what it is, how many sentences it holds and that a reservation can stand there", () => {
    const answer = clone(FIXTURES["test-1368.00"][1]);
    const elements = answer.positions[0].elements;
    const at = elements.findIndex((e) => e.role === "vorgeschichte");
    const summary = (a: RecordedAnswer) => within(show(a)).getByTestId("history").querySelector("summary")?.textContent;
    const says = (count: string) =>
      `Vorgeschichte laut Kommentar, kein aktueller Entscheid (${count})Eingeklappt. Auch Vorbehalte des BAG können hier stehen.`;
    expect(summary(answer)).toBe(says("1 Satz"));
    elements.splice(at, 0, { ...clone(elements[at]), text: "Nicht alle geforderten Tariferhöhungen sind nachvollziehbar und plausibel." });
    expect(summary(answer)).toBe(says("2 Sätze"));
    check(show(answer), answer);
  });

  it("is absent where no asked position has a confirmed value, and the notices stand in their place", () => {
    const answer = clone(FIXTURES["test-1012.00"][1]);
    answer.overview = null;
    answer.positions[0].elements[0] = {
      kind: "notice", code: "value_unconfirmed", text: NOTICES.value_unconfirmed, position: "1012.00",
      column: null, reference: null, check: null, check_text: null,
    };
    const container = show(answer);
    expect(within(container).queryByTestId("overview")).toBeNull();
    check(container, answer);
  });
});

describe("the view of the evidence answer", () => {
  it.each(ALL)("shows every card of %s in the server's order, with the sources the fixture names", (_, answer) => {
    check(show(answer), answer);
  });

  it("fails the comparison when one expected card is missing", () => {
    const recorded = FIXTURES["test-pair-a"][1];
    const mutated = clone(recorded);
    const at = mutated.positions[1].elements.findIndex((e) => e.kind === "commentary");
    expect(at).toBeGreaterThanOrEqual(0);
    mutated.positions[1].elements.splice(at, 1);
    expect(() => check(show(mutated), recorded)).toThrow(/cards shown/);
  });

  it("fails the comparison when one source opens another page", () => {
    const recorded = FIXTURES["test-pair-b"][1];
    const mutated = clone(recorded);
    const value = mutated.positions[0].elements.find((e) => e.kind === "value") as { sources: { page: number }[] };
    value.sources[0].page += 1;
    expect(() => check(show(mutated), recorded)).toThrow(/sources/);
  });

  describe("a neighbouring sentence that its block has already shown in full", () => {
    type Card = { kind: string; text: string; bridges: { label: string; text: string | null; sources: SourceRef[] }[] };
    const quotes = (elements: unknown[]) => (elements as Card[]).filter((e) => e.kind === "commentary");
    const texts = (container: HTMLElement) =>
      Array.from(container.querySelectorAll('[data-testid="bridge"]')).map((b) => b.querySelector('[data-testid="bridge-text"]')?.textContent ?? null);
    const SENTENCE = "Basierend auf dem per 1. Juli 2025 in Kraft getretenen Kostenmodell wird der Tarif erhöht.";
    const POINTER = "Dieser Satz steht weiter oben als eigener Beleg: «Basierend auf dem per 1. Juli 2025 in …»";

    /** The pair's TEST answer; block 4700.00 has three commentary cards, each with one bridge. */
    function pair() {
      const answer = clone(FIXTURES["test-pair-a"][1]);
      const [first, second, third] = quotes(answer.positions[1].elements);
      expect(quotes(answer.positions[1].elements)).toHaveLength(3);
      return { answer, first, second, third };
    }

    it("is only pointed to where that card stands above it in the same block, its label and sources stay", () => {
      const { answer, first, second } = pair();
      first.text = SENTENCE;
      second.bridges[0].text = SENTENCE;
      const container = show(answer);
      const bridge = within(container.querySelectorAll('[data-block="4700.00"] [data-testid="bridge"]')[1] as HTMLElement);
      expect(bridge.getByTestId("bridge-text").textContent).toBe(POINTER);
      expect(bridge.getByTestId("bridge-label").textContent).toBe(second.bridges[0].label);
      expect(second.bridges[0].sources.length).toBeGreaterThan(0);
      expect(bridge.getAllByTestId("source").map((s) => JSON.parse(s.getAttribute("data-find") ?? "null"))).toEqual(
        second.bridges[0].sources.map((s) => s.find),
      );
      expect((container.textContent ?? "").split(SENTENCE)).toHaveLength(2); // whole once, as its own card
      check(container, answer);
    });

    it("stands whole where the card is its own, below it, in another block, or says one word more", () => {
      const cases: [string, (a: ReturnType<typeof pair>) => string][] = [
        ["its own card", ({ first }) => (first.bridges[0].text = first.text)],
        ["below", ({ first, third }) => (first.bridges[0].text = third.text)],
        ["the block before", ({ answer, first }) => (first.bridges[0].text = quotes(answer.positions[0].elements)[0].text)],
        ["the pair's block", ({ answer, first }) => (quotes(answer.pair!.elements)[0].bridges[0].text = first.text)],
        ["one word more", ({ first, third }) => (third.bridges[0].text = first.text + " Heute.")],
        ["no commentary card", ({ answer, first }) => {
          answer.positions[1].elements.unshift(clone(answer.positions[0].elements.find((e) => e.kind === "notice")!));
          return (first.bridges[0].text = String(answer.positions[1].elements[0].text));
        }],
      ];
      for (const [name, change] of cases) {
        const given = pair();
        const whole = change(given);
        const container = show(given.answer);
        expect(texts(container), name).toContain(whole);
        expect(container.textContent, name).not.toContain("steht weiter oben");
        check(container, given.answer);
      }
    });

    it("fails the comparison when a line points to a sentence that is not above it, and when a repeated one stands whole", () => {
      const { answer, first, second } = pair();
      const below = clone(answer);
      quotes(below.positions[1].elements)[0].bridges[0].text = second.text;
      const above = clone(answer);
      quotes(above.positions[1].elements)[1].bridges[0].text = first.text;
      const pointed = readCards(show(above));
      const whole = readCards(show(below));
      expect(mismatches(pointed, expectedCards(above))).toEqual([]);
      const at = pointed.findIndex((c) => c.block === "4700.00" && c.kind === "commentary");
      expect(at).toBeGreaterThan(0);
      const swap = (cards: typeof pointed, i: number, text: string) => cards.map((c, n) => (n === i ? { ...c, bridges: [text] } : c));
      expect(mismatches(swap(whole, at, pointed[at + 1].bridges[0]!), expectedCards(below)).join()).toMatch(/bridge texts/);
      expect(mismatches(swap(pointed, at + 1, first.text), expectedCards(above)).join()).toMatch(/bridge texts/);
    });
  });

  describe("a pair with the approvals in effect", () => {
    type Card = { kind: string; role: string; text: string; segments: unknown[]; approval: string };
    const quotes = (elements: unknown[]) => (elements as Card[]).filter((e) => e.kind === "commentary");
    const count = (text: string, part: string) => text.split(part).length - 1;

    it.each([["real-pair-a", 5], ["real-pair-b", 2]])("%s repeats no sentence of «Beide Positionen» and loses none", (name, lines) => {
      for (const answer of FIXTURES[name]) {
        const container = show(answer);
        check(container, answer);
        const joint = quotes(answer.pair!.elements);
        const own = answer.positions.flatMap((b) => quotes(b.elements));
        const whole = Array.from(container.querySelectorAll('[data-testid="commentary-text"]')).map((q) => q.textContent);
        // every approved sentence stands in full at least once ...
        for (const card of [...joint, ...own]) expect(whole, card.approval).toContain(card.text);
        // ... and none of the joint part again below it, neither on a card nor beside one
        const below = Array.from(container.querySelectorAll('[data-testid="block"]:not([data-block="pair"])'))
          .map((b) => b.textContent)
          .join("");
        for (const card of joint) expect(count(below, card.text), card.approval).toBe(0);
        // the card stays where the line stands: its heading, its own link and its proof
        const pointed = Array.from(container.querySelectorAll<HTMLElement>('[data-testid="commentary-line"]'));
        expect(pointed).toHaveLength(lines);
        for (const line of pointed) {
          const card = within(line.closest('[data-testid="card"]') as HTMLElement);
          expect(card.getByTestId("commentary-heading").textContent).toBeTruthy();
          expect(card.getAllByTestId("source").length).toBeGreaterThan(0);
          expect(card.getByTestId("proof")).toBeTruthy();
          // and it points to a sentence that stands in the joint part, in its closed history where it says so
          const [, closed, words] = line.textContent!.match(
            /^Dieser Satz steht weiter oben unter «Beide Positionen»(, in der eingeklappten Vorgeschichte)?: «(.+) …»$/,
          )!;
          const there = joint.find((j) => j.text.startsWith(words));
          expect(there?.role === "vorgeschichte").toBe(Boolean(closed));
          expect(words.split(" ")).toHaveLength(8);
        }
      }
    });

    describe("closes the headings of a position that quotes more than three sentences below a joint part that quotes the BAG", () => {
      const ROLES = ["grund", "inkrafttreten", "folge", "vorgeschichte"];
      const lines = (container: HTMLElement, block: string) =>
        Array.from(container.querySelectorAll<HTMLElement>(`[data-block="${block}"] details[data-testid="closed-role"], [data-block="${block}"] details[data-testid="history"]`))
          .map((d) => d.querySelector("summary")!.textContent);
      const NOTE = "Eingeklappt. Auch Vorbehalte des BAG können hier stehen.";
      /** The recorded pair, drawn as it is given: a position's quotes cut down to some, or the joint part without any. */
      const drawn = (change: (answer: RecordedAnswer) => void) => {
        const answer = clone(FIXTURES["real-pair-a"][1]);
        change(answer);
        const { container } = render(<EvidenceAnswerView answer={answer as unknown as EvidenceAnswer} onOpen={() => undefined} />);
        check(container, answer); // the rule as tests/evidence-expect.ts states it for itself
        return container;
      };
      /** One quote of each of these roles, in the server's order; everything that is no quote stays. */
      const keep = (answer: RecordedAnswer, position: string, roles: string[]) => {
        const block = answer.positions.find((b) => b.position === position)!;
        block.elements = block.elements.filter((e, i, all) => e.kind !== "commentary" || (roles.includes(String(e.role)) && all.findIndex((x) => x.role === e.role) === i));
      };

      it("4700.00 with 1368.00: four lines for each, the joint part, values, notices and the state of the sheet open", () => {
        const container = drawn(() => undefined);
        expect(lines(container, "1368.00")).toEqual([
          `Grund der Änderung (3 Sätze)${NOTE}`, `Inkrafttreten (1 Satz)${NOTE}`,
          `Folge und weiteres Vorgehen laut Kommentar (1 Satz)${NOTE}`, `Vorgeschichte laut Kommentar, kein aktueller Entscheid (11 Sätze)${NOTE}`,
        ]);
        expect(lines(container, "4700.00")).toEqual([
          `Grund der Änderung (4 Sätze)${NOTE}`, `Inkrafttreten (1 Satz)${NOTE}`,
          `Folge und weiteres Vorgehen laut Kommentar (4 Sätze)${NOTE}`, `Vorgeschichte laut Kommentar, kein aktueller Entscheid (4 Sätze)${NOTE}`,
        ]);
        expect(lines(container, "pair")).toEqual([`Vorgeschichte laut Kommentar, kein aktueller Entscheid (1 Satz)${NOTE}`]);
        expect(Array.from(container.querySelectorAll("details")).filter((d) => d.open)).toEqual([]);
        for (const part of container.querySelectorAll('[data-testid="closed-role"], [data-testid="history"]')) {
          expect(part.parentElement?.closest("details")).toBeNull();
          expect(new Set(Array.from(part.querySelectorAll('[data-testid="card"]')).map((c) => c.getAttribute("data-kind")))).toEqual(new Set(["commentary"]));
        }
      });

      it("three sentences stay open, four are closed, the history closed either way", () => {
        const three = drawn((a) => keep(a, "4700.00", ROLES.slice(0, 3)));
        expect(lines(three, "4700.00")).toEqual([]);
        expect(lines(three, "1368.00")).toHaveLength(4); // each position for itself
        const withHistory = drawn((a) => keep(a, "4700.00", ["grund", "folge", "vorgeschichte"]));
        expect(lines(withHistory, "4700.00")).toEqual([`Vorgeschichte laut Kommentar, kein aktueller Entscheid (1 Satz)${NOTE}`]);
        expect(lines(drawn((a) => keep(a, "4700.00", ROLES)), "4700.00")).toHaveLength(4);
      });

      it("nothing but the history where the joint part quotes nothing, in a single answer, and nothing at all in a stored one", () => {
        const bare = drawn((a) => (a.pair!.elements = a.pair!.elements.filter((e) => e.kind !== "commentary")));
        expect([lines(bare, "1368.00").length, lines(bare, "4700.00").length]).toEqual([1, 1]);
        for (const [name, answers] of Object.entries(FIXTURES)) {
          const closed = show(answers[answers.length - 1]).querySelectorAll('[data-testid="closed-role"]').length;
          expect(closed, name).toBe(name === "real-pair-a" ? 6 : 0);
        }
      });
    });

    it("says of the shared sentence of 1012.00 and 1745.00 where it stands", () => {
      const lines = within(show(FIXTURES["real-pair-b"][1])).getAllByTestId("commentary-line").map((l) => l.textContent);
      expect(lines).toEqual(
        Array(2).fill(
          "Dieser Satz steht weiter oben unter «Beide Positionen»: «Das Referenzdokument «Transfusionsmedizinische Laboruntersuchungen an Patientenproben. Empfehlungen der …»",
        ),
      );
    });

    it("quotes a sentence whole that the joint part does not hold, or holds from another place", () => {
      const answer = clone(FIXTURES["real-pair-b"][1]);
      const shared = quotes(answer.positions[0].elements)[0];
      (shared.segments[0] as { start: number }).start += 1; // the same words from another place
      const container = show(answer);
      expect(within(container).getAllByTestId("commentary-line")).toHaveLength(1);
      check(container, answer);
      // a line that points to a sentence that is not there fails the comparison
      const cards = readCards(show(FIXTURES["real-pair-b"][1]));
      expect(mismatches(cards, expectedCards(answer)).join()).toMatch(/quoted/);
    });
  });

  it("has no two links side by side that read the same, and adds words to no other link", () => {
    const read = (container: HTMLElement) =>
      Array.from(container.querySelectorAll('[data-testid="sources"]')).map((p) => Array.from(p.children).map((b) => b.textContent ?? ""));
    let added = 0;
    for (const [name, answer] of ALL) {
      for (const links of read(show(answer))) {
        expect(new Set(links).size, name + ": " + links.join(" | ")).toBe(links.length);
        const bare = links.map((l) => l.replace(/: «.*»$/s, ""));
        links.forEach((l, i) => expect(l !== bare[i], l).toBe(bare.filter((b) => b === bare[i]).length > 1));
        added += links.filter((l, i) => l !== bare[i]).length;
      }
    }
    expect(added).toBeGreaterThan(20);
    // the two links to page 6 behind the total of the pair, by the first words of the two sentences
    const total = within(show(FIXTURES["real-pair-a"][1]).querySelector('[data-form="total"]') as HTMLElement);
    expect(total.getAllByTestId("source").map((b) => b.textContent)).toEqual([
      "Kommentar des BAG (PDF), 1. Juli 2026, S. 6: «Das …»",
      "Kommentar des BAG (PDF), 1. Juli 2026, S. 6: «Basierend …»",
    ]);
  });

  it("shows as many words as it takes: links that begin alike go on until they differ", () => {
    const answer = clone(FIXTURES["changed-1718.10"][1]);
    const card = answer.positions[0].elements.find((e) => e.kind === "commentary" && e.role === "beschreibung") as { sources: SourceRef[] };
    card.sources[1].find = [card.sources[0].find[0].split(" ").slice(0, 3).join(" ") + " Werte"];
    const container = show(answer);
    check(container, answer);
    const shown = within(container.querySelector('[data-role="beschreibung"]') as HTMLElement);
    expect(shown.getAllByTestId("source").slice(0, 3).map((b) => b.textContent?.split(": ")[1])).toEqual([
      "«Die folgenden umsatzstärksten Analysepositionen …»", "«Die folgenden umsatzstärksten Werte»", "«Thyreotropin (TSH) 1718.10 10»",
    ]);
  });

  describe("the cards of the other changed positions", () => {
    const element = (name: string, wanted: Record<string, unknown>) => {
      const answer = clone(FIXTURES[name][1]);
      const found = answer.positions[0].elements.find((e) => Object.entries(wanted).every(([k, v]) => e[k] === v))!;
      return { answer, found };
    };

    it("shows a new position with its tax points and no earlier value", () => {
      const container = show(FIXTURES["changed-1779.00"][1]);
      const card = within(container.querySelector('[data-kind="new"]') as HTMLElement);
      expect(card.getByTestId("value-state").textContent).toBe("neu in der Liste");
      expect(card.getByTestId("value-values").textContent).toBe("73.3 TP");
      expect(card.getByTestId("value-values").querySelector(".value-certified")).not.toBeNull();
      expect(card.getAllByTestId("frozen-record")).toHaveLength(1);
      expect(container.textContent).not.toMatch(/von 0|→ 73\.3/);
      const [line] = within(container).getAllByTestId("statement-line");
      expect(line.textContent?.trim()).toBe("Ab dem 1. Juli 2026 steht die Position neu in der Analysenliste, mit 73.3 Taxpunkten.");
      expect(line.querySelector(".value-certified")?.textContent).toBe("73.3");
      for (const change of [{ from_value: "0" }, { state: "geändert" }, { change: { ...(element("changed-1779.00", { kind: "new" }).found.change as object), field: "tax_points" } }]) {
        const { answer, found } = element("changed-1779.00", { kind: "new" });
        Object.assign(found, change);
        expect(parseEvidenceAnswer(answer)).toBeNull();
      }
    });

    it("shows an empty cell as such and refuses a difference that does not say so", () => {
      const view = within(show(FIXTURES["changed-1777.00"][1]));
      expect(view.getByTestId("text-from").textContent).toBe("(leer)");
      expect(view.getByTestId("text-to").textContent).toBe("Nicht kumulierbar mit 1779.00");
      const [limitation] = within(show(FIXTURES["changed-1474.10"][1])).getAllByTestId("text-difference-statement");
      expect(limitation.textContent).toBe("In der früheren Fassung ist die Zelle leer: der ganze Text ist neu");
      const { answer, found } = element("changed-1777.00", { kind: "text" });
      found.from_text = "alt";
      expect(parseEvidenceAnswer(answer)).toBeNull();
    });

    it("says of words only put in or only taken out that they were, and never points to nothing", () => {
      const runs = (name: string) => within(show(FIXTURES[name][1])).getAllByTestId("text-run").map((r) => r.textContent);
      expect(runs("changed-6500.50")).toEqual(["gestrichen: «und»"]);
      for (const [name, answer] of ALL) expect(show(answer).textContent, name).not.toContain("«»");
    });

    it("begins the heading of a designation that is a list of criteria and keeps it whole, closed", () => {
      const view = within(show(FIXTURES["changed-6299.61"][1]));
      expect(view.getByTestId("position-name").textContent).toBe(
        "Seltene genetische Krankheiten (Orphan Disease) welche folgende Kriterien aufweisen: a. … (6299.61)",
      );
      const whole = FIXTURES["changed-6299.61"][1].overview!.names[0].text;
      expect(view.getByTestId("whole-name")).not.toHaveAttribute("open");
      expect(view.getByTestId("whole-name").textContent).toBe("Ganze Bezeichnung" + whole);
      // a heading of two lines stays as it is
      expect(within(show(FIXTURES["real-pair-b"][1])).queryByTestId("whole-name")).toBeNull();
    });

    it("keeps a description, a fixed notice and the reason apart, each under its heading", () => {
      const view = within(show(FIXTURES["changed-1013.00"][1]));
      expect(view.getByTestId("notice-heading").textContent).toBe("Grund der Änderung");
      expect(view.getAllByTestId("commentary-heading").map((h) => h.textContent)).toEqual(["So beschreibt der Kommentar die Änderung", "Inkrafttreten"]);
      const file = within(show(FIXTURES["changed-6299.61"][1]));
      const note = file.getByTestId("file-note"); // under the correction it restricts, at the top, and nowhere else
      expect(file.queryByText("Hinweis zu den Dateien des BAG")).toBeNull();
      expect(note.closest('[data-form="sr_number"]')).not.toBeNull();
      expect(within(note).getAllByTestId("source").map((s) => s.textContent)).toEqual([
        "Amtliche Änderung (PDF), 1. Juli 2026, S. 201", "Analysenliste (PDF), 1. Juli 2026, S. 895", "Analysenliste (Arbeitsmappe), 1. Juli 2026, Zelle I1235",
      ]);
      expect(file.getAllByTestId("commentary-about").map((a) => a.textContent)).toEqual([
        "Betrifft die Spalte «Bemerkungen».", "Betrifft die Spalte «Limitationen».", "Betrifft die Spalte «Bemerkungen».",
        "Betrifft die Spalte «Bemerkungen».", "Betrifft die Spalte «Bemerkungen».", "Betrifft die Spalte «Bemerkungen».",
        "Betrifft die Spalte «Bemerkungen».", "Betrifft die Spalte «Bemerkungen».", "Betrifft die Spalte «Limitationen».",
      ]);
    });

    it("refuses a fixed notice without its heading or places, and one that carries what it has not", () => {
      const spoil = (name: string, code: string, change: (n: Record<string, unknown>) => void) => {
        const { answer, found } = element(name, { code });
        change(found);
        return parseEvidenceAnswer(answer);
      };
      expect(spoil("changed-1013.00", "described_only", () => undefined)).not.toBeNull();
      expect(spoil("changed-1013.00", "described_only", (n) => delete n.sources)).toBeNull();
      expect(spoil("changed-1013.00", "described_only", (n) => delete n.heading)).toBeNull();
      expect(spoil("changed-1013.00", "described_only", (n) => (n.heading = "Hinweis zu den Dateien des BAG"))).toBeNull();
      expect(spoil("changed-1762.00", "not_named", (n) => (n.sources = [{}]))).toBeNull();
      expect(spoil("changed-1762.00", "no_history", (n) => (n.heading = "Grund der Änderung"))).toBeNull();
      const { answer, found } = element("changed-6299.61", { role: "inkrafttreten" });
      found.about = "Betrifft die Spalte «Kumulierbarkeit».";
      expect(parseEvidenceAnswer(answer)).toBeNull();
    });

    it("sets the row of the commentary's table in the three columns of the original", () => {
      const quote = show(FIXTURES["changed-1718.10"][1]).querySelector('[data-role="beschreibung"] [data-testid="commentary-text"]') as HTMLElement;
      expect(quote.firstChild?.textContent).toBe("Die folgenden umsatzstärksten Analysepositionen sind von der Kürzung betroffen:");
      const table = within(quote);
      expect(table.getAllByRole("columnheader").map((c) => c.textContent)).toEqual(["Bezeichnung", "Pos.-Nr.", "Kürzung um (in %)"]);
      expect(table.getAllByRole("row").slice(1).map((r) => within(r).getAllByRole("cell").map((c) => c.textContent))).toEqual([
        ["…"], ["Thyreotropin (TSH)", "1718.10", "10"],
      ]);
      // where no form is approved, the lines stand as they did
      const { answer, found } = element("changed-1718.10", { role: "beschreibung" });
      delete found.table;
      answer.overview!.statements = answer.overview!.statements.filter((s) => s.form !== "percent_of_commentary");
      const plain = show(answer).querySelector('[data-role="beschreibung"] [data-testid="commentary-text"]');
      expect(plain?.textContent?.split("\n")).toEqual([
        "Die folgenden umsatzstärksten Analysepositionen sind von der Kürzung betroffen:", "Bezeichnung Pos.-Nr. Kürzung um (in %)", "…", "Thyreotropin (TSH) 1718.10 10",
      ]);
      expect(plain?.className).toContain("whitespace-pre-line");
    });
  });

  it("shows the question, the search way, the server's mode and «ohne Modell» in its header", () => {
    const answer = { ...FIXTURES["test-pair-a"][0], mode: "Mock" };
    const view = within(show(answer));
    expect(view.getByTestId("answer-positions").textContent).toBe("Positionen 1368.00 und 4700.00");
    expect(view.getByTestId("answer-editions").textContent).toBe("Fassung 1. Januar 2026 → Fassung 1. Juli 2026");
    expect(view.getByTestId("answer-search-way").textContent).toBe("Einfache Suche, 10 Passagen, keine Nachsuche");
    expect(view.getByTestId("answer-mode").textContent).toBe("Mock");
    expect(view.getByTestId("answer-model").textContent).toBe("ohne Modell");
  });

  it("keeps only identifiers and numbers in its collapsed details", () => {
    const answer = FIXTURES["test-pair-b"][1];
    const container = show(answer);
    const details = within(container).getByTestId("answer-details") as HTMLDetailsElement;
    expect(details.open).toBe(false);
    expect(within(details).getByTestId("detail-answer-id").textContent).toBe(answer.answer_id);
    expect(within(details).getByTestId("detail-revision").textContent).toBe("2");
    const approvals = expectedApprovals(answer);
    expect(approvals.length).toBeGreaterThan(0);
    for (const id of approvals) expect(within(details).getByTestId("detail-approvals").textContent).toContain(id);
    const ranks = within(details).getAllByTestId("detail-rank").map((li) => li.textContent);
    expect(ranks).toEqual(answer.search.runs.flatMap((run) => run.ranks.map((r) => `${r.rank}. ${r.passage_id}`)));
    expect(details.textContent).not.toMatch(/Kandidat|offen|gesperrt|blockiert/i);
  });

  it("explains the words a layperson cannot know at the word itself, one press away, and leaves every text as the server gave it", () => {
    const answer = FIXTURES["real-pair-a"][1];
    const container = show(answer);
    const said = container.textContent;
    check(container, answer);
    const terms = () => Array.from(container.querySelectorAll<HTMLElement>('[data-testid="term"]'));
    expect(new Set(terms().map((t) => t.dataset.term))).toEqual(new Set(["Auftragstaxe", "Evaluation", "transAL-2", "Freigabebogen"]));
    // only in the lines the code writes: no quote of the BAG carries one
    for (const term of terms()) expect(term.closest('[data-testid="commentary-text"], [data-testid="commentary-line"], [data-testid="source"]')).toBeNull();
    expect(container.querySelector('[data-testid="term-note"]')).toBeNull();
    for (const term of ["Auftragstaxe", "Evaluation", "transAL-2", "Freigabebogen"] as const) {
      const word = terms().find((t) => t.dataset.term === term)!;
      expect(word.getAttribute("aria-expanded")).toBe("false");
      fireEvent.click(word);
      const notes = container.querySelectorAll('[data-testid="term-note"]');
      expect(Array.from(notes).map((n) => n.textContent)).toEqual([TERMS[term]]);
      expect([word.getAttribute("aria-expanded"), word.getAttribute("aria-controls")]).toEqual(["true", notes[0].id]);
      expect(word.parentElement!.nextElementSibling).toBe(notes[0]);
      fireEvent.click(word);
    }
    expect(container.textContent).toBe(said);
  });

  it("opens one explanation of a line at a time", () => {
    const line = within(show(FIXTURES["real-pair-a"][1]).querySelector('[data-form="evaluation"]') as HTMLElement);
    fireEvent.click(line.getByRole("button", { name: "Evaluation" }));
    fireEvent.click(line.getByRole("button", { name: "transAL-2" }));
    expect(line.getAllByTestId("term-note").map((n) => n.textContent)).toEqual([TERMS["transAL-2"]]);
  });

  it("shows each official value in navy mono with the version and hash chips of its frozen records under «Belege»", () => {
    for (const name of ["test-4700.00", "test-1012.00"]) {
      const answer = FIXTURES[name][1];
      const value = answer.positions[0].elements.find((e) => e.kind === "value") as { frozen: { edition: string; version: number; record_hash: string }[] };
      expect(value.frozen.map((f) => f.edition)).toEqual(["2026-01-01", "2026-07-01"]);
      const card = show(answer).querySelector('[data-kind="value"]') as HTMLElement;
      expect(card.querySelectorAll('[data-testid="value-values"] .value-certified')).toHaveLength(2);
      const chips = Array.from(card.querySelectorAll<HTMLElement>('[data-testid="frozen-record"]'));
      expect(chips.map((c) => [c.dataset.edition, c.dataset.version, c.dataset.hash])).toEqual(
        value.frozen.map((f) => [f.edition, String(f.version), f.record_hash]),
      );
      for (const [i, chip] of chips.entries()) {
        expect(chip.querySelector(".chip-version")?.textContent).toBe("v" + value.frozen[i].version);
        expect(chip.textContent).toContain(value.frozen[i].record_hash.slice(0, 12) + "…");
      }
    }
  });

  it("shows a missing brief's pair notice with its own fixed text", () => {
    const answer = FIXTURES["missing-position"][1];
    const cards = readCards(show(answer));
    expect(cards.filter((c) => c.block === "pair").map((c) => c.text)).toEqual([NOTICES.pair_missing]);
    const wrong = structuredClone(answer) as unknown as EvidenceAnswer;
    (wrong.pair!.elements[0] as { text: string }).text = NOTICES.pair_withheld;
    expect(parseEvidenceAnswer(wrong)).toBeNull();
  });

  it("shows a stale comparison as its one notice and nothing else", () => {
    const answer = FIXTURES["stale-comparison"][0];
    const container = show(answer);
    const cards = readCards(container);
    expect(cards.map((c) => [c.block, c.kind])).toEqual([["answer", "notice"]]);
    expect(cards[0].text).toContain(NOTICES.comparison_stale);
    expect(container.querySelectorAll('[data-testid="block"]')).toHaveLength(0);
  });
});

describe("the drawer of an evidence source", () => {
  const SOURCE: SourceRef = {
    kind: "full_list_xlsx",
    label: "Analysenliste (Arbeitsmappe)",
    edition: "2026-07-01",
    document_sha256: "0b0730ee89f6758236dd11e7bf92598cb4d5055b1034cbca9511e080f9591454",
    mode: "cells",
    page: null,
    find: [],
    occurrence: null,
    position: "4700.00",
    cells: ["B1007", "D1007"],
    bag_url: "https://www.bag.admin.ch/x.xlsx",
  };

  afterEach(() => vi.unstubAllGlobals());

  it("opens the workbook row with the listed cells marked, under fixed labels only", async () => {
    const asked: string[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string) => {
        asked.push(url);
        const cells = ["B1007", "C1007", "D1007"].map((cell) => ({ column: cell[0], cell, raw: "x", contract_value: null }));
        return { ok: true, status: 200, json: async () => ({ sha256: SOURCE.document_sha256, edition: "2026-07-01", sheet: "Deutsch", position: "4700.00", row: 1007, cells }) };
      }),
    );
    render(<EvidenceSourceViewer source={SOURCE} onClose={() => undefined} />);
    await screen.findByTestId("cell-view");
    expect(asked).toEqual(["/api/analyst/sources/" + SOURCE.document_sha256 + "/cells?position=4700.00&cell=B1007&cell=D1007"]);
    expect(screen.getByTestId("viewer-label").textContent).toBe("Analysenliste (Arbeitsmappe), Fassung 1. Juli 2026");
    expect(screen.getByTestId("cell-B1007").getAttribute("data-marked")).toBe("true");
    expect(screen.getByTestId("cell-C1007").getAttribute("data-marked")).toBe("false");
    expect(screen.getByTestId("cell-D1007").getAttribute("data-marked")).toBe("true");
    expect(screen.getByRole("link", { name: "BAG-Original (bag.admin.ch)" }).getAttribute("href")).toBe(SOURCE.bag_url);
  });

  it("says «mit Fussnote» behind the page of a footnote quoted with its sentence, and nowhere else", () => {
    const [sentence, note] = ["2026-07-01/p5/s2.4/2", "2026-07-01/p5/s2.4/fn3"].map((passage_id) => ({ passage_id }));
    expect(footnoteWords([sentence, note])).toEqual([null, "mit Fussnote 3"]);
    expect([footnoteWords([sentence]), footnoteWords([note]), footnoteWords([])]).toEqual([[null], [null], []]);
    const said = Object.entries(FIXTURES).filter(([, answers]) => {
      return (show(answers[1] ?? answers[0]).textContent ?? "").includes("mit Fussnote");
    });
    expect(said.map(([name]) => name)).toEqual(["changed-1374.00", "changed-1718.10", "changed-1749.00"]);
  });

  it("asks for the page with the text and its occurrence, and shows only a fixed title on failure", async () => {
    const asked: string[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string) => {
        asked.push(url);
        return { ok: false, status: 409, json: async () => ({ title: "Der Kommentar lügt", status: 409, detail: "Der Grund ist die Teuerung." }) };
      }),
    );
    const text: SourceRef = { ...SOURCE, kind: "commentary_pdf", label: "Kommentar des BAG (PDF)", mode: "text", page: 7, find: ["Satz."], occurrence: 1, position: null, cells: [] };
    render(<EvidenceSourceViewer source={text} onClose={() => undefined} />);
    const error = await screen.findByTestId("viewer-error");
    const query = new URL(asked[0], "http://console").searchParams;
    expect(asked[0]).toContain("/pages/7?");
    expect([query.get("mode"), query.getAll("find"), query.get("occurrence")]).toEqual(["text", ["Satz."], "1"]);
    expect(error.textContent).toBe("Gespeicherter Stand passt nicht");
  });
});

/* ---------------------------------------------------------------------------------------------
 * The product page's flow, with the API stubbed
 * ------------------------------------------------------------------------------------------- */

type Reply = { ok: boolean; status: number; body: unknown };
interface Pending {
  url: string;
  body: unknown;
  resolve: (reply: Reply) => void;
}

/** A fetch whose answers the test gives one by one; the comparison list is answered at once. */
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

const asMock = (r: RecordedAnswer, id?: string) => ({ ...clone(r), mode: "Mock", ...(id ? { answer_id: id } : {}) });

async function askFor(label: string) {
  fireEvent.change(screen.getByLabelText("Frage"), { target: { value: label } });
  fireEvent.click(screen.getByTestId("ask"));
}

async function next(pending: Pending[], url: RegExp): Promise<Pending> {
  await waitFor(() => expect(pending.some((p) => url.test(p.url))).toBe(true));
  const at = pending.findIndex((p) => url.test(p.url));
  return pending.splice(at, 1)[0];
}

describe("the product page", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("shows revision 1 at once, then revision 2 of the same answer", async () => {
    const { pending, all } = api();
    const [first, second] = FIXTURES["test-pair-a"];
    render(<ChangeAnalystPage />);
    await waitFor(() => expect(screen.getByTestId("ask")).toBeEnabled());
    await askFor("pair-a");
    const answer = await next(pending, /evidence-answers$/);
    expect(answer.body).toEqual({ comparison: COMPARISON, positions: ["4700.00", "1368.00"] });
    await act(async () => answer.resolve({ ok: true, status: 200, body: asMock(first) }));
    await waitFor(() => expect(screen.getByTestId("evidence-answer").getAttribute("data-revision")).toBe("1"));
    expect(mismatches(readCards(screen.getByTestId("evidence-answer")), expectedCards(first))).toEqual([]);
    const search = await next(pending, /\/search$/);
    expect(search.url).toBe("/api/analyst/evidence-answers/" + first.answer_id + "/search");
    await act(async () => search.resolve({ ok: true, status: 200, body: asMock(second) }));
    await waitFor(() => expect(screen.getByTestId("evidence-answer").getAttribute("data-revision")).toBe("2"));
    expect(mismatches(readCards(screen.getByTestId("evidence-answer")), expectedCards(second))).toEqual([]);
    expect(all.filter((u) => /agent-runs|health|provider/.test(u))).toEqual([]);
  });

  it("drops a revision 2 of another answer and a late answer of an earlier question", async () => {
    const { pending } = api();
    render(<ChangeAnalystPage />);
    await waitFor(() => expect(screen.getByTestId("ask")).toBeEnabled());

    await askFor("pair-a");
    const [a1, a2] = FIXTURES["test-pair-a"];
    await act(async () => (await next(pending, /evidence-answers$/)).resolve({ ok: true, status: 200, body: asMock(a1) }));
    const lateSearch = await next(pending, /\/search$/);

    // a new question: the answer on screen goes, and the earlier question's search is dropped
    await askFor("4700.00");
    expect(screen.queryByTestId("evidence-answer")).toBeNull();
    const [b1] = FIXTURES["test-4700.00"];
    await act(async () => (await next(pending, /evidence-answers$/)).resolve({ ok: true, status: 200, body: asMock(b1) }));
    await waitFor(() => expect(screen.getByTestId("evidence-answer").getAttribute("data-answer-id")).toBe(b1.answer_id));
    await act(async () => lateSearch.resolve({ ok: true, status: 200, body: asMock(a2) }));
    expect(screen.getByTestId("evidence-answer").getAttribute("data-answer-id")).toBe(b1.answer_id);
    expect(screen.getByTestId("answer-positions").textContent).toBe("Position 4700.00");

    // a revision 2 under another ID is not this answer's
    const [, b2] = FIXTURES["test-4700.00"];
    const other = await next(pending, /\/search$/);
    await act(async () => other.resolve({ ok: true, status: 200, body: asMock(b2, "ea-ffffffffffffffff") }));
    expect(screen.getByTestId("evidence-answer").getAttribute("data-revision")).toBe("1");
  });

  describe("goes to what came of a question by itself", () => {
    const into = vi.fn();
    const scrolled = Element.prototype.scrollIntoView;
    beforeEach(() => {
      into.mockClear();
      Element.prototype.scrollIntoView = function (this: Element, options) {
        into(this, options);
      };
    });
    afterEach(() => {
      Element.prototype.scrollIntoView = scrolled;
    });

    it("once per question, with the first revision; the search, the order, the notes and the check of the list never scroll", async () => {
      const { pending } = api();
      const [first, second] = FIXTURES["test-pair-a"];
      render(<ChangeAnalystPage />);
      await waitFor(() => expect(screen.getByTestId("ask")).toBeEnabled());
      fireEvent.change(screen.getByLabelText("Frage"), { target: { value: "4700.00" } });
      fireEvent.click(screen.getByTestId("way-agent"));
      fireEvent.click(screen.getByTestId("way-einfach"));
      fireEvent.click(screen.getByTestId("order-modell"));
      expect(into).not.toHaveBeenCalled(); // choosing is not asking
      for (let question = 1; question <= 2; question++) {
        screen.getByTestId("ask").focus();
        await askFor("pair-a"); // the second time the same question, and so an answer of the same ID
        expect(into).toHaveBeenCalledTimes(question - 1); // nothing came of it yet
        await act(async () => (await next(pending, /evidence-answers$/)).resolve({ ok: true, status: 200, body: asMock(first) }));
        const answer = await screen.findByTestId("evidence-answer");
        expect(into).toHaveBeenCalledTimes(question);
        const [target, options] = into.mock.calls[question - 1];
        expect(options).toEqual({ block: "start" }); // no smooth scrolling
        // the lines above the answer come into view with it
        expect(target.contains(screen.getByTestId("order-origin"))).toBe(true);
        expect(target.nextElementSibling).toBe(answer);
        expect(document.activeElement).toBe(screen.getByTestId("ask"));

        await act(async () => (await next(pending, /\/search$/)).resolve({ ok: true, status: 200, body: asMock(second) }));
        await waitFor(() => expect(answer.getAttribute("data-revision")).toBe("2"));
        for (const late of [/\/order$/, /\/reading-notes\?/, /\/list-check\?/]) {
          await act(async () => (await next(pending, late)).resolve({ ok: false, status: 503, body: null }));
        }
        await waitFor(() => expect(screen.getByTestId("answer-phase").getAttribute("data-phase")).toBe("done"));
        expect(screen.getByTestId("order-failure")).toBeInTheDocument();
        expect(into).toHaveBeenCalledTimes(question);
      }
      fireEvent.change(screen.getByLabelText("Frage"), { target: { value: "pair-b" } });
      fireEvent.click(screen.getByTestId("way-agent"));
      expect(into).toHaveBeenCalledTimes(2);
    });

    it("to the reason where there is no answer, each time it is asked", async () => {
      const { pending } = api();
      render(<ChangeAnalystPage />);
      await waitFor(() => expect(screen.getByTestId("ask")).toBeEnabled());
      for (let question = 1; question <= 2; question++) {
        await askFor("1368.00");
        await act(async () => (await next(pending, /evidence-answers$/)).resolve({ ok: false, status: 503, body: null }));
        const failure = await screen.findByTestId("answer-failure");
        expect(into).toHaveBeenCalledTimes(question);
        expect(into).toHaveBeenLastCalledWith(failure, { block: "start" });
      }
    });
  });

  it("shows only the fixed title of a failed request, never the service's own text", async () => {
    const { pending } = api();
    render(<ChangeAnalystPage />);
    await waitFor(() => expect(screen.getByTestId("ask")).toBeEnabled());
    await askFor("1368.00");
    const sentence = "Der Tarif steigt, weil das Labor es verlangt hat.";
    await act(async () =>
      (await next(pending, /evidence-answers$/)).resolve({ ok: false, status: 503, body: { title: sentence, status: 503, detail: sentence } }),
    );
    const failure = await screen.findByTestId("answer-failure");
    expect(failure.textContent).toBe("Analyst-Dienst nicht bereit");
    expect(document.body.textContent).not.toContain(sentence);
  });

  it("shows a fixed notice in place of a response that is not an evidence answer to the question", async () => {
    const { pending } = api();
    render(<ChangeAnalystPage />);
    await waitFor(() => expect(screen.getByTestId("ask")).toBeEnabled());
    await askFor("1745.00");
    const wrong = { ...asMock(FIXTURES["test-1745.00"][0]), answer: "Der Grund ist die Teuerung." };
    await act(async () => (await next(pending, /evidence-answers$/)).resolve({ ok: true, status: 200, body: wrong }));
    expect((await screen.findByTestId("answer-failure")).textContent).toMatch(/^Antwort nicht lesbar/);
    expect(document.body.textContent).not.toContain("Teuerung");

    // an answer to another question (pair A asked, 1012.00 answered) is not shown either
    await askFor("pair-a");
    await act(async () =>
      (await next(pending, /evidence-answers$/)).resolve({ ok: true, status: 200, body: asMock(FIXTURES["test-1012.00"][0]) }),
    );
    expect((await screen.findByTestId("answer-failure")).textContent).toMatch(/^Antwort nicht lesbar/);
    expect(screen.queryByTestId("evidence-answer")).toBeNull();
  });
});
