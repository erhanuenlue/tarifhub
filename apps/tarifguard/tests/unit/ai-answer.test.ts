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

  it("leads with the complete point on the cut and keeps all four approved reasons and the date", () => {
    const answer = recorded("real-4700.00");
    const original = recorded("real-4700.00");
    const e = excerptOf(answer, ["4700.00"]);
    const [first, second, decision, list, date] = cardsOf(original);
    expect(e.sentences.map((c) => c.approval.split(":").at(-1))).toEqual(["Z04", "Z37", "Z38", "Z02", "Z05"]);
    expect(e.sentences[0].text).toBe(
      "Die Gründe für die Tarifsenkungen sind folgende: • Vorsichtig geschätzt wird, dass bei rund der Hälfte der abgerechneten Auftragstaxen eine «fee for service» von rund CHF 8 bis 10.- vergütet wurde. Unter Berücksichtigung des Gebots der Wirtschaftlichkeit und Billigkeit erscheint diesbezüglich eine Kürzung des Tarifs der Auftragstaxe um CHF 5.- sachgerecht.",
    );
    expect(e.sentences[0].sources).toEqual(list.sources);
    expect(e.sentences.slice(1)).toEqual([first, second, decision, date]);
    expect(e.sentences.slice(0, 4).map((c) => c.text).join("")).toHaveLength(1394);
    expect(e.proof).toBeNull();
    expect(answer).toEqual(original);
  });

  it("leaves the recommendation, its savings and the other two points in the whole answer", () => {
    const answer = recorded("real-4700.00");
    const text = excerptOf(answer, ["4700.00"]).sentences.map((c) => c.text).join(" ");
    const cards = cardsOf(answer);
    const history = cards.filter((c) => /:(Z01|Z39)$/.test(c.approval));
    const other = cards.find((c) => c.approval.endsWith(":Z04"))!.text.split(" • ").slice(2);
    expect(history).toHaveLength(2);
    expect(other).toHaveLength(2);
    for (const part of [...history.map((c) => c.text), ...other]) expect(text).not.toContain(part);
    expect(text).toContain("den Vorschlag");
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
    expect(new Set(excerptOf(answer, ["4700.00", "1368.00"]).sentences.map((c) => c.role + " " + c.positions))).toEqual(new Set(["grund 4700.00", "grund 1368.00", "inkrafttreten 1368.00"]));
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
      expect(e.sentences.some((c) => c.role === "vorgeschichte"), name).toBe(false);
      for (const position of explained ? [] : asked) {
        const own = cards.filter((c) => c.positions.includes(position));
        const due = own.some((c) => c.role === "grund") ? "grund" : "beschreibung";
        const shown = e.sentences.filter((c) => c.positions.includes(position) && c.role !== "inkrafttreten");
        const expected = own.filter((c) => c.role === due).map((c) => {
          const [intro, ...points] = c.text.split(" • ");
          const matches = points.filter((point) => c.bridges.some((b) =>
            b.position === position && ((b.kind === "a" && point.includes(position)) ||
              (b.kind === "c" && b.text?.trim() && point.includes(b.text.trim()))),
          ));
          const leads = due === "grund" && matches.length > 0;
          return { leads, role: c.role, segments: c.segments, sources: c.sources, text: leads ? [intro, ...matches].join(" • ") : c.text };
        });
        expected.sort((a, b) => Number(b.leads) - Number(a.leads));
        expect(shown.map(({ role, segments, sources, text }) => ({ role, segments, sources, text })), `${name} ${position}`)
          .toEqual(expected.map(({ role, segments, sources, text }) => ({ role, segments, sources, text })));
      }
      for (const shown of e.sentences) {
        const approved = cards.find((c) => c.approval === shown.approval)!;
        expect(shown.role, name).toBe(approved.role);
        expect(shown.sources, name).toEqual(approved.sources);
        expect(shown.segments, name).toEqual(approved.segments);
        if (shown.text === approved.text) continue;
        // A partial quotation must be the exact introduction and a non-empty ordered subset of whole points.
        const [intro, ...parts] = shown.text.split(" • ");
        const [lead, ...original] = approved.text.split(" • ");
        expect(shown.role, name).toBe("grund");
        expect(intro, name).toBe(lead);
        expect(parts.length, name).toBeGreaterThan(0);
        expect(parts.length, name).toBeLessThan(original.length);
        for (const point of parts) {
          const at = original.indexOf(point);
          expect(at, name).toBeGreaterThanOrEqual(0);
          original.splice(0, at + 1);
        }
      }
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
