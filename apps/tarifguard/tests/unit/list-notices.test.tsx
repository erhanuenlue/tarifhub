import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { readFileSync } from "node:fs";
import path from "node:path";

import ChangeAnalystPage from "@/app/change-analyst/alle-aenderungen/page";
import { GeneralChangeView } from "@/components/analyst/GeneralChangeView";
import { ListNotices } from "@/components/analyst/ListNotices";
import { type ListCheck, notComparedAll, parseListCheck } from "@/lib/list-check";

/**
 * Where the BAG's Excel file and its PDF of the July list do not say the same, below the answer, and the one general change
 * below the list of positions. The data are recorded from the real API (tests/fixtures/list-check.json); the texts are the ones
 * Erhan confirmed on 25 December 2026, written here again.
 */
const read = (name: string) => JSON.parse(readFileSync(path.join(__dirname, "../fixtures", name), "utf8"));
const RECORDED = read("list-check.json") as { body: Omit<ListCheck, "comparison_key">; positions: Record<string, ListCheck["positions"][number]> };
const KEY = read("evidence-questions.json").comparison_key as string;
const body = (...asked: string[]): ListCheck => ({ ...RECORDED.body, comparison_key: KEY, positions: asked.map((p) => RECORDED.positions[p]) });
const HEADING = "Excel-Datei und PDF sind hier nicht wortgleich";
const sentence = (column: string) =>
  `In der Fassung vom 1. Juli 2026 ist der Wortlaut der Spalte «${column}» in der Excel-Datei und im PDF nicht gleich. ` +
  "TarifHub zeigt beide Stellen und entscheidet nicht, welche gilt.";
const SCOPE =
  "Verglichen werden der Tarif und acht Textspalten, nicht die Ja/Nein-Spalten. Leerzeichen, Satzzeichen sowie Gross- und " +
  "Kleinschreibung zählen nicht als Unterschied.";
const FAILED = (position: string) => `Excel-Datei und PDF der Position ${position} konnten nicht verglichen werden.`;

const text = (el: Element) => el.textContent!.replace(/\s+/g, " ").trim();
const marked = (el: Element) => Array.from(el.querySelectorAll("mark")).map((m) => m.textContent);

function notices(check: ListCheck, onOpen = vi.fn()) {
  render(<ListNotices check={check} onOpen={onOpen} />);
  return onOpen;
}

describe("the response", () => {
  it("is refused when it is for another comparison or other positions, or says something it cannot say", () => {
    const good = body("1779.00");
    expect(parseListCheck(good, KEY, ["1779.00"])?.positions).toHaveLength(1);
    expect(parseListCheck(good, "0".repeat(64), ["1779.00"])).toBeNull();
    expect(parseListCheck(good, KEY, ["1006.00"])).toBeNull();
    expect(parseListCheck(good, KEY, [])).toBeNull();
    expect(parseListCheck({ ...good, extra: 1 }, KEY, ["1779.00"])).toBeNull();
    expect(parseListCheck(undefined, KEY, ["1779.00"])).toBeNull();
    const spoiled = (change: (p: ListCheck["positions"][number]) => void) => {
      const copy = structuredClone(good);
      change(copy.positions[0]);
      return parseListCheck(copy, KEY, ["1779.00"]);
    };
    expect(spoiled(() => undefined)).not.toBeNull();
    expect(spoiled((p) => (p.state = "nicht verglichen"))).toBeNull(); // it was not compared, and yet it differs
    expect(spoiled((p) => (p.columns[0].column = "Hausbesuch"))).toBeNull(); // no column that is compared
    expect(spoiled((p) => (p.columns[0].pdf.text = "Immunoassay"))).toBeNull(); // the parts are not the text
    expect(spoiled((p) => (p.columns[0].pdf.places = []))).toBeNull(); // no place
    expect(spoiled((p) => (p.columns[0].pdf.places[0].source = p.columns[0].workbook.places[0].source))).toBeNull();
    expect(spoiled((p) => p.columns[0].pdf.places[0].windows[0].forEach((x) => (x.text = "ELISA")))).toBeNull(); // words the text does not hold
  });
});

