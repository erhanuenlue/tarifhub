import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { readFileSync } from "node:fs";
import path from "node:path";

import { QuestionPicker } from "@/components/analyst/QuestionPicker";
import type { QuestionList } from "@/lib/evidence";
import { type ListCheck, notComparedAll, parseListCheck } from "@/lib/list-check";

/**
 * A position number that is not among the changed ones, typed into the search field: what the official files prove of it stands
 * directly below the count. The responses are recorded from the real API (tests/fixtures/position-lookup.json); the texts are the
 * ones Erhan confirmed on 25 December 2026, written here again.
 */
const read = (name: string) => JSON.parse(readFileSync(path.join(__dirname, "../fixtures", name), "utf8"));
const LIST = read("evidence-questions.json") as QuestionList;
const { body } = read("list-check.json") as { body: Omit<ListCheck, "comparison_key"> };
const RECORDED = read("position-lookup.json") as { status: Record<string, ListCheck["status"][number]>; positions: Record<string, ListCheck["positions"][number]> };
const KEY = LIST.comparison_key;
const found = (position: string): ListCheck => ({ ...body, comparison_key: KEY, status: [RECORDED.status[position]], positions: [RECORDED.positions[position]] });
const UNCHANGED =
  "1021.00 Albumin: keine Änderung zwischen den Fassungen vom 1. Januar 2026 und vom 1. Juli 2026. Der Tarif beträgt in beiden 2.3 Taxpunkte.";
const SCOPE = "Verglichen wurden die ganze Zeile der Excel-Datei und der ganze Eintrag im PDF, in beiden Fassungen.";
const NOWHERE = "1999.00 steht in keiner der beiden Fassungen der Analysenliste (1. Januar 2026 und 1. Juli 2026). Bitte prüfe die Nummer.";
const BOTH = "in keiner der beiden Fassungen der Analysenliste (1. Januar 2026 und 1. Juli 2026) eine Position";
const pdf = (page: number, of: string) => `Analysenliste (PDF), 1. ${of} 2026, S. ${page}`;
const cell = (ref: string, of: string) => `Analysenliste (Arbeitsmappe), 1. ${of} 2026, Zelle ${ref}`;
/** The four numbers a file prints without their being a position: the sentence and the links, January before July. */
const PRINTED: [string, string, string[]][] = [
  ["2520.00", `2520.00 ist ${BOTH}. Im PDF steht «2520.00» als Taxpunkte bei 6400.66 und 6401.66.`, [pdf(909, "Januar"), pdf(917, "Januar"), pdf(916, "Juli"), pdf(924, "Juli")]],
  ["2610.00", `2610.00 ist ${BOTH}. Im PDF steht «2610.00» als Taxpunkte bei 6230.60.`, [pdf(715, "Januar"), pdf(716, "Juli")]],
  ["6225.56", `6225.56 ist ${BOTH}. In der Excel-Datei steht «6225.56» in der Spalte «Limitationen» von 6225.60, im PDF nicht.`, [cell("I1083", "Januar"), cell("I1084", "Juli")]],
  ["6230.61", `6230.61 ist ${BOTH}. In der Excel-Datei steht «6230.61» in der Spalte «Kumulierbarkeit» von 6232.56, im PDF nicht.`, [cell("K1091", "Januar"), cell("K1092", "Juli")]],
];
const NOT_PROVEN = "TarifHub kann nicht belegen, ob sich bei 1000.00 zwischen den beiden Fassungen etwas geändert hat.";
const FAILED = "1000.00 konnte gerade nicht nachgeschlagen werden. Bitte gib die Nummer nochmals ein.";
/** A readable response that says this state of the number and shows nothing. */
const says = (position: string, state: string) =>
  ({ ...found("1999.00"), status: [{ ...RECORDED.status["1999.00"], position, state }], positions: [{ position, state: "nicht verglichen", columns: [] }] }) as ListCheck;

