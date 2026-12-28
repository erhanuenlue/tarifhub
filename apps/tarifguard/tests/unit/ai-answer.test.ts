import { readFileSync } from "node:fs";
import path from "node:path";

import { cropOf, lineBands } from "@/components/ai/AnswerStage";
import { excerptOf } from "@/lib/ai-answer";
import { parseEvidenceAnswer, SELECTIONS } from "@/lib/evidence";

const recorded = (name: string) => parseEvidenceAnswer(JSON.parse(readFileSync(path.join(__dirname, "../fixtures/evidence", name + ".json"), "utf8"))[0])!;
const excerpt = (variant: string, id: string) => excerptOf(recorded(`${variant}-${id}`), SELECTIONS.find((s) => s.id === id)!.positions);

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