describe("the notice below the answer", () => {
  it("stands nowhere where the two files say the same", () => {
    for (const asked of [["4700.00"], ["1368.00"], ["1012.00"], ["1745.00"], ["1368.00", "4700.00"], ["1012.00", "1745.00"]]) {
      const { container, unmount } = render(<ListNotices check={body(...asked)} onOpen={vi.fn()} />);
      expect(container.innerHTML).toBe("");
      unmount();
    }
  });

  it("shows one column with both places, each with its source, and the differing words marked as such", () => {
    const onOpen = notices(body("1779.00"));
    const section = screen.getByRole("region", { name: HEADING });
    expect(section).toBe(screen.getByTestId("list-notices"));
    expect(within(section).getAllByRole("heading").map(text)).toEqual([HEADING]);
    const column = within(section).getByTestId("list-column");
    expect(text(column)).toContain(sentence("Analysentechnik"));
    const places = within(column).getAllByTestId("list-place");
    expect(places.map((p) => [p.dataset.file, text(within(p).getByTestId("list-where")), text(within(p).getByTestId("list-excerpt")), marked(p)])).toEqual([
      ["workbook", "Excel-Datei, Zelle E555", "Immunoassay", ["Immunoassay"]],
      ["pdf", "PDF, Seite 622", "Immunassay", ["Immunassay"]],
    ]);
    const links = within(column).getAllByTestId("source");
    expect(links.map((l) => l.textContent)).toEqual(["Analysenliste (Arbeitsmappe), 1. Juli 2026, Zelle E555", "Analysenliste (PDF), 1. Juli 2026, S. 622"]);
    fireEvent.click(links[1]);
    expect(onOpen).toHaveBeenCalledWith(RECORDED.positions["1779.00"].columns[0].pdf.places[0].source);
    // marked by more than colour
    const mark = section.querySelector("mark")!;
    expect(mark.className).toContain("underline");
    expect(mark.className).toContain("font-semibold");
    expect(text(within(section).getByTestId("list-scope"))).toBe(SCOPE);
    expect(section.className).not.toMatch(/warning|error|blocked/);
    expect(section.querySelector('[role="alert"]')).toBeNull();
  });

  it("cuts a long text around the place with «…» and holds both whole texts closed", () => {
    notices(body("1762.00"));
    const [book, pdf] = screen.getAllByTestId("list-excerpt");
    expect(text(book)).toBe(
      "1. Bei Durchführung durch Fachärzte und Fachärztinnen mit eidgenössischem … 4 FMedV durchgeführt werden. 2. Darf die Position nur …",
    );
    expect(marked(book)).toEqual(["1.", "2."]);
    expect(marked(pdf)).toEqual(["c."]);
    const whole = screen.getByTestId("list-whole") as HTMLDetailsElement;
    expect(whole.open).toBe(false);
    expect(whole.querySelector("summary")!.textContent).toBe("Beide Texte ganz anzeigen");
    const { workbook, pdf: printed } = RECORDED.positions["1762.00"].columns[0];
    expect(within(whole).getAllByTestId("list-text").map((t) => t.textContent)).toEqual([workbook.text, printed.text]);
  });

  it("shows two columns of one position below each other", () => {
    notices(body("6299.61"));
    expect(screen.getAllByTestId("list-column").map((c) => c.dataset.column)).toEqual(["Bezeichnung", "Bemerkungen"]);
    expect(screen.getAllByRole("heading").map(text)).toEqual([HEADING, HEADING]);
    expect(screen.getAllByTestId("list-scope")).toHaveLength(1);
    // the whole text runs over a page break, and says so
    const whole = screen.getAllByTestId("list-whole").map((w) => within(w).getAllByTestId("list-where").map(text));
    expect(whole[1][1]).toBe("PDF, Seite 895 und 896");
  });

  it("stands per position with a pair, each under its number", () => {
    notices(body("1779.00", "1368.00", "1653.00"));
    expect(screen.getAllByTestId("list-position").map((p) => [p.dataset.position, text(within(p).getAllByRole("heading")[0])])).toEqual([
      ["1779.00", "1779.00"], ["1653.00", "1653.00"],
    ]);
  });

  it("says that a position could not be compared, never that the files differ or nothing at all", () => {
    notices(notComparedAll(KEY, ["6206.56"]));
    const section = screen.getByRole("region", { name: FAILED("6206.56") });
    expect(text(section)).toBe(FAILED("6206.56"));
    expect(screen.queryByRole("heading")).toBeNull();
  });
});

