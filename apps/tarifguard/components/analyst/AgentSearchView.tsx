import { AiContent } from "@/components/brand";
import { AGENT_NOT_EVALUATED, type AgentFacts, type AgentStep, costText, ROUTE_LABELS, usd } from "@/lib/agent-search";

/**
 * The search decision of the way "Agent", rendered only from an object lib/agent-search.ts parsed.
 * It sits on the labelled AI surface because a model made the decision it reports; but every word
 * in it is fixed by this page or by the schema's closed lists, and every number was computed by
 * code: whether the model searched again and how often (the searches that ran, and apart from them
 * the requests the model made, refused ones included), per search its status and ranked passage
 * IDs and what it added for the sentences the answer shows, per model step the model ID, the tokens
 * the provider reported, the latency and the cost priced from that usage. No search word, sentence
 * or error text of the model or the provider is in the object, so none can be shown here. What the model
 * decided, its cost and its run stay in sight; the ranked passage IDs of each search are closed under its status.
 * `mock`: the answer beside it carries the mode "Mock", so the decision is test data; that stands above its first value.
 */
export function AgentSearchView({ facts, mock = false }: { facts: AgentFacts; mock?: boolean }) {
  return (
    <AiContent className="space-y-4 rounded-lg p-5 text-sm">
      {/* the link above the answer leads here; the margin keeps the surface's AI label in view */}
      <section id="suchentscheid" className="scroll-mt-16" data-testid="agent-facts" data-run-id={facts.run_id} data-outcome={facts.outcome} lang="de">
        <header className="space-y-1">
          <h2 className="text-base font-semibold">Suchentscheid des Agenten</h2>
          {mock ? (
            <p className="rounded-md bg-warning/10 px-3 py-2 text-sm text-body" data-testid="mock-values">
              <span className="font-semibold text-warning">MOCK (Testdaten).</span> Kein LLM-Aufruf, verrechnet wurde nichts. Zeit, Tokens und
              Kosten sind Beispielwerte.
            </p>
          ) : null}
          <p className="text-xs">
            {/* where no model was asked, none works here */}
            {mock ? (
              "Im echten Betrieb entscheidet ein LLM"
            ) : facts.steps.length ? (
              <>
                <span className="font-semibold">Hier arbeitet ein Sprachmodell (KI).</span> Es entscheidet
              </>
            ) : (
              "Das Modell entscheidet"
            )}
            , ob und mit welchen Suchwörtern im Kommentar nachgesucht wird, auf Wunsch auch in welchen Ausgaben. Es schreibt keinen Satz dieser
            Seite; die Belegantwort oben steht vor seinem Entscheid fest und bleibt gleich.{mock ? "" : " Alle Angaben hier hat Code gezählt."}
          </p>
        </header>
        <dl className="mt-3 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-xs">
          <dt>Weg</dt>
          <dd data-testid="agent-route">{facts.route ? ROUTE_LABELS[facts.route] : "kein Modell"}</dd>
          <dt>Modell</dt>
          <dd className="font-mono" data-testid="agent-model">{facts.model ?? "kein Modell"}</dd>
          <dt>Ergebnis</dt>
          <dd data-testid="agent-outcome" data-technical={facts.technical ? "true" : "false"}>
            {facts.outcome_text}
            {facts.technical ? " (technischer Fehler, kein Ergebnis)" : ""}
          </dd>
          <dt>Nachgesucht</dt>
          <dd data-testid="agent-searched-again">
            {facts.searched_again ? "ja" : "nein"}, {facts.model_searches}{" "}
            {facts.model_searches === 1 ? "Nachsuche" : "Nachsuchen"} ausgeführt
          </dd>
          <dt>Suchaufträge</dt>
          <dd data-testid="agent-requests">
            {facts.model_requests} von {facts.allowed_searches} erlaubten Suchaufträgen
          </dd>
          <dt>Kosten</dt>
          <dd className="font-mono" data-testid="agent-cost" data-complete={facts.cost_complete ? "true" : "false"}>
            {costText(facts.cost_usd, facts.steps, facts.cost_complete)}
          </dd>
          <dt>Dauer</dt>
          <dd className="font-mono" data-testid="agent-elapsed">{seconds(facts.elapsed_ms)}</dd>
          <dt>Lauf</dt>
          <dd className="font-mono" data-testid="agent-run-id">{facts.run_id}</dd>
        </dl>
        <p className="mt-3 text-xs">
          <span className="font-medium">Was bringt die Nachsuche?</span>{" "}
          <span data-testid="agent-not-evaluated">{AGENT_NOT_EVALUATED}</span>
        </p>

        {facts.searches.length ? (
          <ol className="mt-4 space-y-2" data-testid="agent-searches">
            {facts.searches.map((search) => (
              <li
                key={search.number}
                className="rounded-md border border-line px-3 py-2"
                data-testid="agent-search"
                data-by={search.by}
                data-status={search.status}
              >
                <details>
                  <summary className="cursor-pointer font-medium">
                    {search.number === 0 ? "Einfache Suche (Ausgangslage)" : `Nachsuche ${search.number} des Modells`}:{" "}
                    <span data-testid="agent-search-status">{search.status_text}</span>
                  </summary>
                  {search.ranks.length ? (
                    <ol className="mt-1 space-y-0.5 font-mono text-xs">
                      {search.ranks.map((rank) => (
                        <li key={rank.rank} data-testid="agent-rank">
                          {rank.rank}. {rank.passage_id}
                        </li>
                      ))}
                    </ol>
                  ) : (
                    <p className="mt-1 text-xs" data-testid="agent-no-ranks">Keine Rangliste</p>
                  )}
                  <p className="mt-2 text-xs font-medium">Beitrag zu den gezeigten Kommentarsätzen</p>
                  {search.added.length ? (
                    <ul className="mt-1 space-y-0.5 text-xs">
                      {search.added.map((added) => (
                        <li key={added.approval} data-testid="agent-added" data-approval={added.approval} data-found={added.found}>
                          <span className="font-mono">{added.approval}</span>: {added.found}
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p className="mt-1 text-xs" data-testid="agent-no-sentences">Kein Kommentarsatz gezeigt</p>
                  )}
                </details>
              </li>
            ))}
          </ol>
        ) : (
          <p className="mt-3 text-xs" data-testid="agent-no-searches">Keine Suche ausgeführt</p>
        )}

        <div className="mt-4" data-testid="agent-steps">
          <p className="text-xs font-medium">Modellschritte</p>
          {facts.steps.length ? (
            <div className="mt-1 overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr>
                    <th className="pr-3 font-medium">Schritt</th>
                    <th className="pr-3 font-medium">Modell</th>
                    <th className="pr-3 font-medium">Eingabe-Tokens</th>
                    <th className="pr-3 font-medium">Ausgabe-Tokens</th>
                    <th className="pr-3 font-medium">Cache</th>
                    <th className="pr-3 font-medium">Dauer</th>
                    <th className="pr-3 font-medium">Kosten</th>
                  </tr>
                </thead>
                <tbody className="font-mono">
                  {facts.steps.map((step) => (
                    <StepRow key={step.number} step={step} />
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p className="mt-1 text-xs" data-testid="agent-no-steps">Kein Modellaufruf</p>
          )}
        </div>
      </section>
    </AiContent>
  );
}

const seconds = (ms: number) => (ms / 1000).toFixed(1) + " s";

function tokens(value: number | null): string {
  return value === null ? "nicht gemeldet" : String(value);
}

function StepRow({ step }: { step: AgentStep }) {
  const cache = [step.cache_creation_input_tokens, step.cache_read_input_tokens];
  return (
    <tr data-testid="agent-step" data-cost-basis={step.cost_basis}>
      <td className="pr-3">{step.number}</td>
      <td className="pr-3" data-testid="step-model">{step.model}</td>
      <td className="pr-3" data-testid="step-input">{tokens(step.input_tokens)}</td>
      <td className="pr-3" data-testid="step-output">{tokens(step.output_tokens)}</td>
      <td className="pr-3" data-testid="step-cache">
        {cache.every((c) => c === null) ? "nicht gemeldet" : `${tokens(cache[0])} / ${tokens(cache[1])}`}
      </td>
      <td className="pr-3" data-testid="step-latency">{seconds(step.latency_ms)}</td>
      <td className="pr-3" data-testid="step-cost">
        {step.cost_usd === null ? "nicht messbar" : usd(step.cost_usd)}
        {step.cost_basis === "lokal, keine Kosten" ? " (lokal, keine Kosten)" : ""}
      </td>
    </tr>
  );
}
