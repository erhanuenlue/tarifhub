import { type Fraction, WHY_PANEL, type WhyPanel as Panel } from "@/lib/why-panel";

/**
 * "Warum die Belegantwort": the fixed panel beside the comparison path where a model writes the
 * answer. Every number is read from committed evidence (lib/why-panel.json, kept equal to its two
 * source files by a unit test); the words around them are fixed here. The author's 71 judgements
 * cover six selections of positions; the key pair_b names the ticket that made the sheet. No
 * pass-through rate is given for them: the statements the gate did not release were not judged.
 */
export function WhyPanel({ panel = WHY_PANEL }: { panel?: Panel }) {
  const { z4, pair_b: b } = panel;
  const qualified = z4.judges.flatMap((j, i) => (j.meets ? [judgeLabel(i)] : []));
  const notFull = b.teilweise + b.nicht_belegt;
  return (
    <section className="space-y-3 rounded-lg border border-line bg-card p-5 text-sm text-body" data-testid="why-panel" lang="de">
      <h2 className="text-base font-semibold text-navy">Warum die Belegantwort</h2>
      <p>
        Die Seite «Alle 174 Änderungen» zeigt keinen Satz, den ein Modell geschrieben hat. Diese Seite zeigt den Weg, in dem
        ein Modell die Antwort schreibt und ein Freigabeschritt Aussagen durchlässt. Gemessen wurde er so:
      </p>

      <div className="space-y-2" data-testid="why-z4">
        <h3 className="text-sm font-semibold text-navy">Geschützter Lauf Z4: vier Prüfmodelle gegen das Urteil des Autors</h3>
        <p>
          <span data-testid="why-z4-answers">{z4.answers}</span> Antworten des Modells hat der Autor als Referenz beurteilt (
          <span data-testid="why-z4-reference">
            {z4.reference.ja} ja, {z4.reference.teilweise} teilweise, {z4.reference.nein} nein
          </span>
          ). Dazu kamen <span data-testid="why-z4-control">{z4.control_answers}</span> Kontrollantworten mit je einem
          eingebauten Fehler. Schwellen: Kappa mindestens {z4.kappa_min.toFixed(1)}, falsche Annahme höchstens{" "}
          {z4.false_acceptance_max.toFixed(1)}.
        </p>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="text-muted">
              <tr>
                <th className="py-1 pr-3 font-medium">Prüfmodell</th>
                <th className="py-1 pr-3 font-medium">Kappa gegen den Autor</th>
                <th className="py-1 pr-3 font-medium">Kontrolle: falsch als «ja» angenommen</th>
                <th className="py-1 pr-3 font-medium">mit «teilweise» als Annahme</th>
                <th className="py-1 font-medium">Schwellen erfüllt</th>
              </tr>
            </thead>
            <tbody className="font-mono">
              {z4.judges.map((j, i) => (
                <tr key={i} className="border-t border-line" data-testid="why-judge" data-judge={i + 1}>
                  <td className="py-1 pr-3 font-sans">
                    {judgeLabel(i)} ({KINDS[j.kind] ?? j.kind})
                  </td>
                  <td className="py-1 pr-3" data-testid="why-kappa">{j.kappa.toFixed(2)}</td>
                  <td className="py-1 pr-3" data-testid="why-control-ja">{fraction(j.control_ja)}</td>
                  <td className="py-1 pr-3" data-testid="why-control-partly">{fraction(j.control_with_partly)}</td>
                  <td className="py-1" data-testid="why-meets">{j.meets ? "ja" : "nein"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="text-xs text-muted">Die Namen der Prüfmodelle stehen in der Quelldatei des Laufs.</p>
        <p data-testid="why-qualified">
          {qualified.length === 1
            ? `Nur ${qualified[0]} erfüllt die Schwellen; die anderen ${z4.judges.length - 1} Prüfmodelle verfehlen sie.`
            : `${qualified.length} von ${z4.judges.length} Prüfmodellen erfüllen die Schwellen.`}
        </p>
      </div>

      <div className="space-y-1" data-testid="why-pair-b">
        <h3 className="text-sm font-semibold text-navy">Modell schreibt: das Urteil des Autors über die freigegebenen Aussagen</h3>
        <p data-testid="why-pair-b-scope">
          {b.released} Aussagen aus sechs Auswahlen von Positionen, beurteilt am 19. Dezember 2026.
        </p>
        <p data-testid="why-pair-b-line">
          Von {b.released} freigegebenen Aussagen waren {notFull} nicht voll belegt ({b.teilweise} teilweise,{" "}
          {b.nicht_belegt} nicht belegt; {b.belegt} belegt).
        </p>
        <p className="text-xs text-muted">
          Nicht freigegebene Aussagen wurden nicht beurteilt: eine Durchlassquote folgt daraus nicht.
        </p>
      </div>

      <p className="text-xs text-muted">
        Grenzen: ein Beurteiler, der das System kennt; Entwicklungsmaterial; jede Antwort einmal erzeugt.
      </p>
      <ul className="space-y-0.5 text-xs text-muted" data-testid="why-sources">
        {panel.sources.map((s) => (
          <li key={s.path}>
            Quelle: <span className="font-mono">{s.path}</span>, SHA-256{" "}
            <span className="font-mono" title={s.sha256}>{s.sha256.slice(0, 12)}…</span>
          </li>
        ))}
      </ul>
    </section>
  );
}

const KINDS: Record<string, string> = { reasoning: "Begründungsmodell", typed: "typisiertes Modell" };

function judgeLabel(index: number): string {
  return `Prüfmodell ${index + 1}`;
}

function fraction(f: Fraction): string {
  return `${f.count} von ${f.of}`;
}