describe("the general change", () => {
  it("stands closed with its sentence, both wordings, what the BAG says, and a source each", () => {
    const onOpen = vi.fn();
    render(<GeneralChangeView change={RECORDED.body.general_change!} onOpen={onOpen} />);
    const part = screen.getByTestId("general-change") as HTMLDetailsElement;
    expect([part.tagName, part.open, part.querySelector("summary")!.textContent]).toEqual([
      "DETAILS", false, "Auch geändert: ein Verweis in den Einleitenden Bemerkungen der Liste",
    ]);
    expect(Array.from(part.querySelectorAll("p:not([data-testid=sources])")).map(text)).toEqual([
      "Dieser Verweis gehört zu keiner Position und zählt darum nicht zu den 174 geänderten Positionen.",
      "Fassung 1. Januar 2026 (PDF, Seite 4): «Einzig für das ärztliche Praxislaboratorium kann für gewisse, in der Analysenliste bezeichnete Analysen, ein Tarif nach den Artikeln 46 und 48 KVG festgesetzt werden (Art. 52 Abs. 3 KVG).»",
      "Fassung 1. Juli 2026 (PDF, Seite 4): «Einzig für das ärztliche Praxislaboratorium kann für gewisse, in der Analysenliste bezeichnete Analysen, ein Tarif nach Artikel 46 KVG festgesetzt werden (Art. 52 Abs. 3 KVG).»",
      "Kommentar des BAG, Abschnitt 4.2, Seite 8: «In diesem Rahmen wurde Artikel 48 KVG aufgehoben. Der entsprechende Verweis in Artikel 28 Absatz 3 KLV und in der AL muss demzufolge angepasst werden.»",
    ]);
    const links = within(part).getAllByTestId("source");
    expect(links.map((l) => l.textContent)).toEqual([
      "Analysenliste (PDF), 1. Januar 2026, S. 4", "Analysenliste (PDF), 1. Juli 2026, S. 4", "Kommentar des BAG (PDF), 1. Juli 2026, S. 8",
    ]);
    fireEvent.click(links[2]);
    expect(onOpen).toHaveBeenCalledWith(RECORDED.body.general_change!.commentary.source);
  });
});

