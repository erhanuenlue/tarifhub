/**
 * Runs the mock Change Analyst API plays as a configured API would (tests/mock-analyst.mjs, PUT /api/v1/mock/live-run): the steps
 * the progress route tells, and the response at the end. Only a test sets one; without it the mock stays the mock, says so, and
 * nothing of this is reachable. No model and no check runs. Each run is made from the stored run V02 of 20 December 2026
 * (fixtures/stored-runs/V02.json): its passages are the BAG's, its statements are that day's or carry the marker INVENTED.
 */
export const INVENTED = "Erfundene Aussage";

const passage = (p) => ({
  passage_id: p.passage_id, how: p.how, edition: p.edition, page: p.page, section: p.section, document_sha256: p.document_sha256, text: p.text,
});
const REASON = "Nicht alle Prüfmodelle haben die Aussage mit der erforderlichen Sicherheit bestätigt";
const claim = (index, text, citations, more = {}) => ({
  index, name: "Aussage " + (index + 1), text, citations, mark: "confirmed", confirmed_by: "judges", judged: true, anchors: [], ...more,
});

/** The response with these claims in place of V02's; every index without a claim is withheld. */
function answered(run, claims, statements) {
  const released = new Set(claims.map((c) => c.index));
  const held = Array.from({ length: statements }, (_, i) => i).filter((i) => !released.has(i));
  run.answer = { claims };
  run.verification = {
    ...run.verification, released: claims.length, statements, notice: null,
    summary: `${claims.length} von ${statements} Aussagen des Modells geprüft und übernommen`,
    not_released: held.map((index) => ({ where: "claims", index, name: "Aussage " + (index + 1), mark: "unconfirmed", cause: "judges_disagree", reason: REASON })),
  };
  return run;
}

/** A run that ended with neither a search of the model nor a draft. */
function withoutDraft(run, outcome, detail, calls) {
  const verification = { ...run.verification, released: 0, statements: 0, not_released: [], notice: null };
  return { ...run, outcome, detail, notice: null, answer: null, calls, searches: [], passages: run.passages.filter((p) => p.how !== "search"), verification };
}

const invented = (n, ids) => claim(n, `${INVENTED} ${n + 1} zu 4700.00 und 1368.00 mit eigenem Wortlaut.`, ids);
const many = (count) => (run) =>
  answered(run, Array.from({ length: count }, (_, i) => i).filter((i) => i % 5 !== 3).map((i) => invented(i, [run.passages[i % 10].passage_id, run.passages[(i * 3 + 1) % 10].passage_id].filter((id, k, all) => all.indexOf(id) === k))), count);

/** The searches of a run: the model's words with how many of V02's five found passages each brings. */
function searching(run, searches, attempt = 1) {
  const start = run.passages.filter((p) => p.how !== "search");
  const found = run.passages.filter((p) => p.how === "search");
  let at = 0;
  run.searches = searches.map(([query, n], i) => {
    const own = found.slice(at, (at += n));
    return { attempt, record: { round: i + 1, outcome: n ? "passages" : "no_new_passages", returned: own.map((p) => ({ passage_id: p.passage_id })) }, arguments: { query } };
  });
  run.passages = [...start, ...found.slice(0, at)];
  run.evidence.searches = { budget: 2, service: 0, model: searches.length, left: 2 - searches.length, attempts: attempt };
  const ids = new Set(run.passages.map((p) => p.passage_id));
  run.answer.claims = run.answer.claims.filter((c) => c.confirmed_by === "brief" || c.citations.every((id) => ids.has(id)));
  return answered(run, run.answer.claims, run.verification.statements);
}