describe("the status of a number in the response", () => {
  const spoiled = (change: (check: ListCheck) => void, position = "1021.00") => {
    const copy = structuredClone(found(position));
    change(copy);
    return parseListCheck(copy, KEY, [position]);
  };

  it("is refused when it claims what it does not prove", () => {
    expect(spoiled(() => undefined)?.status[0].state).toBe("unverändert");
    for (const change of [
      (c) => c.status[0].sources.pop(), // three of the four files
      (c) => (c.status[0].sources[2] = c.status[0].sources[0]), // January twice
      (c) => (c.from_edition = "2025-07-01"), // another edition than the files are of
      (c) => (c.status[0].tax_points = null),
      (c) => (c.status[0].designation = null),
      (c) => ((c.status[0].state as string) = "gleich"),
      (c) => Object.assign(c.status[0], { extra: 1 }),
      (c) => Object.assign(c, { status: undefined }),
    ] as ((c: ListCheck) => void)[]) {
      expect(spoiled(change)).toBeNull();
    }
    for (const state of ["nicht in der Liste", "nicht prüfbar", "offen"] as const) {
      expect(spoiled((c) => (c.status[0].state = state), "1999.00")?.status[0].state).toBe(state);
      expect(spoiled((c) => Object.assign(c.status[0], { state, sources: found("1021.00").status[0].sources }), "1999.00")).toBeNull(); // a place of what is not proven
    }
  });

  it("is refused when it calls a number no position and does not open each place in both editions", () => {
    for (const [position] of PRINTED) {
      expect(spoiled(() => undefined, position)?.status[0].state).toBe("keine Position");
      const wrong: ((c: ListCheck) => void)[] = [
        (c) => c.status[0].sources.pop(), // July is missing
        (c) => c.status[0].sources.reverse(), // July before January
        (c) => c.status[0].sources.push(c.status[0].sources[0]),
        (c) => (c.status[0].sources = []),
        (c) => (c.status[0].stands_at = null),
        (c) => (c.status[0].state = "offen"),
        (c) => (c.status[0].stands_at!.positions = []),
        (c) => (c.status[0].stands_at!.positions = [position]), // at itself
        (c) => (c.status[0].stands_at!.positions = ["6400.66", "6401.66", "6402.66"]),
        (c) => (c.status[0].stands_at!.positions = ["6400.66", "6400.66"]),
        (c) => (c.status[0].stands_at!.column = c.status[0].stands_at!.column === "TP" ? "Bemerkungen" : "TP"), // the other file
        (c) => (c.status[0].designation = "Albumin"),
        (c) => (c.status[0].tax_points = "2.3"),
        (c) => (c.from_edition = "2025-07-01"),
      ];
      for (const change of wrong) expect(spoiled(change, position), `${position}: ${change}`).toBeNull();
    }
    expect(spoiled((c) => (c.status[0].stands_at = { positions: ["6230.60"], column: "TP" }))).toBeNull(); // an unchanged position is one
    expect(spoiled((c) => (c.status[0].sources[0].find = ["2610.0"]), "2610.00")).toBeNull(); // another number marked
    expect(spoiled((c) => (c.status[0].sources[0].position = "6225.61"), "6225.56")).toBeNull(); // another row opened
  });
});

