import { AiContent } from "@/components/brand";
import { ROUTE_LABELS, usd } from "@/lib/agent-search";
import { ORDER_EVALUATION, ORDER_SINCE, ORIGINS, type OrderFacts } from "@/lib/evidence-order";

/**
 * The one line above a live answer: who ordered its sentences, with the way to the facts below it. It is one line high before the
 * order of a model arrives and after, so the answer under it never moves while it is read.
 */
export function OrderLine({ facts }: { facts: OrderFacts | null }) {
  return (
    <p className="text-xs text-muted" data-testid={facts ? "order-line" : "order-origin"} data-origin={facts?.origin ?? "fixed"} lang="de">
      {facts?.origin_text ?? ORIGINS.fixed}
      {facts ? (
        <>
          {" · "}
          <a href="#reihenfolge" className="text-blue underline underline-offset-2 hover:text-navy">
            Einzelheiten
          </a>
        </>
      ) : null}
    </p>
  );
}

/**
 * Where the order of the answer's sentences comes from. Without facts (no ordering asked) the
 * order is the fixed one of the code. With facts, on the labelled AI surface: the origin and its
 * fixed status, how many groups were offered and moved, the model step's usage and cost, the
 * content's SHA-256 that the ordering cannot change. No word of the model is in the facts.
 */
export function OrderView({ facts }: { facts: OrderFacts | null }) {
  if (!facts) {
    return (
      <p className="text-xs text-muted" data-testid="order-origin" data-origin="fixed">
        {ORIGINS.fixed}
      </p>
    );
  }
  const step = facts.steps[0];
  return (
    <AiContent className="ai-content-compact space-y-1 text-xs">
      <div id="reihenfolge" className="scroll-mt-16" data-testid="order-facts" data-status={facts.status} lang="de">
        <p className="font-semibold" data-testid="order-origin" data-origin={facts.origin}>
          {facts.origin_text}
        </p>
        <p data-testid="order-status">
          {facts.status_text}
          {facts.technical ? " (technischer Fehler, kein Ergebnis)" : ""}
        </p>
        <p data-testid="order-groups">
          {facts.groups} Gruppen angeboten, {facts.moved} umgeordnet
          {facts.route ? ` · ${ROUTE_LABELS[facts.route]}` : ""}
          {facts.model ? <span className="font-mono"> · {facts.model}</span> : null}
        </p>
        {step ? (
          <p className="font-mono" data-testid="order-step">
            {step.input_tokens ?? "nicht gemeldet"} / {step.output_tokens ?? "nicht gemeldet"} Tokens · {step.latency_ms} ms ·{" "}
            {step.cost_usd === null ? "nicht messbar" : usd(step.cost_usd)}
          </p>
        ) : null}
        <p data-testid="order-evaluation">{ORDER_EVALUATION}</p>
        <p data-testid="order-since">{ORDER_SINCE}</p>
        <p className="font-mono" data-testid="order-content" title={facts.content_sha256}>
          Inhalt SHA-256 {facts.content_sha256.slice(0, 16)}…
        </p>
      </div>
    </AiContent>
  );
}
