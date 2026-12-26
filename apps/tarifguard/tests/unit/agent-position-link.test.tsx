import { readFileSync } from "node:fs";
import path from "node:path";

import { screen, within } from "@testing-library/react";

import type { AgentRunResponse } from "@/lib/analyst";

import { answered, fixture, texts } from "./_panel";

/**
 * Below a released statement that cites a passage stands one line written by code: where the cited section
 * of the commentary names the asked position (tools/commentary_rag/position_link.py). It speaks of the
 * source and never of the statement. The run "passages" is read back through the service's release gate
 * (tests/fixtures/analyst-gate.json); expected texts are written by hand.
 */
const GATE = fixture("analyst-gate");
const RUN: AgentRunResponse = GATE.passages;
const CASES = path.join(process.cwd(), "../../docs/evidence/2026-12-26-reversed-meaning/cases.json");
const NOTE =
  "Die Zeilen «Zur Quelle, nicht zur Aussage» stammen vom Code. Sie sagen nur, wo der zitierte Abschnitt die Position nennt. " +
  "Ob die Aussage stimmt oder für diese Position gilt, sagen sie nicht.";
const NAMED = "Zur Quelle, nicht zur Aussage: Abschnitt 2.4 (S. 4) nennt 4700.00 an der zitierten Stelle, mit dem Namen «Auftragstaxe».";
const NOT_FOUND = "Zur Quelle, nicht zur Aussage: In Abschnitt 2.6 (S. 7) findet der Code 4700.00 nicht.";

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("the line on where the cited section names the position", () => {
  it("stands under every statement that has one, in the words of the service", async () => {
    await answered(RUN);
    const lines = RUN.position_links!.flatMap((l) => l.lines.map((line) => line.text));
    expect(lines).toHaveLength(11);
    expect(texts("agent-position-link")).toEqual(lines);
    const third = screen.getAllByTestId("agent-claim")[2];
    expect(within(third).getByTestId("agent-position-link").textContent).toBe(NAMED);
  });

  it("is plain small print below the mark and the source buttons, and no part of the mark", async () => {
    await answered(RUN);
    for (const claim of screen.getAllByTestId("agent-claim")) {
      const line = within(claim).getByTestId("agent-position-link");
      expect(claim.lastElementChild).toBe(line); // a line of its own, after the mark and the buttons
      expect(line.className.split(" ").sort()).toEqual(["block", "mt-0.5", "text-muted", "text-xs"]);
      expect(line.childElementCount).toBe(0); // no icon, no badge, no link
      expect(line.closest("a, button, [role]")).toBeNull();
      expect(line.getAttributeNames().filter((n) => n.startsWith("aria") || n === "title" || n === "role")).toEqual([]);
      expect(within(claim).getByTestId("agent-mark").textContent).toMatch(/^bestätigt \((Prüfmodelle|Code)[,)]/);
      expect(within(claim).getByTestId("agent-mark").contains(line)).toBe(false);
    }
  });

  it("is explained once, below the statements and outside the AI surface", async () => {
    await answered(RUN);
    expect(texts("agent-position-link-note")).toEqual([NOTE]);
    const note = screen.getByTestId("agent-position-link-note");
    expect(note.closest(".ai-content")).toBeNull();
    const last = screen.getAllByTestId("agent-claim").at(-1)!;
    expect(last.compareDocumentPosition(note) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it("changes nothing else: order, count and summary are those of the same run without lines", async () => {
    const { run } = await answered(RUN);
    const withLines = [...run.querySelectorAll("[data-testid^='agent-position-link']")].reduce(
      (all, el) => all.replace(el.textContent!, ""),
      run.textContent!,
    );
    document.body.innerHTML = "";
    const { run: without } = await answered({ ...RUN, position_links: [] });
    expect(without.textContent).toBe(withLines);
    expect(texts("agent-position-link-note")).toEqual([]);
  });

  it("says as plainly that the code does not find the position", async () => {
    const [first, ...rest] = RUN.answer!.claims;
    const none = { positions: ["4700.00"], kind: "none" as const, passage_id: "2026-07-01/p7/s2.6/1", text: NOT_FOUND };
    await answered({ ...RUN, answer: { claims: [first, ...rest] }, position_links: [{ index: first.index, lines: [none] }] });
    const claims = screen.getAllByTestId("agent-claim");
    const line = within(claims[0]).getByTestId("agent-position-link");
    expect(line.textContent).toBe(NOT_FOUND);
    expect(line.className).toContain("text-muted"); // no other colour than a line that names a link
    expect(texts("agent-position-link")).toHaveLength(1); // the others have none
    expect(texts("agent-position-link-note")).toEqual([NOTE]);
  });

  it("stands word for word the same under a false statement and the true one it was made from", async () => {
    const rows: { id: string; from: string; group: string; text: string; citations: string[] }[] = JSON.parse(readFileSync(CASES, "utf8")).rows;
    const falsified = rows.find((r) => r.id === "w56")!;
    const original = rows.find((r) => r.from === falsified.from && r.group === "control")!;
    // the released statement of the run that cites the same passage, and the line the service gave it
    const shown = RUN.answer!.claims.find((c) => c.citations.join() === falsified.citations.join())!;
    const { lines } = RUN.position_links!.find((l) => l.index === shown.index)!;
    const pair = [falsified, original].map((row, index) => ({ ...shown, index, name: `Aussage ${index + 1}`, text: row.text }));
    await answered({ ...RUN, answer: { claims: pair }, position_links: pair.map(({ index }) => ({ index, lines })) });
    expect(texts("agent-claim-text")).toEqual([
      "Wegen der Tarifkürzung der Auftragstaxe wird zudem die maximale Kumulierbarkeit der Zuschläge 4707.10 und 4707.20 aufgehoben.",
      "Wegen der Tarifkürzung der Auftragstaxe wird zudem die maximale Kumulierbarkeit der Zuschläge 4707.10 und 4707.20 von 18 auf 13 Taxpunkte (TP) pro Tag angepasst.",
    ]);
    expect(texts("agent-position-link")).toEqual([NAMED, NAMED]);
  });
});

describe("where no line stands", () => {
  it.each(["run_2", "run_2_source_check_off", "nothing_released", "amendment_only", "second_check"])(
    "shows neither a line nor the note for the run %s, which has none",
    async (name) => {
      expect(GATE[name]).not.toHaveProperty("position_links");
      await answered(GATE[name]);
      expect(texts("agent-position-link")).toEqual([]);
      expect(texts("agent-position-link-note")).toEqual([]);
    },
  );
});
