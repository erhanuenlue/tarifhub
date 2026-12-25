import { cleanup, render, within } from "@testing-library/react";

import { EvidenceAnswerView } from "@/components/analyst/EvidenceAnswerView";
import { parseEvidenceAnswer } from "@/lib/evidence";

import { evidenceFixtures, expectedCards, mismatches, openAll, readCards, type RecordedAnswer } from "../evidence-expect";

/**
 * The short statements at the top of an answer (Erhan's sheet and message of 25 December 2026): what restricts one stands in
 * the same element and in sight, whatever is closed; the schema refuses an answer in which the two have come apart; and
 * position numbers are shown as a set, never one against another. The answers are the recorded ones of the real API.
 */
const FIXTURES = evidenceFixtures();
const CHANGED = Object.entries(FIXTURES).filter(([name]) => name.startsWith("changed-"));
type Json = Record<string, unknown>;
type Statement = Json & { form: string; text: string };

const copy = (name: string): RecordedAnswer => structuredClone(FIXTURES["changed-" + name][1]);
const said = (answer: RecordedAnswer, form: string) => answer.overview!.statements.find((s) => s.form === form) as Statement;
const element = (answer: RecordedAnswer, wanted: Json) =>
  answer.positions[0].elements.find((e) => Object.entries(wanted).every(([k, v]) => e[k] === v)) as Json;

function show(answer: unknown): HTMLElement {
  const parsed = parseEvidenceAnswer(answer);
  if (!parsed) throw new Error("the answer does not parse");
  return render(<EvidenceAnswerView answer={parsed} onOpen={() => undefined} />).container;
}

