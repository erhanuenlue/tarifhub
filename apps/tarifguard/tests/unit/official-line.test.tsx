import { readFileSync } from "node:fs";
import path from "node:path";

import { cleanup, fireEvent, screen, within } from "@testing-library/react";

import { officialLine, type Anchor, type PositionBrief } from "@/lib/analyst";

import { answered, fixture, POSITIONS } from "./_panel";

/**
 * Issue #199, the date half: the official line of a position whose published text changed while its
 * tax points stayed names the date of the edition that carries the text. The line comes from the
 * brief alone. Expected texts are written by hand.
 */
const IMPORT = fixture("analyst-comparison");
const GATE = fixture("analyst-gate");
const CLAUDE = fixture("analyst-claude-cases");
type Stored = { item: PositionBrief; anchors: Anchor[] };

afterEach(() => {
  vi.unstubAllGlobals();
});

/** The line as the panel shows it, with the label of its button. */
async function shown(stored: Stored, run: unknown = IMPORT.agent): Promise<string> {
  cleanup();
  await answered(run, { code: stored.item.bag_code, stored });
  return screen.getByTestId("official-line-" + stored.item.bag_code).textContent ?? "";
}

const TEXT = POSITIONS["6107.35"];
const STEP = POSITIONS["4700.00"];
const copy = ({ item, anchors }: Stored, change: Partial<PositionBrief> = {}): Stored => structuredClone({ item: { ...item, ...change }, anchors });
/** A copy whose coverage part reads `status` (and `detail`, where the line reads it). */
const covered = (stored: Stored, part: string, status: string, detail = "x"): Stored =>
  copy(stored, { coverage: stored.item.coverage.map((c) => (c.part === part ? { ...c, status, detail } : c)) });
const unplaced = (stored: Stored): Stored => ({ ...copy(stored), anchors: stored.anchors.filter((a) => a.claim !== "official_amendment") });

const CHANGED = "Position 6107.35:Taxpunkte unverändert; veröffentlichter Text geändert (Limitationen), Wortlaut vorher und nachher im Brief oben";
const DATED = CHANGED + "; gültig ab 1. Juli 2026 (Stichtag der Fassung)";
const OPEN = "Änderungsdokument S. 28 öffnen";
// the detail change_brief.py writes for 1762.00
const NOT_LISTED = "nennt die Position nicht; dort keine Taxpunkt-Änderung erwartet";

/** The text change in a comparison over two commentary editions: the brief dates it for one of them only. */
const SPANNING: Stored = (() => {
  const stored = covered(TEXT, "in_force", "to_check", "Inkrafttreten zu prüfen: Der eigene Abschnitt nennt das Datum nur für 2026-01-01, nicht für 2026-07-01.");
  const [sentence] = STEP.item.in_force;
  stored.item.in_force = [{ ...sentence, edition: "2026-01-01" }, sentence];
  return stored;
})();

/** Every state of the line: what the brief says, and the whole line the panel shows for it. */
const TABLE: [string, Stored, string][] = [
  ["a text change with a confirmed place and a supported date", copy(TEXT), DATED + OPEN],
  [
    "a text change the amendment does not list",
    unplaced(covered(TEXT, "official_amendment", "not_applicable", NOT_LISTED)),
    CHANGED + "; kein Datum, weil das Änderungsdokument die Position nicht aufführt",
  ],
  [
    "a text change without an amendment document",
    unplaced(covered(TEXT, "official_amendment", "not_applicable", "kein solches Dokument im Manifest")),
    CHANGED + "; kein Datum, weil der Brief keine bestätigte Stelle im Änderungsdokument hat",
  ],
  [
    "a text change whose amendment has no confirmed place",
    unplaced(TEXT),
    CHANGED + "; kein Datum, weil der Brief keine bestätigte Stelle im Änderungsdokument hat",
  ],
  [
    "a text change with a confirmed place and no list document",
    covered(TEXT, "list_pdf", "not_applicable"),
    DATED + OPEN,
  ],
  [
    "a text change without a supported edition date",
    covered(TEXT, "effective_date", "open"),
    CHANGED + "; kein Datum, weil der Brief kein Datum der Fassung belegt" + OPEN,
  ],
  ["a text change without a date", copy(TEXT, { valid_from: null }), CHANGED + "; kein Datum, weil der Brief kein Datum der Fassung belegt" + OPEN],
  [
    "a text change the commentary dates otherwise",
    covered(TEXT, "in_force", "conflict"),
    CHANGED + "; kein Datum, weil der Kommentar ein anderes Datum nennt als die Fassung (siehe «Abdeckung»)" + OPEN,
  ],
  ["a text change in a comparison over two commentary editions", SPANNING, DATED + OPEN],
  ["a text change whose values are in doubt", covered(TEXT, "values", "conflict", "Liste: 17"), "Position 6107.35:amtlich nicht bestätigt (Liste: 17)"],
  ["an unchanged position", unplaced(covered(copy(TEXT, { text_changes: [] }), "official_amendment", "not_applicable", NOT_LISTED)), "Position 6107.35:Taxpunkte unverändert"],
  ["a removed position", copy(TEXT, { status: "removed", valid_from: null, text_changes: [] }), "Position 6107.35:gestrichen" + OPEN],
  ["a removed position with a text change", copy(TEXT, { status: "removed", valid_from: null }), CHANGED.replace("Taxpunkte unverändert", "gestrichen") + OPEN],
  ["a tax-point step", copy(STEP), "Position 4700.00,Taxpunkte 21.6 → 16.6, gültig ab 1. Juli 2026Änderungsdokument S. 25 öffnen"],
  ["a tax-point step the commentary dates otherwise", covered(STEP, "in_force", "conflict"), "Position 4700.00,Taxpunkte 21.6 → 16.6Änderungsdokument S. 25 öffnen"],
];

