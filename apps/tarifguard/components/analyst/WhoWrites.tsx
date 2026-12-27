import Link from "next/link";

import type { AgentFacts } from "@/lib/agent-search";
import { WHY_PANEL } from "@/lib/why-panel";

/** Of the statements a model wrote and the gate released, those the author judged as not fully supported. */
const NOT_FULL = WHY_PANEL.pair_b.teilweise + WHY_PANEL.pair_b.nicht_belegt;

/** A model was asked and its search decision stands: not where no call was admitted or a technical failure left none. */
const decided = (facts: AgentFacts) => facts.steps.length > 0 && !facts.technical;

/**
 * Above an evidence answer and never in it: who made it and why, and what the one model of this page decides, where it was
 * asked (`agent`: its facts, "waiting" while it searches, null where it was not asked or no decision came). The link stands once
 * the decision does. The tax point is worth one franc in both editions of the list (Analysenliste, chapter 3); no other text of
 * this page says so. The two numbers are those of the comparison page (lib/why-panel.json), never typed here.
 */
export function WhoWrites({ agent }: { agent: AgentFacts | "waiting" | null }) {
  const ready = agent !== null && agent !== "waiting";
  return (
    <div className="space-y-1 text-sm text-body" lang="de" data-testid="who-writes">
      <p>
        <span className="font-semibold text-navy">Diese Antwort baut Code, kein Sprachmodell (KI),</span> aus amtlichen Werten
        und Sätzen des BAG. Ein Taxpunkt (TP) ist ein Franken.
      </p>
      <p className="text-xs text-muted" data-testid="why-code">
        Warum Code? Früher schrieb ein Modell die Antwort. Von {WHY_PANEL.pair_b.released} Aussagen, die unsere Prüfung durchliess,
        waren {NOT_FULL} nicht voll belegt (sechs Auswahlen von Positionen, Urteil des Autors, 19. Dezember 2026).{" "}
        <Link href="/change-analyst/vergleichsarm" className="text-blue underline underline-offset-2 hover:text-navy">
          Zur Messung
        </Link>
      </p>
      {agent === "waiting" || (ready && decided(agent)) ? (
        <p data-testid="model-part">
          Danach entscheidet ein Sprachmodell, ob und womit im Kommentar des BAG nachgesucht wird. Diese Antwort bleibt gleich.
          {ready ? (
            <>
              {" "}
              <a href="#suchentscheid" className="text-blue underline underline-offset-2 hover:text-navy">
                Zum Suchentscheid
              </a>
            </>
          ) : null}
        </p>
      ) : null}
    </div>
  );
}