describe("a statement and what restricts it", () => {
  // the part taken away or spoiled, and the answer it is taken from
  const APART: [string, string, (a: RecordedAnswer) => void][] = [
    ["the sentence on PlGF without the limitation", "1474.10", (a) => delete element(a, { form: "list_text_below" }).list_text],
    ["the limitation without its mark", "1474.10", (a) => delete element(a, { form: "list_text_below" }).form],
    ["another text than the list's below it", "1474.10", (a) => ((element(a, { form: "list_text_below" }).list_text as Json).text = "Nur für Spitäler.")],
    ["the sentence away from the card of that text", "1474.10", (a) => a.positions[0].elements.push(...a.positions[0].elements.splice(2, 1))],
    ["the editorial note without the line on the files", "1653.00", (a) => delete element(a, { role: "redaktionell" }).note],
    ["that line under another role", "1653.00", (a) => Object.assign(element(a, { role: "redaktionell" }), { role: "beschreibung", role_heading: "So beschreibt der Kommentar die Änderung" })],
    ["a conditional rule as a general one", "6206.56", (a) => (said(a, "reference_edition").text = said(a, "reference_edition").text.replace(" für die Hochdurchsatz-Sequenzierung", ""))],
    ["a conditional rule as a general one, without items", "6204.56", (a) => (said(a, "reference_edition").text = said(a, "reference_edition").text.replace(" für die Hochdurchsatz-Sequenzierung", ""))],
    ["a general rule as a conditional one", "6299.61", (a) => (said(a, "reference_edition").text = said(a, "reference_edition").text.replace("Pratiques» ab", "Pratiques» für die Hochdurchsatz-Sequenzierung ab"))],
    ["the note under another statement", "6299.61", (a) => {
      said(a, "reference_edition").note = said(a, "sr_number").note;
      delete said(a, "sr_number").note;
    }],
    ["the note twice", "6299.61", (a) => {
      const { code, text, sources } = said(a, "sr_number").note as Json;
      a.positions[0].elements.push({ kind: "notice", code, text, sources, heading: "Hinweis zu den Dateien des BAG", position: "6299.61", column: null, reference: null, check: null, check_text: null });
    }],
    ["the earlier edition alone", "6299.61", (a) => delete said(a, "reference_edition").after],
    ["the two editions exchanged", "6299.61", (a) => Object.assign(said(a, "reference_edition"), { before: said(a, "reference_edition").after, after: said(a, "reference_edition").before })],
    ["another item than the card's", "6279.56", (a) => (said(a, "sr_number").text = said(a, "sr_number").text.replace("Ziffer 2", "Ziffer 3"))],
    ["a statement without the approval of its form", "4707.10", (a) => delete said(a, "cumulation_limit").form_approval],
    ["another percentage than the table's", "1374.00", (a) => (said(a, "percent_of_commentary").text = said(a, "percent_of_commentary").text.replace("um 10 %", "um 20 %"))],
    ["a rounded value that is not the published one", "1374.00", (a) => (said(a, "percent_of_commentary").text = said(a, "percent_of_commentary").text.replace("gerundet 11.8", "gerundet 11.7"))],
    ["a condition of a new position called computed", "1779.00", (a) => (said(a, "new_position_columns").label = "berechnet")],
    ["a cell of the row without its place", "1779.00", (a) => delete (element(a, { kind: "new" }).cells as Json[])[0].source],
  ];

  it.each(APART)("refuses %s", (_, name, spoil) => {
    expect(parseEvidenceAnswer(copy(name))).not.toBeNull();
    const answer = copy(name);
    spoil(answer);
    expect(parseEvidenceAnswer(answer)).toBeNull();
  });

  it("stands in one element, all of it in sight with every closed part closed and with every one open", () => {
    const units: [string, string, string[]][] = [
      ["1474.10", '[data-kind="commentary"]:has([data-testid="list-text"])', [
        "Die Position 1474.10 kann nicht mehr für PlGF zu Lasten der OKP verrechnet werden.",
        "Genauer steht es in der Analysenliste, Spalte «Limitationen»:",
        "Nicht zur Bestimmung des Placental Growth Factors (PlGF) zum Screening auf Präeklampsie im ersten Trimester bei asymptomatischen Schwangeren.",
      ]],
      ["1779.00", '[data-kind="commentary"]:nth-of-type(4)', ["Die Position 1779.00 ist nicht kumulierbar mit der Position 1777.00", "Sie ist auch nicht mit der Position 1474.10"]],
      ["6206.56", '[data-form="reference_edition"]', ["für die Hochdurchsatz-Sequenzierung ab dem 1. Juli 2026 (Bemerkungen, Ziffer 1)", "Dezember 2014", "Version 2 vom Januar 2026, Kapitel 4 bis 8"]],
      ["6299.61", '[data-form="sr_number"]', ["SR 811.11 statt SR 11.11.", "Das Änderungsdokument des BAG druckt hier noch die alte Angabe SR 11.11."]],
      ["1653.00", '[data-role="redaktionell"]', ["Sie wurde vereinheitlicht.", "Diese Anpassung betrifft nur das Inhaltsverzeichnis im PDF der Liste."]],
    ];
    for (const [name, selector, parts] of units) {
      const container = show(FIXTURES["changed-" + name][1]);
      const [unit, ...others] = Array.from(container.querySelectorAll<HTMLElement>(selector));
      expect(others, name).toEqual([]);
      for (const state of ["closed", "open"]) {
        for (const part of parts) {
          const holder = Array.from(unit.querySelectorAll("p, blockquote, dd")).find((e) => e.textContent?.includes(part));
          expect(holder, `${name}: ${part}`).toBeDefined();
          expect(holder!.closest("details"), `${name}, ${state}: ${part}`).toBeNull();
        }
        openAll(container);
      }
      cleanup();
    }
  });

  it("shows what changes in substance first and sets the corrections apart", () => {
    const view = within(show(FIXTURES["changed-6279.56"][1]));
    const forms = (root: HTMLElement) => Array.from(root.querySelectorAll('[data-kind="statement"]')).map((s) => s.getAttribute("data-form"));
    expect(forms(view.getByTestId("overview"))).toEqual(["value_unchanged", "reference_edition", "sr_number", "spelling_workbook_only"]);
    expect(forms(view.getByTestId("overview-editorial"))).toEqual(["sr_number", "spelling_workbook_only"]);
    expect(within(show(FIXTURES["changed-1474.10"][1])).queryByTestId("overview-editorial")).toBeNull();
  });
});

