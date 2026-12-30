import { readFileSync } from "node:fs";
import path from "node:path";

import { fireEvent, render, screen, within } from "@testing-library/react";

import { AnswerStage } from "@/components/ai/AnswerStage";
import { type CommentaryCard, parseEvidenceAnswer, SELECTIONS, type SourceRef } from "@/lib/evidence";

const recorded = (name: string) => parseEvidenceAnswer(JSON.parse(readFileSync(path.join(__dirname, "../fixtures/evidence", name + ".json"), "utf8"))[0])!;
const show = (variant: string, id: string) => {
  const answer = recorded(`${variant}-${id}`);
  const opened: SourceRef[] = [];
  render(<AnswerStage answer={answer} selection={SELECTIONS.find((s) => s.id === id)!} onOpen={(source) => opened.push(source)} />);
  return { cards: answer.positions.flatMap((b) => b.elements).filter((e): e is CommentaryCard => e.kind === "commentary"), opened };
};
const headings = () => screen.getAllByRole("heading", { level: 3 }).map((h) => h.textContent);
const plain = (text: string | null) => text!.replace(/\s+/g, " ");

/** The approved sentences on the stage «Antwort»: the words are the answer's own, and each leads to its page. */
describe("the sentences of the short answer", () => {
  it("stand whole under the heading of their role, and each opens its own page", () => {
    const { cards, opened } = show("real", "4700.00");
    // history stands under its own heading, so nobody reads the recommended amount as the decision
    expect(headings()).toEqual(["Grund der Änderung", "Vorgeschichte laut Kommentar, kein aktueller Entscheid", "Grund der Änderung", "Inkrafttreten"]);
    const texts = screen.getAllByTestId("answer-sentence-text").map((e) => plain(e.textContent));
    const due = texts.map((text) => cards.find((c) => plain(c.text) === text)!);
    expect(due.map((c) => c.role)).toEqual(["grund", "grund", "vorgeschichte", "vorgeschichte", "grund", "grund", "inkrafttreten"]);
    const places = screen.getAllByTestId("answer-place");
    expect(places.map((e) => e.textContent)).toEqual([4, 4, 4, 4, 4, 5, 5].map((page) => `Kommentar des BAG, Seite ${page}`));
    places.forEach((e) => fireEvent.click(e));
    expect(opened).toEqual(due.map((c) => c.sources[0]));
    // a quoted list says that it is one, as in the whole answer
    expect(within(screen.getAllByTestId("answer-sentence")[5]).getByText(/^Ganze Aufzählung des Kommentars/)).toBeInTheDocument();
  });

  it("name the position where a sentence is on one of the two alone", () => {
    show("test", "pair-b");
    expect(headings()[0]).toBe("So beschreibt der Kommentar die Änderung, Position 1012.00");
  });

  it("are not there where the headline says why itself, and nowhere without an approval", () => {
    show("real", "1368.00");
    show("empty", "4700.00");
    expect(screen.queryByTestId("answer-sentence")).toBeNull();
  });
});
