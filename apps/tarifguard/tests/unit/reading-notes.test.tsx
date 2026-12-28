import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { readFileSync } from "node:fs";
import path from "node:path";

import ChangeAnalystPage from "@/app/change-analyst/alle-aenderungen/page";
import { ReadingNotesView } from "@/components/analyst/ReadingNotesView";
import type { EvidenceAnswer } from "@/lib/evidence";
import { parseReadingNotes, type ReadingNotes } from "@/lib/reading-notes";

/**
 * The reading notes below an answer, recorded from the real API (tests/fixtures/reading-notes.json). The texts are the ones Erhan
 * approved on 25 December 2026, written here again: character by character, and nothing beside them but the links.
 */
const read = (name: string) => JSON.parse(readFileSync(path.join(__dirname, "../fixtures", name), "utf8"));
const RECORDED = read("reading-notes.json") as { body: Omit<ReadingNotes, "comparison_key" | "positions" | "notes">; notes: Record<string, ReadingNotes["notes"]> };
const KEY = read("evidence-questions.json").comparison_key as string;
const FILES: Record<string, string> = {
  "1374.00": "changed-1374.00", "4707.10": "changed-4707.10", "6500.56": "changed-6500.56", "6500.53": "changed-6500.53",
  "4700.00": "real-4700.00", "1368.00+4700.00": "real-pair-a", "1012.00+1745.00": "real-pair-b",
};
const answers = Object.fromEntries(Object.entries(FILES).map(([q, f]) => [q, read(`evidence/${f}.json`) as EvidenceAnswer[]]));
const body = (question: string): ReadingNotes => ({
  ...RECORDED.body, comparison_key: KEY, positions: question.split("+"), notes: RECORDED.notes[question] ?? [],
});
const LINE = "Hinweis von TarifHub, nicht vom BAG. Der Kommentar des BAG steht als Zitat mit Quelle.";
const PROPOSAL = [
  "Mit «den Vorschlag» ist die Empfehlung des Runden Tisches zur Auftragstaxe 4700.00 gemeint. Das ist eine Empfehlung, kein Entscheid:",
  "In diesem Zusammenhang empfiehlt der Runde Tisch Kostendämpfung, den Tarif der Auftragstaxe zu überprüfen und entsprechend anzupassen, etwa mittels einer Reduktion per 1. Juli 2026 um CHF 10.-, um sicherzustellen, dass der Verzicht auf «fees for service» nicht zu höheren Entschädigungen der Laboratorien führt.",
  "Was das EDI entschieden hat, steht oben unter «Grund der Änderung».",
  "Kommentar des BAG, Abschnitt 2.4, Seite 4",
];
const PACKAGE = (position: string) => [
  `Mit den «nun beschlossenen Änderungen» meint das BAG das ganze Paket aus Abschnitt 2.4 «Tarifanpassung Analysenliste aufgrund Empfehlung Runder Tisch Kostendämpfung», nicht ${position} allein. «Ebenfalls» verweist auf frühere Massnahmen, die der Kommentar im Satz davor nennt.`,
  "Kommentar des BAG, Abschnitt 2.4, Seite 4",
  "Kommentar des BAG, Abschnitt 2.4, Seite 5",
];
const ERROR = [
  "Mit «Der Fehler» ist das doppelte «und» unter Punkt 4 der Limitationen gemeint. Der Satz dazu steht oben unter «Grund der Änderung».",
  "Kommentar des BAG, Abschnitt 4.1, Seite 8",
];
const lines = (root: Element) => Array.from(root.querySelectorAll("h2, p:not([data-testid=sources]), blockquote")).map((p) => p.textContent);

describe("the response", () => {
  it("is refused when it is for another question or says something it cannot say", () => {
    expect(parseReadingNotes(body("1374.00"), KEY, ["1374.00"])?.notes).toHaveLength(2);
    expect(parseReadingNotes(body("1368.00+4700.00"), KEY, ["4700.00", "1368.00"])?.notes).toHaveLength(1);
    expect(parseReadingNotes(body("1374.00"), "0".repeat(64), ["1374.00"])).toBeNull();
    expect(parseReadingNotes(body("1374.00"), KEY, ["4707.10"])).toBeNull();
    expect(parseReadingNotes({ ...body("1374.00"), extra: 1 }, KEY, ["1374.00"])).toBeNull();
    expect(parseReadingNotes(undefined, KEY, ["1374.00"])).toBeNull();
    for (const [field, value] of [["sources", []], ["shown", []], ["lead", ""], ["position", "1374"]]) {
      const [first, ...rest] = body("1374.00").notes;
      expect(parseReadingNotes({ ...body("1374.00"), notes: [{ ...first, [field as string]: value }, ...rest] }, KEY, ["1374.00"])).toBeNull();
    }
  });
});

