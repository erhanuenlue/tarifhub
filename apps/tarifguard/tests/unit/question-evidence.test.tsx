import { readFileSync } from "node:fs";
import path from "node:path";

import { fireEvent, render, screen, within } from "@testing-library/react";

import { QuestionEvidence } from "@/components/analyst/QuestionEvidence";
import { type Anchor, type PositionView } from "@/lib/analyst";

/**
 * The deterministic evidence of a question about a pair (pair B of the demo: 1012.00 + 1745.00,
 * whose change of 1 July 2026 is a remark): per position the remark before and after in full with
 * its row in the amendment, the commentary's sentences on it, and the in-force sentence the brief
 * found, with its section's whole heading and the occurrence the brief counted. All from the stored
 * briefs (tests/fixtures/analyst-demo.json, read from the real API), outside the AI surface.
 * Expected texts are the sources' own words, never computed by the code under test.
 */
const DEMO = JSON.parse(readFileSync(path.join(process.cwd(), "tests/fixtures/analyst-demo.json"), "utf8"));
const brief = (code: string) => DEMO.positions[code] as PositionView;
const B = [brief("1012.00"), brief("1745.00")];
const A = [brief("4700.00"), brief("1368.00")];

const BEFORE =
  'Gemäss Referenzdokument "Transfusionsmedizinische Laboruntersuchungen an Patientenproben, Empfehlungen der SVTM und der B-CH SRK für Fachpersonen, Laboratorien und medizinische Institutionen zu immunhämatologischen und molekularen Untersuchungen an Patientenblutproben", gültig ab 01.02.2022, das Dokument ist einsehbar unter www.bag.admin.ch/ref.';
const AFTER = BEFORE.replace("gültig ab 01.02.2022", "gültig ab 01.02.2026");
const HEADING =
  "Positionen betreffend Immunhämatologie 1012.00, 1013.00, 1281.10, 1288.00, 1653.00, 1744.00, 1745.00: Aktualisierung des Referenzdokumentes";
const SENTENCE = "Diese Änderungen treten per 1. Juli 2026 in Kraft.";
const UPDATED =
  "Empfehlungen der SVMT und der B-CH SRK für Fachpersonen, Laboratorien und medizinische Institutionen zu immunhämatologischen und molekularen Untersuchungen an Patientenblutproben» zu den immunhämatologischen Positionen 1012.00, 1013.00, 1281.10, 1288.00, 1653.00, 1744.00 und 1745.00 wird auf die neue seit 01.02.2026 gültige Version aktualisiert.";

/** Text as the page shows it: a line break of the workbook's cell is a space on screen. */
const flat = (text: string | null) => (text ?? "").replace(/\s+/g, " ");

function shown(views: PositionView[], onOpen: (a: Anchor) => void = () => undefined) {
  return render(
    <QuestionEvidence
      items={views.map((v) => v.item)}
      anchors={views.flatMap((v) => v.anchors)}
      from={views[0].from_edition}
      to={views[0].to_edition}
      onOpen={onOpen}
    />,
  );
}