describe("a number typed into the search field", () => {
  function show(answer: (position: string) => Promise<ListCheck> = async (p) => found(p)) {
    const lookUp = vi.fn(answer);
    const onOpen = vi.fn();
    const onPick = vi.fn();
    render(<QuestionPicker list={LIST} picked={null} onPick={onPick} onOpen={onOpen} lookUp={lookUp} />);
    const search = async (value: string) => act(async () => void fireEvent.change(screen.getByTestId("picker-search"), { target: { value } }));
    return { lookUp, onOpen, onPick, search };
  }
  const status = () => screen.getByTestId("list-status");
  const lines = () => Array.from(status().querySelectorAll(":scope > p:not([data-testid])")).map((p) => p.textContent);

  it("is looked up only when it is complete and not among the changed ones", async () => {
    const { lookUp, onPick, search } = show();
    for (const value of ["", "1", "1021", "1021.", "1021.0", "1021.000", "1021.00 Albumin", "Albumin", "1006.00", "4700.00", "1779.00", "6299.50"]) {
      await search(value);
      expect(screen.queryByTestId("list-status")).toBeNull();
    }
    expect(lookUp).not.toHaveBeenCalled();
    await search(" 1021.00 ");
    expect(lookUp.mock.calls).toEqual([["1021.00"]]);
    fireEvent.keyDown(screen.getByTestId("picker-search"), { key: "Enter" });
    expect(onPick).not.toHaveBeenCalled();
    // the note on the one changed in the PDF alone speaks for itself
    await search("6299.50");
    expect(screen.getByTestId("picker-note")).toBeTruthy();
    expect(screen.queryByTestId("list-status")).toBeNull();
  });

  it("is unchanged: the sentence, what was compared, and the four places, right below the count; the lines around it stay", async () => {
    const { onOpen, search } = show();
    await search("1021.00");
    expect(status().dataset.state).toBe("unverändert");
    expect(lines()).toEqual([UNCHANGED, SCOPE]);
    expect(screen.getByTestId("picker-count").nextElementSibling).toBe(status());
    expect(screen.getByTestId("picker-count").textContent).toBe("0 von 174 Positionen");
    expect(status().nextElementSibling!.textContent).toBe("Keine der 174 geänderten Positionen passt zu «1021.00».");
    const links = within(status()).getAllByTestId("source");
    expect(links.map((l) => l.textContent)).toEqual([
      "Analysenliste (Arbeitsmappe), 1. Januar 2026, Zellen C13, D13", "Analysenliste (PDF), 1. Januar 2026, S. 76",
      "Analysenliste (Arbeitsmappe), 1. Juli 2026, Zellen C13, D13", "Analysenliste (PDF), 1. Juli 2026, S. 76",
    ]);
    fireEvent.click(links[3]);
    expect(onOpen).toHaveBeenCalledWith(RECORDED.status["1021.00"].sources[3]);
    expect(screen.queryByTestId("list-notices")).toBeNull();
  });

  it("stands with the notice where the two files of July differ", async () => {
    const { search } = show();
    await search("3451.00");
    const notice = within(status()).getByTestId("list-notices");
    expect(within(notice).getByRole("heading").textContent).toBe("Excel-Datei und PDF sind hier nicht wortgleich");
    expect(within(notice).getAllByTestId("list-where").slice(0, 2).map((w) => w.textContent)).toEqual(["Excel-Datei, Zelle H905", "PDF, Seite 1282"]);
  });

  it("is in no file, or could not be checked: one sentence and no source", async () => {
    const { search } = show(async (p) => (p === "1999.00" ? found(p) : { ...found("1999.00"), status: [{ ...RECORDED.status["1999.00"], position: p, state: "nicht prüfbar" }] }));
    await search("1999.00");
    expect(lines()).toEqual([NOWHERE]);
    await search("1000.00");
    expect(lines()).toEqual(["1000.00 konnte nicht geprüft werden, weil eine der amtlichen Dateien nicht lesbar ist."]);
    expect(within(status()).queryByTestId("source")).toBeNull();
    expect(within(status()).queryByTestId("list-notices")).toBeNull(); // «nicht verglichen» is no second sentence
  });

  it("keeps the notice of July where January could not be read: the two files of July were compared", async () => {
    const { search } = show(async (p) => ({ ...found(p), status: [{ ...RECORDED.status["1999.00"], position: p, state: "nicht prüfbar" }] }));
    await search("3451.00");
    expect(lines()).toEqual(["3451.00 konnte nicht geprüft werden, weil eine der amtlichen Dateien nicht lesbar ist."]);
    expect(within(status()).getByTestId("list-notices")).toBeTruthy();
  });

  it.each(PRINTED)("%s is no position: the sentence says where the files print it, and its links open there", async (position, sentence, links) => {
    const { onOpen, search } = show();
    await search(position);
    expect(status().dataset.state).toBe("keine Position");
    expect(lines()).toEqual([sentence]); // and no line on what was compared
    const shown = within(status()).getAllByTestId("source");
    expect(shown.map((l) => l.textContent)).toEqual(links);
    shown.forEach((l) => fireEvent.click(l));
    expect(onOpen.mock.calls.map(([source]) => source)).toEqual(RECORDED.status[position].sources);
    expect(screen.queryByTestId("list-notices")).toBeNull();
    expect(screen.getByTestId("picker-empty").textContent).toBe(`Keine der 174 geänderten Positionen passt zu «${position}».`);
  });

  it("is not proven: one sentence and no source", async () => {
    const { search } = show(async (p) => says(p, "offen"));
    await search("1000.00");
    expect(lines()).toEqual([NOT_PROVEN]);
    expect(within(status()).queryByTestId("source")).toBeNull();
  });

  it("says that a request failed, never what the files prove, and asks again when the number is typed again", async () => {
    let up = false;
    const { lookUp, search } = show(async (p) => (up ? says(p, "nicht in der Liste") : notComparedAll(KEY, [p])));
    await search("1000.00");
    expect(lines()).toEqual([FAILED]);
    expect(status().dataset.state).toBe("");
    expect(within(status()).queryByTestId("source")).toBeNull();
    expect(within(status()).queryByTestId("list-notices")).toBeNull();
    up = true;
    await search("1000.0");
    expect(screen.queryByTestId("list-status")).toBeNull();
    await search("1000.00");
    expect(lookUp).toHaveBeenCalledTimes(2);
    expect(lines()).toEqual(["1000.00 steht in keiner der beiden Fassungen der Analysenliste (1. Januar 2026 und 1. Juli 2026). Bitte prüfe die Nummer."]);
  });

  it("never says after a readable response that the request failed, and leaves the place empty where no sentence is confirmed", async () => {
    const states = ["nicht in der Liste", "nicht prüfbar", "offen", "geändert", "neu", "gestrichen", "nur im PDF geändert"];
    const { search } = show(async (p) => says(p, states[Number(p.slice(-1))]));
    for (const [i, state] of states.entries()) {
      await search(`1000.0${i}`);
      expect(status().dataset.state).toBe(state);
      expect(status().textContent).not.toContain("konnte gerade nicht");
      expect(status().textContent === "").toBe(i > 2);
    }
  });

  it("says that it looks the number up, and drops a late response of an earlier one", async () => {
    const waiting: Record<string, (check: ListCheck) => void> = {};
    const { search } = show((p) => new Promise((resolve) => (waiting[p] = resolve)));
    await search("1021.00");
    expect(lines()).toEqual(["1021.00 wird in den amtlichen Dateien nachgeschlagen…"]);
    await search("1999.00");
    await act(async () => waiting["1021.00"](found("1021.00")));
    expect(lines()).toEqual(["1999.00 wird in den amtlichen Dateien nachgeschlagen…"]);
    await act(async () => waiting["1999.00"](found("1999.00")));
    expect(lines()).toEqual([NOWHERE]);
    expect(within(status()).getByRole("status").textContent).toBe(NOWHERE); // a screen reader hears it
  });
});
