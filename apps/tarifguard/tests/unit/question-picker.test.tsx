import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { readFileSync } from "node:fs";
import path from "node:path";

import ChangeAnalystPage from "@/app/change-analyst/alle-aenderungen/page";
import { QuestionPicker } from "@/components/analyst/QuestionPicker";
import { parseQuestionList, type QuestionList, searchQuestions, SELECTIONS, shortDesignation } from "@/lib/evidence";

/**
 * The list of every changed position below the six prepared questions: recorded from the real API
 * (tests/fixtures/evidence-questions.json), searched by number or designation, grouped by what changed, with
 * the note on 6299.50 beside it and in its place when the search names that position.
 */
const RECORDED = JSON.parse(readFileSync(path.join(__dirname, "../fixtures/evidence-questions.json"), "utf8")) as QuestionList;
const NOTE =
  "6299.50 ist nicht unter den 174 Änderungen, weil in beiden Excel-Dateien schon SR 811.11 steht (Zellen I1227 und I1228). " +
  "Korrigiert wurde nur das PDF der Liste: im Januar SR 11.11 (Seite 874), im Juli SR 811.11 (Seite 881).";
const LINE = "Der Suchentscheid ist an sechs Fragen gemessen, die Reihenfolge des Modells an drei davon geprüft. Diese Frage gehört nicht dazu.";
const codes = (groups: QuestionList["groups"]) => groups.flatMap((g) => g.positions.map((p) => p.code));

describe("the list of changed positions", () => {
  it("is refused with an unknown field, a position in no group or a note without its files", () => {
    expect(parseQuestionList(RECORDED)?.count).toBe(174);
    expect(parseQuestionList({ ...RECORDED, extra: 1 })).toBeNull();
    expect(parseQuestionList({ ...RECORDED, count: 175 })).toBeNull();
    expect(parseQuestionList({ ...RECORDED, note: { ...RECORDED.note, sources: [] } })).toBeNull();
    expect(parseQuestionList({ ...RECORDED, note: null })).not.toBeNull();
  });

  it("is searched by number and by the words of the designation, in any case and order", () => {
    expect(codes(searchQuestions(RECORDED, ""))).toHaveLength(174);
    expect(codes(searchQuestions(RECORDED, "6203.56"))).toEqual(["6203.56"]);
    expect(codes(searchQuestions(RECORDED, " tsh  THYREOTROPIN "))).toEqual(["1718.10"]);
    expect(codes(searchQuestions(RECORDED, "häufige Analysen"))).toEqual([]);
  });

  function show(onPick = vi.fn(), onOpen = vi.fn()) {
    render(<QuestionPicker list={RECORDED} picked={null} onPick={onPick} onOpen={onOpen} lookUp={vi.fn(() => new Promise(() => undefined))} />);
    return { onPick, onOpen, search: (value: string) => fireEvent.change(screen.getByTestId("picker-search"), { target: { value } }) };
  }

  it("names every group by what changed and gives each control a label", () => {
    show();
    const list = screen.getByLabelText("Geänderte Position");
    expect(screen.getByLabelText("Nummer oder Bezeichnung suchen")).toBe(screen.getByTestId("picker-search"));
    const groups = Array.from(list.querySelectorAll("optgroup")).map((g) => g.label);
    expect(groups[0]).toBe("Neu in der Liste (1)");
    expect(groups).toContain("Tarif gesenkt, umsatzstärkste Analysen (10)");
    expect(groups.join()).not.toContain("häufig");
    expect(list.querySelectorAll("optgroup option")).toHaveLength(174);
    // no position looks chosen before the reader chose one
    expect((list as HTMLSelectElement).value).toBe("");
    expect(Math.max(...Array.from(list.querySelectorAll("option")).map((o) => o.textContent!.length))).toBeLessThan(105);
    expect(screen.getByTestId("picker-count").textContent).toBe("174 Positionen");
  });

  it("shows the note on 6299.50 under the list, and instead of an empty one when the search names it", () => {
    const { onOpen, search } = show();
    expect(screen.getByTestId("picker-list")).toBeTruthy();
    expect(within(screen.getByTestId("picker-note")).getByText(NOTE)).toBeTruthy();
    search("6299.50");
    expect(screen.queryByTestId("picker-list")).toBeNull();
    expect(screen.queryByTestId("picker-empty")).toBeNull();
    const links = within(screen.getByTestId("picker-note")).getAllByTestId("source");
    expect(links.map((l) => l.textContent)).toEqual([
      "Analysenliste (PDF), 1. Januar 2026, S. 874", "Analysenliste (PDF), 1. Juli 2026, S. 881",
      "Analysenliste (Arbeitsmappe), 1. Januar 2026, Zelle I1227", "Analysenliste (Arbeitsmappe), 1. Juli 2026, Zelle I1228",
    ]);
    fireEvent.click(links[0]);
    expect(onOpen).toHaveBeenCalledWith(RECORDED.note!.sources[0]);
    search("9999");
    expect(screen.getByTestId("picker-empty").textContent).toBe("Keine der 174 geänderten Positionen passt zu «9999».");
    expect(screen.getByTestId("picker-count").textContent).toBe("0 von 174 Positionen");
  });

  it("takes the only hit, or the number written out, with Enter, and nothing else", () => {
    const { onPick, search } = show();
    const enter = () => fireEvent.keyDown(screen.getByTestId("picker-search"), { key: "Enter" });
    search("62");
    enter();
    expect(onPick).not.toHaveBeenCalled();
    search("thyreotropin");
    enter();
    expect(onPick).toHaveBeenLastCalledWith("1718.10");
    search("1006.00");
    enter();
    expect(onPick).toHaveBeenLastCalledWith("1006.00");
  });

  it("cuts a long designation at a word", () => {
    const long = "Seltene genetische Krankheiten (Orphan Disease) welche folgende Kriterien aufweisen: a. Genbasierte Prävalenz";
    expect(shortDesignation(long)).toBe("Seltene genetische Krankheiten (Orphan Disease) welche folgende Kriterien aufweisen: a. …");
    expect(shortDesignation("Ferritin")).toBe("Ferritin");
  });
});