describe("position numbers are a set", () => {
  const NUMBER = /\d{4}\.\d{2}/g;
  const PAIRED = /\d{4}\.\d{2}[^\n]{0,60}?(?:→|wird durch|statt|anstelle)[^\n]{0,60}?\d{4}\.\d{2}/;

  it("shows new, unchanged and removed numbers under their heading, with no number set against another", () => {
    const view = within(show(FIXTURES["changed-1474.10"][1]));
    expect(view.getByTestId("sets-heading").textContent).toBe("Nicht kumulierbar mit");
    expect(view.getAllByTestId("set-line").map((l) => l.textContent)).toEqual(["Neu1779.00", "Unverändert1525.00, 1526.00", "Entferntkeine"]);
    for (const [name, answers] of CHANGED) expect(show(answers[1]).textContent, name).not.toMatch(PAIRED);
  });

  it("shows any two lists by what was done to them, and refuses sets that the two cells do not give", () => {
    const pool = Array.from({ length: 24 }, (_, i) => `${1500 + i}.00`);
    const list = (codes: string[]) => (codes.length ? "Nicht kumulierbar mit " + (codes.length > 1 ? codes.slice(0, -1).join(", ") + " und " : "") + codes.at(-1) : "");
    for (let i = 0; i < 40; i += 1) {
      // sizes in turn: kept, added, removed; the later list in another order
      const [k, a, r] = [i % 5, (i * 3) % 4, (i * 7) % 3];
      if (!(k + a) && !(k + r)) continue;
      const [kept, added, removed] = [pool.slice(0, k), pool.slice(5, 5 + a), pool.slice(10, 10 + r)];
      const answer = copy("1474.10");
      answer.overview!.statements = answer.overview!.statements.filter((s) => s.column !== "Kumulierbarkeit");
      const card = element(answer, { column: "Kumulierbarkeit" });
      Object.assign(card, {
        from_text: list([...kept, ...removed]),
        to_text: list([...added, ...kept].reverse()),
        difference: { state: "sets", runs: [], text: null, label: "berechnet", sets: { heading: "Nicht kumulierbar mit", added, kept, removed } },
      });
      const container = show(answer);
      const lines = within(container).getAllByTestId("set-line").map((l) => l.textContent!.match(NUMBER) ?? []);
      expect(lines).toEqual([added, kept, removed].map((codes) => codes));
      expect(container.textContent).not.toMatch(PAIRED);
      const sets = (card.difference as { sets: Record<string, string[]> }).sets;
      for (const [from, to] of [["added", "kept"], ["kept", "removed"], ["removed", "added"]]) {
        if (!sets[from].length) continue;
        const spoiled = structuredClone(answer);
        const other = (element(spoiled, { column: "Kumulierbarkeit" }).difference as { sets: Record<string, string[]> }).sets;
        other[to].push(other[from].pop()!); // a kept number shown as new, and so on
        expect(parseEvidenceAnswer(spoiled)).toBeNull();
      }
      cleanup();
    }
  });

  it("refuses a set on a cell that says anything else than a list", () => {
    for (const text of ["Nur kumulierbar mit 1525.00 und 1526.00", "Nicht kumulierbar mit 1525.00 bis 1526.00", "Nicht kumulierbar mit 1525.00, 1526.00 und Kapitel B2", "1525.00, 1526.00"]) {
      const answer = copy("1474.10");
      element(answer, { column: "Kumulierbarkeit" }).from_text = text;
      expect(parseEvidenceAnswer(answer), text).toBeNull();
    }
  });

  it("refuses a run of words that holds a position number", () => {
    for (const runs of [[{ before: "1526.00", after: "1779.00" }], [{ before: "", after: ", 1779.00" }], [{ before: "1525.0", after: "" }]]) {
      const answer = copy("1474.10");
      answer.overview!.statements = answer.overview!.statements.filter((s) => s.column !== "Kumulierbarkeit");
      Object.assign(element(answer, { column: "Kumulierbarkeit" }), { difference: { state: "runs", runs, text: null, label: "berechnet" } });
      expect(parseEvidenceAnswer(answer)).toBeNull();
    }
  });
});