describe("the notes below the answer", () => {
  const draw = (question: string, answer = answers[question][1], notes = body(question)) => {
    const onOpen = vi.fn();
    const { container } = render(<ReadingNotesView notes={notes} answer={answer} onOpen={onOpen} />);
    return { container, onOpen };
  };

  it.each([
    ["1374.00", [...PROPOSAL, ...PACKAGE("1374.00")]],
    ["4707.10", PACKAGE("4707.10")],
    ["4700.00", PACKAGE("4700.00")],
    ["1368.00+4700.00", PACKAGE("4700.00")],
    ["6500.56", ERROR],
  ])("say at %s exactly the approved texts, with one heading and one line", (question, says) => {
    draw(question);
    const section = screen.getByRole("region", { name: "Lesehilfe" });
    expect(section).toBe(screen.getByTestId("reading-notes"));
    expect(lines(section)).toEqual(["Lesehilfe", LINE, ...says]);
    expect(within(section).getAllByRole("heading")).toHaveLength(1); // the quote has no heading of a card
    expect(section.querySelector('[data-testid="card"], [data-testid="commentary-text"]')).toBeNull();
  });

  it("stand nowhere else", () => {
    for (const question of ["6500.53", "1012.00+1745.00"]) expect(draw(question).container.innerHTML).toBe("");
  });

  it("open each place they rest on", () => {
    const { onOpen } = draw("1374.00");
    const links = screen.getAllByTestId("source");
    expect(links.map((l) => l.textContent)).toEqual([4, 4, 5].map((n) => `Kommentar des BAG (PDF), 1. Juli 2026, S. ${n}`));
    links.forEach((l) => fireEvent.click(l));
    expect(onOpen.mock.calls.map(([s]) => s)).toEqual(RECORDED.notes["1374.00"].flatMap((n) => n.sources.map((s) => s.source)));
  });

  it("go with the sentence they explain when the answer on screen does not show it, or shows it under another heading", () => {
    const [first, second] = body("1374.00").notes;
    const without = (note: ReadingNotes["notes"][number]) => {
      const answer = structuredClone(answers["1374.00"][1]);
      answer.positions[0].elements = answer.positions[0].elements.filter((e) => e.kind !== "commentary" || !e.segments.some((s) => s.sha256 === note.shown[0].sha256));
      return answer;
    };
    draw("1374.00", without(first));
    expect(screen.getAllByTestId("reading-note").map((n) => n.dataset.note)).toEqual([second.id]);
    const moved = structuredClone(answers["6500.56"][1]);
    moved.positions[0].elements.forEach((e) => e.kind === "commentary" && (e.role_heading = "Was der Kommentar beschreibt"));
    expect(draw("6500.56", moved).container.innerHTML).toBe("");
  });
});

describe("on the product page", () => {
  afterEach(() => vi.unstubAllGlobals());
  type Reply = { status?: number; body?: unknown };

  function page(notes: (asked: string[]) => Reply | Promise<Reply>) {
    const asked: string[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string, init?: RequestInit) => {
        const reply = async (): Promise<Reply> => {
          if (url.includes("/reading-notes")) {
            asked.push(url);
            return notes(new URL(url, "http://x").searchParams.getAll("position"));
          }
          if (url.includes("/list-check")) return { status: 503, body: {} };
          if (url.endsWith("/questions")) return { body: read("evidence-questions.json") };
          if (url.endsWith("/comparisons")) return { body: [{ comparison_key: KEY, from_edition: "2026-01-01", to_edition: "2026-07-01", created_at: "", job_id: "", summary: {}, current: true }] };
          if (url.endsWith("/evidence-answers")) return { body: answers[JSON.parse(String(init!.body)).positions.join("+")][0] };
          return { body: Object.values(answers).find((a) => url.includes(a[0].answer_id))![1] };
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
    await waitFor(() => expect(screen.getByTestId("answer-phase").dataset.phase).toBe("done"));
  }

  it("are asked for after the answer, which never waits, and stand between it and the notice on the two files", async () => {
    let release: (reply: Reply) => void = () => undefined;
    const asked = page(() => new Promise((resolve) => (release = resolve)));
    await ask("1374.00");
    expect(asked).toEqual([`/api/analyst/comparisons/${KEY}/reading-notes?position=1374.00`]);
    const answer = screen.getByTestId("evidence-answer");
    expect(answer.dataset.revision).toBe("2");
    expect(screen.queryByTestId("reading-notes")).toBeNull();
    const before = answer.innerHTML;
    await act(async () => release({ body: body("1374.00") }));
    const section = await screen.findByTestId("reading-notes");
    expect(answer.contains(section)).toBe(false);
    expect(answer.nextElementSibling).toBe(section);
    expect(section.nextElementSibling).toBe(screen.getByTestId("list-notices"));
    expect(answer.innerHTML).toBe(before);
  });

  it.each([
    ["the request fails", { status: 500, body: {} }],
    ["the response is for another position", { body: body("4707.10") }],
    ["the response is not readable", { body: undefined }],
  ])("are not there, and the answer is as without them, when %s", async (_, reply) => {
    page(() => reply);
    await ask("1374.00");
    await waitFor(() => expect(screen.getByTestId("reading-notes-phase").dataset.phase).toBe("done"));
    expect(screen.queryByTestId("reading-notes")).toBeNull();
    expect(screen.getByTestId("evidence-answer").dataset.revision).toBe("2");
    expect(screen.queryByTestId("answer-failure")).toBeNull();
  });

  it("of an earlier question are dropped", async () => {
    const waiting: Record<string, (reply: Reply) => void> = {};
    page((positions) => new Promise((resolve) => (waiting[positions[0]] = resolve)));
    await ask("1374.00");
    await ask("6500.56");
    await act(async () => waiting["1374.00"]({ body: body("1374.00") }));
    expect(screen.queryByTestId("reading-notes")).toBeNull();
    await act(async () => waiting["6500.56"]({ body: body("6500.56") }));
    expect(lines(await screen.findByTestId("reading-notes"))).toEqual(["Lesehilfe", LINE, ...ERROR]);
  });
});