describe("the list on the product page", () => {
  afterEach(() => vi.unstubAllGlobals());
  const KEY = RECORDED.comparison_key;

  const comparison = (comparison_key: string, to_edition: string) => ({
    comparison_key, from_edition: "2026-01-01", to_edition, created_at: "", job_id: "", summary: {}, current: true,
  });

  function page(questions: { ok: boolean; status: number; body: unknown }, comparisons = [comparison(KEY, "2026-07-01")]) {
    const posted: { url: string; body: unknown }[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn((url: string, init?: RequestInit) => {
        if (init?.method === "POST") {
          posted.push({ url, body: JSON.parse(String(init.body)) });
          return new Promise(() => undefined);
        }
        const reply = url.endsWith("/questions")
          ? questions
          : { ok: true, status: 200, body: comparisons };
        return Promise.resolve({ ok: reply.ok, status: reply.status, json: async () => reply.body });
      }),
    );
    render(<ChangeAnalystPage />);
    return posted;
  }

  it("names a comparison by its two editions, and by its short code as well only where another has the same two", async () => {
    const names = () => Array.from((screen.getByLabelText("Vorbereiteter Vergleich") as HTMLSelectElement).options).map((o) => o.textContent);
    const [july, january] = ["1. Januar 2026 → 1. Juli 2026", "1. Januar 2026 → 1. Januar 2027"];
    const other = "0123456789abcdef".repeat(4);
    page({ ok: true, status: 200, body: RECORDED });
    await waitFor(() => expect(names()).toEqual([july]));
    cleanup();
    page({ ok: true, status: 200, body: RECORDED }, [comparison(KEY, "2026-07-01"), comparison(other, "2027-01-01")]);
    await waitFor(() => expect(names()).toEqual([july, january]));
    cleanup();
    page({ ok: true, status: 200, body: RECORDED }, [comparison(KEY, "2026-07-01"), comparison(other, "2026-07-01"), comparison("f".repeat(64), "2027-01-01")]);
    await waitFor(() => expect(names()).toEqual([`${july} · ${KEY.slice(0, 8)}`, `${july} · 01234567`, january]));
  });

  it("has the way and the button directly below the question, and says what is asked and of what list", async () => {
    page({ ok: true, status: 200, body: RECORDED });
    const list = await screen.findByTestId("picker-list");
    const question = screen.getByLabelText("Frage");
    const inOrder = [question, screen.getByTestId("search-way"), screen.getByTestId("ask"), list, screen.getByTestId("order-way")];
    for (const [i, element] of inOrder.slice(1).entries()) {
      expect(inOrder[i].compareDocumentPosition(element) & Node.DOCUMENT_POSITION_FOLLOWING, String(i)).toBeTruthy();
    }
    expect(question).toHaveAccessibleName("Frage");
    expect(question).toHaveAccessibleDescription("Was hat sich geändert, und warum?");
    expect(question.closest("label")?.firstElementChild?.textContent).toBe("Frage: Was hat sich geändert, und warum?");
    expect(SELECTIONS.map((s) => [s.id, s.label])).toEqual([
      ["pair-a", "4700.00 Auftragstaxe + 1368.00 Neugeborenen-Screening"],
      ["pair-b", "1012.00 ABO/RH1 (D)-Antigen, Kontrolle + 1745.00 Verträglichkeitsprobe nach Type and Screen"],
      ["4700.00", "4700.00 Auftragstaxe"],
      ["1368.00", "1368.00 Neugeborenen-Screening"],
      ["1012.00", "1012.00 ABO/RH1 (D)-Antigen, Kontrolle"],
      ["1745.00", "1745.00 Verträglichkeitsprobe nach Type and Screen"],
    ]);
    expect(screen.getByRole("heading", { level: 1 }).nextElementSibling?.textContent).toBe(
      "Die Analysenliste sagt, welche Laboranalysen die Grundversicherung bezahlt und wie viel ein Labor dafür höchstens verrechnen darf. Was hat sich zwischen zwei Fassungen geändert, und was sagt der Kommentar des Bundesamts für Gesundheit (BAG) dazu? Die Antwort zeigt die amtlichen Werte, die Texte beider Fassungen und freigegebene Sätze des Kommentars. Jeder Beleg öffnet sein Original an der markierten Stelle.",
    );
  });

  it("keeps the six questions first, asks a listed position and says that the model steps are not measured on it", async () => {
    const posted = page({ ok: true, status: 200, body: RECORDED });
    const list = await screen.findByTestId("picker-list");
    const question = screen.getByLabelText("Frage") as HTMLSelectElement;
    const options = () => Array.from(question.options).map((o) => [o.value, o.textContent]);
    const six = SELECTIONS.map((s) => [s.id, s.label]);
    expect(options()).toEqual(six);
    expect(question.compareDocumentPosition(list) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(screen.queryByTestId("not-measured")).toBeNull();

    fireEvent.change(list, { target: { value: "6203.56" } });
    expect(options()).toEqual([["6203.56", "6203.56 (aus der Liste)"], ...six]);
    expect(question.value).toBe("6203.56");
    const line = screen.getByTestId("not-measured");
    expect(line.textContent).toBe(LINE);
    expect(line.compareDocumentPosition(screen.getByTestId("ask")) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy(); // read before asking
    // the two model steps stay on offer
    expect(screen.getByTestId("way-agent")).toBeEnabled();
    expect(screen.getByTestId("order-modell")).toBeEnabled();
    await act(async () => void fireEvent.click(screen.getByTestId("ask")));
    await waitFor(() => expect(posted).toEqual([{ url: "/api/analyst/evidence-answers", body: { comparison: KEY, positions: ["6203.56"] } }]));

    // one of the six again, and a listed position that is one of the six
    fireEvent.change(question, { target: { value: "pair-b" } });
    expect(options()).toEqual(six);
    expect(screen.queryByTestId("not-measured")).toBeNull();
    fireEvent.change(list, { target: { value: "4700.00" } });
    expect([question.value, options().length]).toEqual(["4700.00", 6]);
    expect(screen.queryByTestId("not-measured")).toBeNull();
  });

  it("shows only a fixed line where the list cannot be read, and the six questions stay", async () => {
    page({ ok: true, status: 200, body: { ...RECORDED, count: 3 } });
    expect((await screen.findByTestId("picker-failure")).textContent).toBe("Liste der geänderten Positionen: nicht lesbar, sie wird nicht gezeigt");
    expect((screen.getByLabelText("Frage") as HTMLSelectElement).options).toHaveLength(6);
    expect(screen.getByTestId("ask")).toBeEnabled();
  });
});
