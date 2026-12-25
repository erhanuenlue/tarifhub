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
    expect(spoiled((c) => (c.status[0].sources = found("1021.00").status[0].sources), "1999.00")).toBeNull(); // a place of what is in no file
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

  it("leaves the place empty where no sentence is confirmed: another state, and a request that failed", async () => {
    const { search } = show(async (p) => (p === "2610.00" ? found(p) : notComparedAll(KEY, [p])));
    for (const position of ["2610.00", "1000.00"]) {
      await search(position);
      expect(status().textContent).toBe("");
      expect(screen.getByTestId("picker-empty").textContent).toBe(`Keine der 174 geänderten Positionen passt zu «${position}».`);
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
