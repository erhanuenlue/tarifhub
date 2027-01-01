import Link from "next/link";

import type { AgentFacts } from "@/lib/agent-search";
import type { EvidenceAnswer } from "@/lib/evidence";
import type { StoredAnswer } from "@/lib/stored-shape";
import { WHY_PANEL } from "@/lib/why-panel";

/** Of the statements a model wrote and the gate released, those the author judged as not fully supported. */
const NOT_FULL = WHY_PANEL.pair_b.teilweise + WHY_PANEL.pair_b.nicht_belegt;

/** A model was asked and its search decision stands: not where no call was admitted or a technical failure left none. */
const decided = (facts: AgentFacts) => facts.steps.length > 0 && !facts.technical;

/** An answer that shows a value, a text or a sentence. One that was withheld whole holds notices alone: nothing was built. */
const built = (answer: EvidenceAnswer | StoredAnswer) =>
  [...answer.positions.flatMap((b) => [...b.elements]), ...(answer.pair?.elements ?? [])].some((e) => e.kind !== "notice");

/**
 * Above an evidence answer and never in it: who made it and why, and what the one model of this page decides, where it was
 * asked (`agent`: its facts, "waiting" while it searches, "none" where no decision came, null where it was not asked). The link
 * can be followed once the decision stands. What does not hold keeps its place without being shown, so that the answer below
 * never moves. In the mock no model is asked and the decision is test data, which the line says. The tax point is worth one
 * franc in both editions of the list (Analysenliste, chapter 3); no other text of this page says so. The two numbers are those
 * of the comparison page (lib/why-panel.json), never typed here.
 */
export function WhoWrites({
  answer,
  agent,
}: {
  answer: EvidenceAnswer | StoredAnswer;
  agent: AgentFacts | "waiting" | "none" | null;
}) {
  if (!built(answer)) return null;
  const ready = agent !== null && typeof agent !== "string" && decided(agent);
  return (
    <div className="space-y-1 text-sm text-body" lang="de" data-testid="who-writes">
      <p>
        <span className="font-semibold text-navy">Diese Antwort baut Code, kein Sprachmodell (KI),</span> aus amtlichen Werten
        und Sätzen des BAG. Ein Taxpunkt (TP) ist ein Franken.
      </p>
      <p className="text-xs text-muted" data-testid="why-code">
        Warum Code? Früher schrieb ein Modell die Antwort. Von {WHY_PANEL.pair_b.released} Aussagen, die unsere Prüfung durchliess,
        waren {NOT_FULL} nicht voll belegt (sechs Auswahlen von Positionen, Urteil des Autors, 19. Dezember 2026).{" "}
        <Link href="/change-analyst?ansicht=messung&teil=entwurf" className="text-blue underline underline-offset-2 hover:text-navy">
          Zur Messung
        </Link>
      </p>
      {agent !== null ? (
        <p className={ready || agent === "waiting" ? undefined : "invisible"} data-testid="model-part">
          {answer.mode === "Mock"
            ? "Danach folgt ein Suchentscheid aus Testdaten, kein LLM wird gefragt."
            : "Danach entscheidet ein Sprachmodell, ob und womit im Kommentar des BAG nachgesucht wird."}{" "}
          Diese Antwort bleibt gleich.{" "}
          <a href="#suchentscheid" className={`text-blue underline underline-offset-2 hover:text-navy ${ready ? "" : "invisible"}`}>
            Zum Suchentscheid
          </a>
        </p>
      ) : null}
    </div>
  );
}
