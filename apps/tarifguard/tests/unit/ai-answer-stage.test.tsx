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
  it("shows the selected point first but opens the marker of the entire approved list", () => {
    const { cards, opened } = show("real", "4700.00");
    expect(headings()).toEqual(["Grund der Änderung", "Inkrafttreten"]);
    const due = ["Z04", "Z37", "Z38", "Z02", "Z05"].map((id) => cards.find((c) => c.approval.endsWith(":" + id))!);
    const texts = screen.getAllByTestId("answer-sentence-text").map((e) => plain(e.textContent));
    expect(texts).toEqual([due[0].text.split(" • ").slice(0, 2).join(" • "), ...due.slice(1).map((c) => c.text)]);
    const places = screen.getAllByTestId("answer-place");
    expect(places.map((e) => e.textContent)).toEqual([5, 4, 4, 4, 5].map((page) => `Kommentar des BAG, Seite ${page}`));
    places.forEach((e) => fireEvent.click(e));
    expect(opened).toEqual(due.map((c) => c.sources[0]));
    expect(within(screen.getAllByTestId("answer-sentence")[0]).getByText(
      "Aus einer Aufzählung des Kommentars: Hier steht nur der Teil zu dieser Position. Die übrigen Punkte stehen in der ganzen Antwort.",
    )).toBeInTheDocument();
    expect(screen.queryByText(/^Ganze Aufzählung des Kommentars/)).toBeNull();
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