describe("the date on the official line of a text-only change (#199)", () => {
  it("names the edition's date with the brief's own label", async () => {
    await answered(IMPORT.agent, { code: "6107.35" });
    expect(screen.getByTestId("official-line-6107.35").textContent).toContain("gültig ab 1. Juli 2026 (Stichtag der Fassung)");
  });

  it.each(TABLE)("%s", async (_, stored, expected) => {
    expect(await shown(stored)).toBe(expected);
  });

  it("never says when a change enters into force, in any state", async () => {
    for (const [, stored] of TABLE) expect(await shown(stored)).not.toMatch(/in kraft|inkraft|tritt|treten|zwischen/i);
  });

  it("says the same whatever the run holds: its answer, its route, its checks, its outcome", async () => {
    const runs = [IMPORT.agent, ...[GATE, CLAUDE].flatMap((f) => Object.entries(f).filter(([k]) => !k.startsWith("_")).map(([, run]) => run))];
    expect(runs.length).toBeGreaterThan(8);
    for (const run of runs) expect(await shown(TEXT, run)).toBe(DATED + OPEN);
  });

  it("stands first in the run view, outside the AI surface, and opens the position's place in the amendment", async () => {
    const { run, onOpen } = await answered(GATE.nothing_released, { code: "6107.35" });
    const official = screen.getByTestId("agent-official");
    expect(run.firstElementChild).toBe(official);
    expect(official.closest(".ai-content")).toBeNull();
    fireEvent.click(within(official).getByRole("button"));
    expect(onOpen).toHaveBeenCalledWith(
      expect.objectContaining({ position: "6107.35", claim: "official_amendment", page: 28, document_sha256: expect.stringMatching(/^ea19b151/) }),
    );
  });
});

/**
 * REPLAY: the 19 development positions, from the committed briefs of the real API, read in place. All
 * belong to one pair of editions (1 January and 1 July 2026).
 */
describe("the 19 development positions (#199)", () => {
  const evidence = (file: string) => JSON.parse(readFileSync(path.join(process.cwd(), "../../docs/evidence", file), "utf8"));
  const briefs: Record<string, Stored> = {
    ...evidence("2026-12-16-judge-v2/store/briefs.json"),
    ...Object.fromEntries(
      ["4700.00", "1368.00", "6107.35", "1006.00", "1245.00"].map((c) => [c, evidence("2026-12-15-verify-display/replay/inputs.json").positions[c]]),
    ),
  };
  const STEPS: Record<string, [string, number]> = {
    "1006.00": ["47.7 → 38.2", 4],
    "1245.00": ["9 → 8.1", 7],
    "1368.00": ["59.4 → 64.4", 11],
    "1374.00": ["13.1 → 11.8", 12],
    "1727.10": ["54.9 → 43.9", 17],
    "1749.00": ["22.5 → 18", 20],
    "1779.00": ["– → 73.3", 22],
    "3396.00": ["47.7 → 42.9", 24],
    "4700.00": ["21.6 → 16.6", 25],
  };
  const TEXTS: Record<string, [string, number | null]> = {
    "1012.00": ["Bemerkungen", 5],
    "1474.10": ["Limitationen, Kumulierbarkeit", 14],
    "1653.00": ["Bemerkungen", 15],
    "1745.00": ["Bemerkungen", 19],
    "1762.00": ["Gynäkologie und Geburtshilfe", null],
    "4707.10": ["Kumulierbarkeit", 26],
    "4707.20": ["Kumulierbarkeit", 27],
    "6107.35": ["Limitationen", 28],
    "6203.56": ["Bemerkungen", 29],
    "6500.50": ["Limitationen", 205],
  };

  it("are the nine steps and the ten text changes below", () => {
    expect(Object.keys(briefs).sort()).toEqual([...Object.keys(STEPS), ...Object.keys(TEXTS)].sort());
  });

  it.each(Object.entries(STEPS))("%s keeps its step line", async (code, [step, page]) => {
    expect(await shown(briefs[code])).toBe(`Position ${code},Taxpunkte ${step}, gültig ab 1. Juli 2026Änderungsdokument S. ${page} öffnen`);
  });

  it.each(Object.entries(TEXTS))("%s shows the edition's date, or why there is none", async (code, [columns, page]) => {
    const changed = `Position ${code}:Taxpunkte unverändert; veröffentlichter Text geändert (${columns}), Wortlaut vorher und nachher im Brief oben; `;
    expect(await shown(briefs[code])).toBe(
      changed +
        (page
          ? `gültig ab 1. Juli 2026 (Stichtag der Fassung)Änderungsdokument S. ${page} öffnen`
          : "kein Datum, weil das Änderungsdokument die Position nicht aufführt"),
    );
  });

  it("take the date from the later edition, whose amendment the button opens, and none is contradicted", () => {
    for (const { item, anchors } of Object.values(briefs)) {
      const { anchor } = officialLine(item, anchors);
      expect(item.valid_from).toBe("2026-07-01");
      expect(anchor?.edition ?? "2026-07-01").toBe("2026-07-01");
      expect(item.coverage.find((c) => c.part === "in_force")?.status).not.toBe("conflict");
    }
    expect(Object.values(briefs).filter(({ item, anchors }) => officialLine(item, anchors).anchor)).toHaveLength(18);
  });
});