describe("on the product page", () => {
  afterEach(() => vi.unstubAllGlobals());
  const answers = Object.fromEntries(["1779.00", "1762.00"].map((p) => [p, read(`evidence/changed-${p}.json`)]));
  type Reply = { status?: number; body?: unknown };

  /** The page over recorded responses; `check` answers what the list check is asked, and may keep it waiting. */
  function page(check: (asked: string[]) => Reply | Promise<Reply>) {
    const asked: string[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string, init?: RequestInit) => {
        const reply = async (): Promise<Reply> => {
          if (url.includes("/list-check")) {
            asked.push(url);
            return check(new URL(url, "http://x").searchParams.getAll("position"));
          }
          if (url.endsWith("/questions")) return { body: read("evidence-questions.json") };
          if (url.endsWith("/comparisons")) return { body: [{ comparison_key: KEY, from_edition: "2026-01-01", to_edition: "2026-07-01", created_at: "", job_id: "", summary: {}, current: true }] };
          if (url.endsWith("/evidence-answers")) return { body: answers[JSON.parse(String(init!.body)).positions[0]][0] };
          const position = Object.keys(answers).find((p) => url.includes(answers[p][0].answer_id))!;
          return { body: answers[position][1] };
        };
        const { status = 200, body: held } = await reply();
        return { ok: status < 400, status, json: async () => held };
      }),
    );
    render(<ChangeAnalystPage />);
    return asked;
  }
  async function ask(position: string) {
    fireEvent.change(await screen.findByTestId("picker-list"), { target: { value: position } });
    await act(async () => void fireEvent.click(screen.getByTestId("ask")));
  }
  const done = () => waitFor(() => expect(screen.getByTestId("answer-phase").dataset.phase).toBe("done"));

  it("asks for the general change with the list, outside the picker, and for a position after its answer, which never waits", async () => {
    let release: (reply: Reply) => void = () => undefined;
    const asked = page((positions) => (positions.length ? new Promise((resolve) => (release = resolve)) : { body: body() }));
    const general = await screen.findByTestId("general-change");
    expect(screen.getByTestId("picker").contains(general)).toBe(false);
    expect(screen.getByTestId("picker").compareDocumentPosition(general) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(asked).toEqual([`/api/analyst/comparisons/${KEY}/list-check`]);

    await ask("1779.00");
    await done(); // the search too: only the check is still out
    expect(screen.getByTestId("evidence-answer").dataset.revision).toBe("2");
    expect(screen.queryByTestId("list-notices")).toBeNull();
    const before = screen.getByTestId("evidence-answer").innerHTML;
    expect(asked[1]).toBe(`/api/analyst/comparisons/${KEY}/list-check?position=1779.00`);
    await act(async () => release({ body: body("1779.00") }));
    const section = await screen.findByTestId("list-notices");
    const answer = screen.getByTestId("evidence-answer");
    expect(answer.contains(section)).toBe(false);
    expect(answer.compareDocumentPosition(section) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(answer.innerHTML).toBe(before);
  });

  it("takes the general change away when a later request finds it no longer printed, and keeps it when one fails", async () => {
    let reply: Reply = { status: 503, body: {} };
    page((positions) => (positions.length ? reply : { body: body() }));
    await screen.findByTestId("general-change");
    const type = async (value: string) => act(async () => void fireEvent.change(screen.getByTestId("picker-search"), { target: { value } }));
    await type("1021.00");
    expect(screen.getByTestId("general-change")).toBeTruthy(); // nothing was learned of it
    expect(text(screen.getByTestId("list-status"))).toBe("1021.00 konnte gerade nicht nachgeschlagen werden. Bitte gib die Nummer nochmals ein.");
    reply = { body: { schema: "list-check/1" } }; // one that cannot be read
    await type("1021.01");
    expect(text(screen.getByTestId("list-status"))).toBe("1021.01 konnte gerade nicht nachgeschlagen werden. Bitte gib die Nummer nochmals ein.");
    reply = { body: { ...body(), general_change: null, status: [], positions: [{ position: "1999.00", state: "nicht verglichen", columns: [] }] } };
    await type("1999.00");
    expect(screen.queryByTestId("general-change")).toBeNull();
    await type("");
    reply = { body: body("1779.00") };
    await ask("1779.00");
    await done();
    expect(await screen.findByTestId("general-change")).toBeTruthy(); // and it is back with the file
  });

  it.each([
    ["fails", { status: 503, body: {} }],
    ["is not readable", { body: undefined }],
  ])("keeps the general change a later request brought when the first request is slow and %s", async (_, late) => {
    let release: (reply: Reply) => void = () => undefined;
    page((positions) => (positions.length ? { body: { ...body(), positions: [{ position: positions[0], state: "nicht verglichen", columns: [] }] } } : new Promise((resolve) => (release = resolve))));
    fireEvent.change(await screen.findByTestId("picker-search"), { target: { value: "1999.00" } });
    const general = await screen.findByTestId("general-change");
    await act(async () => release(late));
    expect(screen.queryByTestId("general-change")).toBe(general);
  });

  it("drops the check of an earlier question", async () => {
    const waiting: Record<string, (reply: Reply) => void> = {};
    page((positions) => (positions.length ? new Promise((resolve) => (waiting[positions[0]] = resolve)) : { body: body() }));
    await ask("1779.00");
    await done();
    await ask("1762.00");
    await done();
    await act(async () => waiting["1779.00"]({ body: body("1779.00") }));
    expect(screen.queryByTestId("list-notices")).toBeNull();
    await act(async () => waiting["1762.00"]({ body: body("1762.00") }));
    expect((await screen.findByTestId("list-position")).dataset.position).toBe("1762.00");
  });

  it.each([
    ["the request fails", { status: 500, body: {} }],
    ["the response is for another position", { body: body("1653.00") }],
    ["the response is not readable", { body: undefined }],
  ])("says that it could not compare when %s, and shows no general change it cannot read", async (_, reply) => {
    page((positions) => (positions.length ? reply : { status: 503, body: {} }));
    await ask("1779.00");
    await done();
    expect(text(await screen.findByTestId("list-notices"))).toBe(FAILED("1779.00"));
    expect(screen.queryByTestId("general-change")).toBeNull();
  });
});
