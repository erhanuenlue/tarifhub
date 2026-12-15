import { deniesChange } from "@/e2e-live/denials";

/**
 * The live D1 test (e2e-live/change-analyst.live.spec.ts) checks that no shown claim denies
 * 6107.35's change, with a predicate mirrored from the service's withhold rule. It is calibrated
 * here, in CI, on the four claims recorded in run ca-20261202T215758Z-a8f4735f, of which the
 * service's check withheld claims 0 and 1 as denials.
 */
const RECORDED = [
  "Es gibt keine Belege dafür, dass sich bei der Position 6107.35 (Chromosomale Microarray-Analyse, konstitutioneller Karyotyp) etwas geändert hat. Die Passagen belegen keine Änderung dieser Position.",
  "Die Passagen erwähnen keine Änderung der Texte oder Tarifpunkte für die Position 6107.35. Insbesondere wird keine Änderung der Spalte 'Limitationen' für diese Position dokumentiert.",
  "Die Passagen belegen keine Verbindung zwischen der Position 6107.35 und den Änderungen des Runden Tisches zur Kostendämpfung oder der Aktualisierung des Handbuchs zur AL, die ab dem 1. Juli 2026 in Kraft treten.",
  "Die Passagen erwähnen eine Änderung der Referenzierung in Positionen zur konstitutionellen genetischen Analyse, aber nur im Zusammenhang mit Hochdurchsatz-Sequenzierung und nicht mit Position 6107.35.",
];

describe("the live D1 test's denial predicate", () => {
  it("flags the two claims the service withheld as denials and no other", () => {
    expect(RECORDED.map((text) => deniesChange(text, "6107.35"))).toEqual([true, true, false, false]);
  });

  it("reads a denial as the service does", () => {
    expect(deniesChange("Für 6107.35 wurde der Text der Limitationen nicht geändert.", "6107.35")).toBe(true);
    // the tax points of 6107.35 did stay: a denial about the tariff alone is true
    expect(deniesChange("6107.35: keine Änderung der Taxpunkte.", "6107.35")).toBe(false);
    // a denial about another position, an open question
    expect(deniesChange("Die Taxpunkte von 4700.00 wurden nicht geändert.", "6107.35")).toBe(false);
    expect(deniesChange("Die Passagen nennen nicht, welche Änderung 6107.35 betrifft.", "6107.35")).toBe(false);
    // a sentence that points back to the position the claim named before
    expect(deniesChange("Zu 6107.35 gibt es Passagen. Sie belegen keine Änderung dieser Position.", "6107.35")).toBe(true);
  });
});