describe("QuestionEvidence: pair B", () => {
  it("shows both positions' remark before and after in full, each source in its own wording, as an official record the code checked", () => {
    const { container } = shown(B);
    const block = screen.getByTestId("question-evidence");
    expect(block.closest(".ai-content")).toBeNull();
    expect(container.querySelectorAll(".ai-content")).toHaveLength(0);
    expect(within(block).getByTestId("question-evidence-title").textContent).toBe(
      "Belege der Frage zu 1012.00 und 1745.00 (aus den Briefs, im Code geprüft, nicht vom Modell)",
    );
    for (const code of ["1012.00", "1745.00"]) {
      const own = within(screen.getByTestId("question-evidence-" + code));
      expect(own.getByTestId("remark-label").textContent).toBe(
        "Amtlich geändert: Bemerkungen · amtlicher Datensatz, vom Code geprüft",
      );
      expect(flat(own.getByTestId("remark-before").textContent)).toBe("vorher (Fassung 1. Januar 2026): " + BEFORE);
      expect(flat(own.getByTestId("remark-after").textContent)).toBe("nachher (Fassung 1. Juli 2026): " + AFTER);
      // the remark prints «SVTM», the commentary «SVMT»: never merged
      expect(own.getByTestId("remark-after").textContent).toContain("SVTM");
      expect(own.getAllByTestId("commentary-text").map((q) => q.textContent)).toContain(UPDATED);
    }
  });

  it("opens each position's row in the amendment at its own page", () => {
    const opened: Anchor[] = [];
    shown(B, (a) => opened.push(a));
    for (const [code, page] of [["1012.00", 5], ["1745.00", 19]] as const) {
      const own = within(screen.getByTestId("question-evidence-" + code));
      expect(own.getByTestId("remark-place").textContent).toBe(
        `Zeile der Position im Änderungsdokument zur Fassung 1. Juli 2026, S. ${page}, im Code geprüftÄnderungsdokument S. ${page} öffnen`,
      );
      fireEvent.click(own.getByTestId("open-official_amendment-2026-07-01-p" + page));
    }
    expect(opened.map((a) => [a.position, a.claim, a.page, a.mode, a.find])).toEqual([
      ["1012.00", "official_amendment", 5, "row", ["1012.00", "15.4"]],
      ["1745.00", "official_amendment", 19, "row", ["1745.00", "6.5"]],
    ]);
  });

  it("names 01.02.2026 as the version of the referenced document and never as the start of a position's validity", () => {
    shown(B);
    const block = screen.getByTestId("question-evidence");
    for (const code of ["1012.00", "1745.00"]) {
      expect(within(screen.getByTestId("question-evidence-" + code)).getByTestId("remark-date").textContent).toBe(
        "«gültig ab 01.02.2026» in der Bemerkung: Version des Referenzdokuments, nicht der Beginn der Gültigkeit der Position",
      );
    }
    // 01.02.2026 stands only in the sources' own words and in the note that names it
    const text = block.textContent ?? "";
    const outside = Array.from(block.querySelectorAll('[data-testid="remark-after"], [data-testid="remark-date"], [data-testid="commentary-text"]'))
      .reduce((rest, el) => rest.replace(el.textContent ?? "", ""), text);
    expect(outside).not.toMatch(/01\.02\.2026|1\. Februar 2026/);
  });

  it("reaches the commentary place 2026-07-01/p3/s2.2/1 from both positions", () => {
    const opened: Anchor[] = [];
    shown(B, (a) => opened.push(a));
    for (const code of ["1012.00", "1745.00"]) {
      const own = within(screen.getByTestId("question-evidence-" + code));
      expect(own.getByTestId("commentary-label").textContent).toBe(
        "Was der Kommentar dazu sagt · Auszüge aus dem BAG-Kommentar, vom Brief im Code gefunden, keine Aussage des Modells",
      );
      const places = own.getAllByTestId("commentary-place").map((p) => p.textContent);
      expect(places).toEqual([
        "Kommentar zur Fassung 1. Juli 2026, S. 3, Abschnitt 2.2, Passage 2026-07-01/p3/s2.2/1Stelle zeigen",
        "Kommentar zur Fassung 1. Juli 2026, S. 3, Abschnitt 2.2, Passage 2026-07-01/p3/s2.2/1Stelle zeigen",
      ]);
      own.getAllByTestId("open-commentary-2026-07-01-p3").forEach((b) => fireEvent.click(b));
    }
    expect(opened).toHaveLength(4);
    expect(opened.every((a) => a.claim === "commentary" && a.page === 3 && a.occurrence === 0)).toBe(true);
    expect(opened.map((a) => a.position)).toEqual(["1012.00", "1012.00", "1745.00", "1745.00"]);
  });

  it("shows the in-force sentence the brief found as its own line, with section 2.2 and its whole heading, opened at the occurrence the brief counted", () => {
    const opened: Anchor[] = [];
    shown(B, (a) => opened.push(a));
    for (const code of ["1012.00", "1745.00"]) {
      const own = within(screen.getByTestId("question-evidence-" + code));
      const line = within(own.getByTestId("in-force-line"));
      expect(line.getByTestId("in-force-label").textContent).toBe(
        "Inkrafttreten der Änderung der Analysenliste laut Kommentar · Satz des BAG-Kommentars, vom Brief gefunden, keine Aussage des Modells",
      );
      expect(line.getByTestId("in-force-section").textContent).toBe("Abschnitt 2.2 «" + HEADING + "»");
      expect(line.getByTestId("in-force-text").textContent).toBe(SENTENCE);
      expect(line.getByTestId("in-force-place").textContent).toBe(
        "Kommentar zur Fassung 1. Juli 2026, S. 4, Passage 2026-07-01/p4/s2.2/1Stelle zeigen",
      );
      fireEvent.click(line.getByTestId("open-in_force-2026-07-01-p4"));
    }
    expect(opened.map((a) => [a.position, a.claim, a.page, a.mode, a.find, a.occurrence])).toEqual([
      ["1012.00", "in_force", 4, "text", [SENTENCE], 0],
      ["1745.00", "in_force", 4, "text", [SENTENCE], 0],
    ]);
  });
});

describe("QuestionEvidence: what it leaves alone", () => {
  it("shows nothing for pair A, whose changes are tariff steps the answer's official line already shows", () => {
    const { container } = shown(A);
    expect(container.innerHTML).toBe("");
  });

  it("shows nothing for a single position", () => {
    const { container } = shown([B[0]]);
    expect(container.innerHTML).toBe("");
  });
});