const WORDS = "4700.00 Auftragstaxe Begründung Kürzung";
const RUNS = {
  /** V02 as it was. */
  v02: { change: (run) => run },
  twenty: { change: many(20) },
  "twenty-three": { change: many(23) },
  /** One statement the code confirmed at the amendment, for which the model named no passage or code took it away. */
  "code-confirmed": {
    change: (run) => {
      run.answer.claims[0] = { ...run.answer.claims[0], citations: [] };
      return run;
    },
  },
  "no-search": { change: (run) => searching(run, []) },
  "two-searches": { change: (run) => searching(run, [[WORDS, 3], ["Neugeborenen-Screening Geburtenzahlen Kosten pro Analyse", 2]]) },
  /** The code used both searches before the model was asked. */
  "none-left": {
    change: (run) => {
      searching(run, []);
      run.evidence.agent_search_rounds = 0;
      run.evidence.follow_ups = ["4700.00", "1368.00"].map((position, i) => ({ position, query: position, outcome: "passages", returned: [], added: i ? [run.passages[0].passage_id] : [] }));
      run.passages[0].how = "followup";
      return run;
    },
    steps: (steps, run) => [...run.evidence.follow_ups.map((f) => ({ step: "code_search", position: f.position, passages: f.added })), ...steps],
  },
  /** The first attempt was lost to thinking after a search of its own. */
  lost: {
    change: (run) => {
      searching(run, [[WORDS, 5]], 2);
      run.attempts = [
        { effort: "high", outcome: "incomplete_generation", detail: "stop_max_tokens", cost_usd: 0.65, searches: 1 },
        { effort: "low", outcome: "answer", detail: null, cost_usd: 0.16, searches: 1 },
      ];
      run.searches.unshift({ attempt: 1, record: { round: 1, outcome: "passages", returned: [] }, arguments: { query: "Suche des verlorenen Anlaufs" } });
      run.calls = [{ ...run.calls[1], stop_reason: "max_tokens" }, ...run.calls.map((c) => ({ ...c, effort: "low" }))];
      return run;
    },
    steps: (steps, run) => {
      const [start, ...rest] = steps;
      const lost = [{ step: "call", may_search: true }, { step: "search", query: "Suche des verlorenen Anlaufs", passages: [passage(run.passages[7])] }, { step: "call", may_search: true }];
      return [start, ...lost, { step: "again" }, ...rest];
    },
  },
  nothing: { change: (run) => answered(run, [], 4) },
  single: { change: (run) => answered(run, [run.answer.claims[9]].map((c) => ({ ...c, index: 0, name: "Aussage 1" })), 1) },
  /** It ends without a draft; the notice is the service's own. */
  fails: {
    change: (run) => ({
      ...run, outcome: "incomplete_generation", detail: "stop_max_tokens", answer: null, verification: { ...run.verification, released: 0, statements: 0, not_released: [] },
      notice: "Keine Antwort: Claude hat das Ausgabelimit von 32'000 Tokens in 2 Versuchen (Effort high, dann low) mit Nachdenken ausgeschöpft, bevor die Antwort vollständig war. Alle Versuche sind verbucht.",
    }),
    steps: (steps) => [...steps.slice(0, 4), { step: "failed", code: "incomplete_generation" }],
  },
  /** Refused before any call: another run holds the books. Nothing was asked of a model. */
  uncalled: {
    change: (run) => withoutDraft(run, "refused", "locked", []),
    steps: ([start]) => [start, { step: "failed", code: "refused" }],
  },
  /** The first call never came back, so nobody knows what the model would have done. */
  silent: {
    change: (run) => withoutDraft(run, "timeout", null, [{ ...run.calls[0], stop_reason: null, usage: null, cost_usd: 0 }]),
    steps: ([start]) => [start, { step: "call", may_search: true }, { step: "failed", code: "timeout" }],
  },
  refused: {
    problem: { status: 503, title: "Claude nicht freigegeben", detail: "the Claude route needs a key and TARIFHUB_ANALYST_LIMIT_USD above 0" },
    steps: () => [{ step: "failed", code: "refused_503" }],
  },
  /** The progress route knows nothing of the run. */
  unheard: { change: (run) => run, silent: true },
  queued: { change: (run) => run, steps: (steps) => [{ step: "waiting" }, { step: "loading" }, ...steps] },
  /** Neither check model could be asked: only what code confirms is shown. */
  "no-checks": {
    change: (run) => {
      answered(run, run.answer.claims.filter((c) => c.confirmed_by === "brief"), run.verification.statements);
      run.verification.notice =
        "Die Quellenprüfung lief nicht (kein Schlüssel für die Prüfmodelle). Übernommen ist nur, was der Code am amtlichen Änderungsdokument bestätigt; 13 von 15 Aussagen sind nicht übernommen.";
      run.verification.source_check = { ...run.verification.source_check, status: "off", judges: 0, latency_s: null, cost_usd: null };
      run.verification.second_check = { ...run.verification.second_check, status: "not_asked", asked: 0, withheld: 0, latency_s: null, cost_usd: 0 };
      return run;
    },
    replies: 0,
  },
};
export const LIVE_RUNS = Object.keys(RUNS);

/** Every fresh run says of each cited section where it names the asked position; a claim that cites others than V02 gets no line. */
const sourceLines = (run, lines) => (run.answer?.claims ?? []).flatMap((c) => (lines[c.citations.join(" ")] ? [{ index: c.index, lines: lines[c.citations.join(" ")] }] : []));

/** The steps a run tells and how it ends, from the stored run V02 and the service's own lines about the passages it cites
 * (fixtures/analyst-source-lines.json, written and held by tools/commentary_rag/test_position_link.py). */
export function liveRun(name, stored, lines) {
  const made = RUNS[name];
  const base = structuredClone(stored.served.run);
  delete base.replay;
  base.run_id = "ca-20261228T140500Z-00000001";
  if (made.problem) return { steps: made.steps(), problem: made.problem, silent: false };
  const run = made.change(base);
  run.position_links = sourceLines(run, lines);
  const byId = new Map(run.passages.map((p) => [p.passage_id, p]));
  const own = run.searches.filter((s) => s.attempt === undefined || s.attempt === run.evidence.searches.attempts);
  const rounds = run.evidence.agent_search_rounds;
  let given = run.passages.filter((p) => p.how !== "search").length;
  const steps = [{ step: "start", passages: run.passages.filter((p) => p.how !== "search").map(passage) }];
  own.forEach((s, i) => {
    const found = s.record.returned.map((r) => passage(byId.get(r.passage_id)));
    steps.push({ step: "call", may_search: i < rounds && given < 10 }, { step: "search", query: s.arguments.query, passages: found });
    given += found.length;
  });
  steps.push({ step: "call", may_search: own.length < rounds && given < 10 }, { step: "written", statements: run.verification.statements });
  steps.push({ step: "checking", models: made.replies === 0 ? 0 : 2 });
  for (let i = 0; i < (made.replies ?? 3); i++) steps.push({ step: "reply" });
  steps.push({ step: "done" });
  return { steps: made.steps ? made.steps(steps, run) : steps, response: run, silent: made.silent === true };
}
