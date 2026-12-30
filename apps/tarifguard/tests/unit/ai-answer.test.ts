import { readdirSync, readFileSync } from "node:fs";
import path from "node:path";

import { cropOf, lineBands } from "@/components/ai/AnswerStage";
import { excerptOf } from "@/lib/ai-answer";
import { type CommentaryCard, type EvidenceAnswer, footnoteWords, parseEvidenceAnswer, SELECTIONS } from "@/lib/evidence";

const recorded = (name: string) => parseEvidenceAnswer(JSON.parse(readFileSync(path.join(__dirname, "../fixtures/evidence", name + ".json"), "utf8"))[0])!;
const excerpt = (variant: string, id: string) => excerptOf(recorded(`${variant}-${id}`), SELECTIONS.find((s) => s.id === id)!.positions);

const cardsOf = (answer: EvidenceAnswer) => answer.positions.flatMap((b) => b.elements).filter((e): e is CommentaryCard => e.kind === "commentary");
const said = (all: CommentaryCard[]) => all.map((c) => [c.role, c.positions.join("+"), c.sources[0].page]);

/** The stage «Antwort» takes texts, values and places from the answer of code, and says when an approval is missing. */
describe("the excerpt of the answer", () => {
  it("leads with what joins the pair, and gives the values in the order asked", () => {
    const e = excerpt("real", "pair-a");
    expect(e.headline!.text).toBe("Die Erhöhung gleicht die tiefere Auftragstaxe aus.");
    expect(e.total!.text).toMatch(/^Verrechnet das Labor pro Auftrag beide Positionen je einmal, bleibt die Vergütung bei CHF 81 pro Analyse/);
    expect(e.values.map((v) => v.position)).toEqual(["4700.00", "1368.00"]);
    expect([e.proof!.kind, e.proof!.page, e.proof!.mode]).toEqual(["commentary_pdf", 6, "text"]);
    expect([e.approved, e.notices]).toEqual([true, []]);
  });

  it("leads with the first statement on a change otherwise, and says the answer's own notices", () => {
    const e = excerpt("real", "pair-b");
    expect(e.headline!.form).toBe("text_changed");
    expect(e.values.map((v) => (v.kind === "value" ? v.state : v.kind))).toEqual(["unverändert", "unverändert"]);
    expect(e.notices).toEqual(["Der Kommentar des BAG beschreibt diese Änderung, nennt aber keinen Grund dafür.", "Keine freigegebene Vorgeschichte vorhanden"]);
    expect(e.approved).toBe(true); // the sheet is decided: there was no history to approve
  });

  it("gives every approved reason, whole and with its page, before the date of entry into force", () => {
    const e = excerpt("real", "4700.00");
    const reasons = cardsOf(recorded("real-4700.00")).filter((c) => c.role === "grund");
    expect(reasons.map((c) => c.sources[0].page)).toEqual([4, 4, 4, 5]);
    expect(e.sentences.filter((c) => c.role === "grund").map((c) => c.text)).toEqual(reasons.map((c) => c.text));
    expect(said(e.sentences).at(-1)).toEqual(["inkrafttreten", "4700.00", 5]);
    expect(e.proof).toBeNull(); // the sentences stand in place of the cut page
  });

  it("keeps the history that the commentary prints between two reasons between them, and under its own role", () => {
    const e = excerpt("real", "4700.00");
    expect(e.sentences.map((c) => c.role)).toEqual(["grund", "grund", "vorgeschichte", "vorgeschichte", "grund", "grund", "inkrafttreten"]);
    // the recommendation says what the waiver has to do with the cut, and the next reason speaks of it
    expect(e.sentences[2].text).toMatch(/^In diesem Zusammenhang empfiehlt .* nicht zu höheren Entschädigungen der Laboratorien führt\.$/);
    expect(e.sentences[4].text).toMatch(/den Vorschlag/);
    // history before the first reason or after the last one is not part of the explanation
    const answer = recorded("real-4700.00");
    for (const c of cardsOf(answer)) if (c.role === "vorgeschichte") c.segments[0].passage_id = c.segments[0].passage_id.replace(/\/p\d+\//, "/p99/");
    expect(excerptOf(answer, ["4700.00"]).sentences.map((c) => c.role)).toEqual(["grund", "grund", "grund", "grund", "inkrafttreten"]);
  });

  it("gives what the commentary describes where it names no reason: the document, and since when it is valid", () => {
    for (const id of ["1012.00", "1745.00"]) {
      const e = excerpt("real", id);
      expect(said(e.sentences), id).toEqual([["beschreibung", id, 3], ["inkrafttreten", id, 4]]);
      expect(e.sentences[0].text, id).toMatch(/^Das Referenzdokument «Transfusionsmedizinische Laboruntersuchungen .* wird auf die neue seit 01\.02\.2026 gültige Version aktualisiert\.$/);
      expect(e.notices, id).toContain("Der Kommentar des BAG beschreibt diese Änderung, nennt aber keinen Grund dafür.");
    }
  });

  it("says once what one sentence says of both positions, and names the position of a sentence on one of them", () => {
    expect(said(excerpt("real", "pair-b").sentences)).toEqual([["beschreibung", "1012.00+1745.00", 3], ["inkrafttreten", "1012.00+1745.00", 4]]);
    expect(excerpt("test", "pair-b").sentences[0].positions).toEqual(["1012.00"]); // of the other one nothing is approved here
    // approved as a reason for one and as a description for the other, it stands under each role for its own position
    const answer = recorded("real-pair-b");
    cardsOf(answer).find((c) => c.role === "beschreibung" && c.positions[0] === "1745.00")!.role = "grund";
    expect(said(excerptOf(answer, ["1012.00", "1745.00"]).sentences)).toEqual([["beschreibung", "1012.00", 3], ["grund", "1745.00", 3], ["inkrafttreten", "1012.00+1745.00", 4]]);
  });

  it("adds nothing where the headline itself rests on an approved reason", () => {
    for (const id of ["pair-a", "1368.00"]) {
      expect(excerpt("real", id).sentences, id).toEqual([]);
      expect(excerpt("real", id).proof!.page, id).toBe(6);
    }
    // the same pair without that headline: the reasons of both positions, each its own, then what the new headline rests on
    const answer = recorded("real-pair-a");
    answer.overview!.statements = answer.overview!.statements.filter((s) => s.form !== "offset");
    expect(new Set(excerptOf(answer, ["4700.00", "1368.00"]).sentences.map((c) => c.role + " " + c.positions))).toEqual(new Set(["grund 4700.00", "vorgeschichte 4700.00", "grund 1368.00", "inkrafttreten 1368.00"]));
  });

  it("holds for every recorded answer: an approved explanation is never left out, and none is made up", () => {
    const names = readdirSync(path.join(__dirname, "../fixtures/evidence")).map((n) => n.slice(0, -5)).filter((n) => /^(real|empty|test|changed)-/.test(n));
    expect(names.length).toBeGreaterThanOrEqual(37);
    const answers = new Map(names.map((name) => [name, recorded(name)]));
    // all 174 positions, where docs/evidence/2026-12-30-short-answer-reasons/all_answers.py has written them
    if (process.env.ALL_ANSWERS)
      for (const [name, answer] of Object.entries(JSON.parse(readFileSync(process.env.ALL_ANSWERS, "utf8")))) answers.set("all " + name, parseEvidenceAnswer(answer)!);
    for (const [name, answer] of answers) {
      const asked = answer.question.positions;
      const e = excerptOf(answer, asked);
      const cards = cardsOf(answer);
      const ground = [...cards, ...(answer.pair?.elements ?? []).filter((c): c is CommentaryCard => c.kind === "commentary")].filter((c) => e.headline?.approvals.includes(c.approval));
      const explained = ground.some((c) => ["grund", "beschreibung", "zusammenhang"].includes(c.role));
      for (const position of explained ? [] : asked) {
        const own = cards.filter((c) => c.positions.includes(position));
        const due = own.some((c) => c.role === "grund") ? "grund" : "beschreibung";
        const shown = e.sentences.filter((c) => c.positions.includes(position) && !["inkrafttreten", "vorgeschichte"].includes(c.role));
        expect(shown.map((c) => c.text), `${name} ${position}`).toEqual(own.filter((c) => c.role === due).map((c) => c.text));
      }
      for (const c of e.sentences) expect(cards.some((own) => own.approval === c.approval && own.text === c.text), name).toBe(true);
      if (!explained && !cards.some((c) => ["grund", "beschreibung"].includes(c.role))) expect(e.sentences, name).toEqual([]);
    }
    const none = excerptOf(recorded("changed-1762.00"), ["1762.00"]);
    expect([none.sentences, none.proof]).toEqual([[], null]);
    expect(none.notices[0]).toBe("Der Kommentar des BAG zum 1. Juli 2026 nennt diese Position nicht und erklärt diese Änderung nicht.");
  });

  it("has a sentence for the page in every one of the six, and none that was approved only together with something else", () => {
    for (const s of SELECTIONS) {
      const answer = recorded("real-" + s.id);
      const e = excerptOf(answer, s.positions);
      expect(e.proof || e.sentences.length, s.id).toBeTruthy();
      const joint = (answer.pair?.elements ?? []).filter((c): c is CommentaryCard => c.kind === "commentary");
      for (const c of [...cardsOf(answer), ...joint]) {
        for (const together of ["about", "form", "list_text", "note", "table"]) expect(c, s.id).not.toHaveProperty(together);
        expect(footnoteWords(c.segments).some(Boolean), s.id).toBe(false);
      }
    }
  });

  it("holds the records of values its sentences name and no card shows", () => {
    const e = excerpt("real", "1368.00");
    expect(e.values.map((v) => v.position)).toEqual(["1368.00"]);
    expect(e.frozen).toHaveLength(2);
    expect(excerpt("real", "pair-a").frozen).toEqual([]);
  });

  it("is «freigegeben» only while every approval is there", () => {
    for (const s of SELECTIONS) {
      expect(excerpt("real", s.id).approved, "real " + s.id).toBe(true);
      expect(excerpt("empty", s.id).approved, "empty " + s.id).toBe(false);
      expect(excerpt("empty", s.id).proof, "empty " + s.id).toBeNull();
      expect(excerpt("empty", s.id).notices.length, "empty " + s.id).toBeGreaterThan(0);
    }
    for (const id of ["pair-a", "4700.00", "1368.00", "1745.00", "pair-b"]) expect(excerpt("test", id).approved, "test " + id).toBe(false);
  });

  it("has a word for a comparison or a position that is stale or missing", () => {
    for (const [name, words] of [["stale-comparison", "Vergleich veraltet"], ["stale-position", "Daten dieser Position veraltet"], ["missing-position", "Position nicht im Vergleich"]]) {
      const e = excerptOf(recorded(name), ["4700.00", "1368.00"]);
      expect(e.approved, name).toBe(false);
      expect(e.notices.join(), name).toContain(words);
      expect(e.empty, name).toBe(name === "stale-comparison"); // the other two still hold what code built for the other position
    }
    expect(excerpt("empty", "pair-a").empty).toBe(false); // values without an approval are an answer
  });
});

it("a marked sentence is one band per printed line, and the crop holds it with a little of the page", () => {
  const box = (x0: number, y0: number) => ({ x0, y0, x1: x0 + 0.1, y1: y0 + 0.0162 });
  const bands = lineBands([box(0.5, 0.78), box(0.14, 0.78), box(0.14, 0.7646), box(0.7, 0.7646)]);
  expect(bands).toHaveLength(2);
  expect([bands[0].x0, bands[0].x1]).toEqual([0.14, 0.7999999999999999]);
  expect(bands[0].y1).toBeLessThanOrEqual(bands[1].y0);
  const crop = cropOf(bands);
  expect(crop.x0).toBeLessThan(0.14);
  expect(crop.y0).toBeLessThan(bands[0].y0);
  expect(crop.y1).toBeGreaterThan(bands[1].y1);
  // whole lines below the mark: two after a paragraph, one after a single line, and always the text column's width
  const pitch = (bands[1].y1 - bands[0].y0) / 2;
  expect((crop.y1 - bands[1].y1) / pitch).toBeCloseTo(2.25, 1);
  const single = cropOf(lineBands([box(0.14, 0.2)]));
  expect((single.y1 - 0.2162) / 0.0162).toBeCloseTo(1.25, 1);
  expect([single.x0, single.x1]).toEqual([0.12, 0.9]);
});