describe("a card shows the one changed item", () => {
  it("open before and after, and both whole texts one click away", () => {
    for (const name of ["6206.56", "6279.56", "6299.61", "6107.35", "6500.50"]) {
      const answer = FIXTURES["changed-" + name][1];
      const view = within(show(answer));
      const cards = answer.positions[0].elements.filter((e) => e.item);
      expect(cards.length, name).toBeGreaterThan(0);
      const whole = view.getAllByTestId("whole-texts");
      expect(whole).toHaveLength(cards.length);
      cards.forEach((e, i) => {
        const item = e.item as { number: string; before: string; after: string };
        expect(view.getAllByTestId("item-from")[i].textContent).toBe(item.before);
        expect(view.getAllByTestId("item-to")[i].textContent).toBe(item.after);
        expect(item.before.startsWith(item.number + ".") && item.after.startsWith(item.number + ".")).toBe(true);
        expect(whole[i]).not.toHaveAttribute("open");
        expect(within(whole[i]).getByTestId("text-from").textContent).toBe(e.from_text);
        expect(within(whole[i]).getByTestId("text-to").textContent).toBe(e.to_text);
        expect(whole[i].compareDocumentPosition(view.getAllByTestId("text-difference")[i]) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
      });
      cleanup();
    }
    const plain = within(show(FIXTURES["changed-6204.56"][1])); // a cell without numbered items stays as it was
    expect(plain.queryByTestId("whole-texts")).toBeNull();
    expect(plain.getByTestId("text-from").closest("details")).toBeNull();
  });

  // Erhan's sentences, word for word: one beside a single open item, the other where both whole texts stand open
  const ITEM_OPEN =
    "Der Wortlaut unterscheidet sich an mehreren Stellen: oben steht nur die geänderte Ziffer, der ganze Text beider Fassungen lässt sich dort aufklappen";
  const WHOLE_OPEN = "Der Wortlaut unterscheidet sich an mehreren Stellen: beide Fassungen stehen oben ganz";

  it("says beside a single item that the whole texts are closed, and only where they stand open that they do", () => {
    const seen = { [ITEM_OPEN]: 0, [WHOLE_OPEN]: 0 };
    for (const [name, [, answer]] of CHANGED) {
      for (const card of show(answer).querySelectorAll<HTMLElement>('[data-testid="card"][data-kind="text"]')) {
        const text = within(card).queryByTestId("text-difference-statement")?.textContent;
        if (text !== ITEM_OPEN && text !== WHOLE_OPEN) continue;
        seen[text] += 1;
        const closed = within(card).getByTestId("text-from").closest("details");
        expect(closed !== null && !closed.open, name).toBe(text === ITEM_OPEN);
        expect(within(card).queryByTestId("item-from") !== null, name).toBe(text === ITEM_OPEN);
      }
      cleanup();
    }
    expect(seen[ITEM_OPEN]).toBeGreaterThan(0);
    expect(seen[WHOLE_OPEN]).toBeGreaterThan(0);
  });

  it("refuses either sentence in the place of the other", () => {
    const difference = (name: string) => {
      const answer = copy(name);
      return [answer, element(answer, { kind: "text", column: "Bemerkungen" }).difference as Json] as const;
    };
    const [, single] = difference("6206.56");
    const [, whole] = difference("6204.56");
    expect([single.text, whole.text]).toEqual([ITEM_OPEN, WHOLE_OPEN]);
    for (const [name, other] of [["6206.56", whole], ["6204.56", single]] as const) {
      const [answer, held] = difference(name);
      expect(parseEvidenceAnswer(answer), name).not.toBeNull();
      Object.assign(held, { state: other.state, text: other.text });
      expect(parseEvidenceAnswer(answer), name).toBeNull();
    }
  });
});

describe("a new position", () => {
  it("shows its conditions verbatim with their cells in sight, and every other filled cell of its row closed with its place", () => {
    const answer = FIXTURES["changed-1779.00"][1];
    const container = show(answer);
    const top = Array.from(container.querySelectorAll<HTMLElement>('[data-form="new_position_columns"]')).map((e) => within(e));
    expect(top.map((s) => s.getByTestId("statement-heading").textContent)).toEqual(["Limitation", "Kumulierbarkeit", "Bemerkungen"]);
    expect(top.map((s) => s.getByTestId("source").textContent)).toEqual(["I555", "K555", "J555"].map((c) => `Analysenliste (Arbeitsmappe), 1. Juli 2026, Zelle ${c}`));
    expect(top.every((s) => s.getByTestId("source").closest("details") === null)).toBe(true);
    const cells = element(structuredClone(answer), { kind: "new" }).cells as { column: string; cell: string; text: string }[];
    const row = within(container).getByTestId("row-cells");
    expect(row).not.toHaveAttribute("open");
    const shown = within(row).getAllByTestId("row-cell");
    expect(shown.map((c) => [c.querySelector("dt")?.textContent, c.querySelector("dd")?.textContent, within(c).getByTestId("source").getAttribute("aria-label")])).toEqual(
      cells.map((c) => [c.column, c.text, `${c.column}: Analysenliste (Arbeitsmappe), 1. Juli 2026, Zelle ${c.cell}`]),
    );
    expect(cells).toHaveLength(39);
    expect(cells.map((c) => c.column)).not.toContain("letzte Änderung (Datum)"); // its cell is empty: it is not mentioned
    expect(container.textContent).not.toContain("letzte Änderung (Datum)");
  });
});

it("notices a restriction that has slipped into a closed part or behind its statement", () => {
  const answer = FIXTURES["changed-1474.10"][1];
  const container = show(answer);
  expect(mismatches(readCards(container), expectedCards(answer))).toEqual([]);
  const part = container.querySelector('[data-testid="list-text"]')!;
  const closed = document.createElement("details");
  part.replaceWith(closed);
  closed.append(part);
  expect(mismatches(readCards(container), expectedCards(answer)).join()).toContain("not in sight");
});
