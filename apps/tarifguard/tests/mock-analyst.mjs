/**
 * Mock of the Change Analyst API (tools/commentary_rag/analyst_api.py) for the offline Playwright
 * smoke. Dependency-free Node http server. It answers from tests/fixtures/analyst-brief.json, a
 * brief captured once from the real API (public BAG documents), so the console's journey runs in
 * CI with no Python, no PDFs and no network. The LIVE test against the real API and originals is
 * e2e-live/ (playwright.analyst.config.ts). Port: MOCK_ANALYST_PORT or 8798.
 */
import { readdirSync, readFileSync } from "node:fs";
import { createServer } from "node:http";

import { LIVE_RUNS, liveRun } from "./mock-live.mjs";

const PORT = Number(process.env.MOCK_ANALYST_PORT) || 8798;
const FIXTURE = JSON.parse(readFileSync(new URL("./fixtures/analyst-brief.json", import.meta.url), "utf8"));
// The edition import (ADR-035): a job, a comparison and four position briefs (4700.00, 1368.00,
// 6107.35, 1474.10) from a real import of July 2026, replayed through the current code (the
// fixture's _provenance). The mock starts with January only; POST /imports runs a job that answers
// "running" once and is done on the next poll. As on the real API (analyst_store.start_job) one
// import runs at a time: a POST while one runs is refused (409), and GET /imports lists every job,
// newest first.
const IMPORT = JSON.parse(readFileSync(new URL("./fixtures/analyst-comparison.json", import.meta.url), "utf8"));
// That import cut the two commentaries into 11 and 29 passages; the index has cut them into 12 and 31 since. The page
// «Vorbereitung» shows today's index (lib/preparation.json), so the comparison names its counts too: one document, one number.
const INDEXED = JSON.parse(readFileSync(new URL("../lib/preparation.json", import.meta.url), "utf8")).documents;
for (const d of IMPORT.view.comparison.summary.index.coverage.documents) {
  d.passages = INDEXED.find((i) => i.sha256 === d.document_sha256).passages;
}
// A synthetic answer for 4700.00 in the comparison: hand-written claims with effective dates, no
// model call, whose verification is the service's own check (tools/commentary_rag/
// test_answer_check.py builds this file with product_evidence.verify and fails when it differs).
const DATES = JSON.parse(readFileSync(new URL("./fixtures/analyst-dates.json", import.meta.url), "utf8"));
// A synthetic run for 1368.00 in the comparison: after the service's follow-up the model asks for
// one search of its own (hand-written, no model call: the fixture's _provenance). The recorded
// runs hold no search of the model, and the console has to show one.
const SEARCH = JSON.parse(readFileSync(new URL("./fixtures/analyst-search.json", import.meta.url), "utf8"));
// MOCK runs of the Claude route (attempts, notice, one mark per statement), hand-written with no
// model or judge call (the fixture's _provenance). A test picks one through PUT /api/v1/mock/
// agent-case; the next answer for that run's position is that run, sent with mock: true.
const CLAUDE = JSON.parse(readFileSync(new URL("./fixtures/analyst-claude-cases.json", import.meta.url), "utf8"));
// The gated answers of issue #182, written by the service's own release gate
// (tools/commentary_rag/gate_replay.py; test_gate_replay.py fails when the file differs): live run
// ca-20261214T232220Z-a8be2e43 with and without the source check, sent as a stored run (replay),
// and a hand-written answer of which nothing holds (mock-...), sent with mock: true. "passages" is
// live run ca-20261215T232404Z-7a054e88 over the product's own passages (issue #189).
const GATE = JSON.parse(readFileSync(new URL("./fixtures/analyst-gate.json", import.meta.url), "utf8"));
// The runs the offline demo gate replays (e2e/demo-gate.spec.ts), each as "demo_<name>", the API's
// page view of every place their released statements open and the current stored brief of every
// position they ask about, all read from the real API (Z2 of the review of 352d7ce;
// tools/commentary_rag/build_console_fixture.py demo). While a demo run is the case, the drawer
// shows these briefs, also where IMPORT holds an earlier one (version 2) of the same position.
const DEMO = JSON.parse(readFileSync(new URL("./fixtures/analyst-demo.json", import.meta.url), "utf8"));
const DEMO_RUNS = Object.fromEntries(Object.entries(DEMO.runs).map(([name, run]) => ["demo_" + name, run.response]));
const CASES = { ...CLAUDE, ...GATE, ...DEMO_RUNS };
// The API's own page views of the passages of the run "passages" (GATE), one per passage text
// (tools/commentary_rag/passage_replay.py console; issue #186).
const PASSAGE_PAGES = JSON.parse(readFileSync(new URL("./fixtures/analyst-passages.json", import.meta.url), "utf8")).pages;
// The stored brief of 1006.00 and the API's page view of the amendment's row of it (page 4), both
// captured from the real API: the position of the case "amendment_only" (GATE, issue #194), whose one
// statement has no other place than that row.
const AMENDMENT = JSON.parse(readFileSync(new URL("./fixtures/analyst-amendment.json", import.meta.url), "utf8"));
// The stored briefs of 1012.00 and 6203.56 and the API's own page views of their in-force quotes:
// page 4 of July 2026 prints that sentence in 2.2 and again in 2.3, and each view marks the
// occurrence its brief counted; one more view asks for an occurrence the page does not hold (F05 of
// the review of 352d7ce; tools/commentary_rag/build_console_fixture.py pages, from the real API).
const OCCURRENCE = JSON.parse(readFileSync(new URL("./fixtures/analyst-occurrence.json", import.meta.url), "utf8"));
const POSITIONS = { ...IMPORT.positions, [AMENDMENT.position.code]: AMENDMENT.position, ...OCCURRENCE.positions };
const COUNTED = [...OCCURRENCE.pages, ...DEMO.pages];
const PAGES = { ...FIXTURE.pages, [AMENDMENT.page.sha256 + "/" + AMENDMENT.page.page]: AMENDMENT.page };
// The evidence answers (Belegantwort) of the real API, recorded from it (tools/commentary_rag/
// evidence_fixtures.py): each file is [revision 1, revision 2] of one question (stale-comparison
// only [revision 1]). "test-*" were recorded with TEST approvals, "empty-*" with none,
// "stale-comparison" is an answer whose comparison is stale (one notice), "stale-position" the pair
// 1368.00 + 4700.00 with 1368.00 stale, "missing-position" the same pair with no brief of 1368.00.
// "real-*" are the six questions with the approvals in effect, "changed-*" one position of each kind of the other
// 170 changed ones: a single position outside the six is answered from there in every variant.
// The mock serves them under a fresh answer ID per question,
// as the API mints one, with mode "Mock" (the console shows the server's mode, never its own) and
// the comparison asked for; nothing else of a recorded answer is changed.
const EVIDENCE_DIR = new URL("./fixtures/evidence/", import.meta.url);
const EVIDENCE = Object.fromEntries(
  readdirSync(EVIDENCE_DIR)
    .filter((name) => name.endsWith(".json"))
    .map((name) => [name.slice(0, -5), JSON.parse(readFileSync(new URL(name, EVIDENCE_DIR), "utf8"))]),
);
/** The service's own lines about the passages V02 cites (test_position_link.py), for the runs of mock-live.mjs. */
const SOURCE_LINES = JSON.parse(readFileSync(new URL("./fixtures/analyst-source-lines.json", import.meta.url), "utf8")).lines;
// The stored runs of 20 December 2026 as the real API serves them (tools/commentary_rag/stored_runs.py
// fixture; test_stored_runs.py fails when they differ): the list of the twelve runs and four runs
// the offline journeys open (P04, P05, V01, V02). Served as they are: their labels are the API's.
const STORED_DIR = new URL("./fixtures/stored-runs/", import.meta.url);
const STORED = Object.fromEntries(
  readdirSync(STORED_DIR)
    .filter((name) => name.endsWith(".json"))
    .map((name) => [name.slice(0, -5), JSON.parse(readFileSync(new URL(name, STORED_DIR), "utf8"))]),
);
/** The list of every changed position as a question (GET .../comparisons/{key}/questions), recorded. */
const QUESTION_LIST = JSON.parse(readFileSync(new URL("./fixtures/evidence-questions.json", import.meta.url), "utf8"));
/** Where the workbook and the PDF of the list do not say the same (GET .../comparisons/{key}/list-check), recorded for the
 * positions this mock has an answer to. */
const LIST_CHECK = JSON.parse(readFileSync(new URL("./fixtures/list-check.json", import.meta.url), "utf8"));
/** What the official files prove of a position number, on the same address, recorded for those positions and for the numbers the
 * tests look up. */
const LOOKUP = JSON.parse(readFileSync(new URL("./fixtures/position-lookup.json", import.meta.url), "utf8"));
/** The reading notes below an answer (GET .../comparisons/{key}/reading-notes), recorded for every question that has one. */
const READING_NOTES = JSON.parse(readFileSync(new URL("./fixtures/reading-notes.json", import.meta.url), "utf8"));
const CHANGED_POSITIONS = new Set(QUESTION_LIST.groups.flatMap((g) => g.positions.map((p) => p.code)));
/** This mock has no files: of any other number it says that it could not be checked, never that it is unchanged or in no file. */
const statusOf = (position) =>
  LOOKUP.status[position] ?? {
    position, state: CHANGED_POSITIONS.has(position) ? "geändert" : "nicht prüfbar", designation: null, tax_points: null, sources: [], stands_at: null,
  };
const comparedFiles = (position) =>
  LIST_CHECK.positions[position] ?? LOOKUP.positions[position] ?? { position, state: "nicht verglichen", columns: [] };
const EVIDENCE_VARIANTS = ["test", "empty", "real", "stale-comparison", "stale-position", "missing-position"];
// The variant of a question while no test has set one: "test" for the browser tests, "real" for `npm run dev:mock`.
const DEFAULT_VARIANT = process.env.MOCK_EVIDENCE ?? "test";
if (!EVIDENCE_VARIANTS.includes(DEFAULT_VARIANT)) throw new Error("MOCK_EVIDENCE: unknown variant " + DEFAULT_VARIANT);
const PAIR_A_ONLY = ["stale-comparison", "stale-position", "missing-position"];
const PAIRS = { "1368.00+4700.00": "pair-a", "1012.00+1745.00": "pair-b" };
/** The recorded answer of a question in a variant. */
function evidenceFixture(variant, positions) {
  const asked = [...positions].sort().join("+");
  const selection = PAIRS[asked] ?? asked;
  if (PAIR_A_ONLY.includes(variant)) return selection === "pair-a" ? EVIDENCE[variant] : undefined;
  return EVIDENCE[variant + "-" + selection] ?? EVIDENCE["changed-" + selection];
}
/** Every source of a recorded answer, in its overview, blocks, cards and bridges. */
function evidenceSources(answer) {
  const elements = [...answer.positions.flatMap((b) => b.elements), ...(answer.pair?.elements ?? []), ...answer.notices];
  const { names = [], statements = [] } = answer.overview ?? {};
  const named = (column, text) => ({ kind: "cell", column, text }); // a cell whose wording the answer shows verbatim
  const overview = [
    ...names.flatMap((n) => n.sources.map((source) => ({ source, card: { kind: "name", text: n.text } }))),
    ...statements.flatMap((s) => [...s.sources, ...(s.note?.sources ?? [])].map((source) => ({ source, card: null }))),
    ...statements.filter((s) => s.heading).flatMap((s) => s.sources.slice(-1).map((source) => ({ source, card: named(s.column, s.text) }))),
  ];
  return overview.concat(elements.flatMap((e) => [
    ...(e.sources ?? []).map((source) => ({ source, card: e })),
    ...(e.cells ?? []).map((c) => ({ source: c.source, card: named(c.column, c.text) })),
    ...(e.list_text ? [{ source: e.list_text.source, card: named(e.list_text.column, e.list_text.text) }] : []),
    ...(e.note?.sources ?? []).map((source) => ({ source, card: null })),
    ...(e.bridges ?? []).flatMap((b) => b.sources.map((source) => ({ source, card: null }))),
  ]));
}
const EVIDENCE_SOURCES = [
  ...Object.values(EVIDENCE).flat().flatMap(evidenceSources),
  ...(QUESTION_LIST.note?.sources ?? []).map((source) => ({ source, card: null })),
  // the places where the two files of the list do not say the same, and those of the general change
  ...[...Object.values(LIST_CHECK.positions), ...Object.values(LOOKUP.positions)].flatMap((p) => p.columns).flatMap((c) => [
    ...c.workbook.places.map(({ source }) => ({ source, card: { kind: "cell", column: c.column, text: c.workbook.text } })),
    ...c.pdf.places.map(({ source }) => ({ source, card: null })),
  ]),
  ...["before", "after", "commentary"].map((k) => ({ source: LIST_CHECK.body.general_change[k].source, card: null })),
  // and those the page shows of a number looked up, an unchanged one: its tax points and its name in the workbook, its number in the PDF
  ...Object.values(LOOKUP.status).filter((s) => s.state === "unverändert").flatMap((s) => s.sources.flatMap((source) =>
    source.mode === "cells"
      ? [["TP", s.tax_points], ["Bezeichnung", s.designation]].map(([column, text], i) => ({ source: { ...source, cells: [source.cells[i]] }, card: { kind: "cell", column, text } }))
      : [{ source, card: null }])),
  // and of a number that is no position the places that print it; of a cell's text this mock knows the number alone
  ...Object.values(LOOKUP.status).filter((s) => s.stands_at).flatMap((s) => s.sources.map((source) => ({ source, card: { kind: "cell", column: s.stands_at.column, text: s.position } }))),
  ...Object.values(READING_NOTES.notes).flat().flatMap((n) => n.sources.map(({ source }) => ({ source, card: null }))),
];
const placeKey = (sha, page, mode, find, occurrence) => [sha, page, mode, JSON.stringify(find), occurrence ?? ""].join("/");
// A page view for every page place the recorded answers name: the asked mode, found, one box. A
// stand-in, as the page image is: the real API's view of the place is its own (e2e-live/).
const EVIDENCE_PAGES = new Map(
  EVIDENCE_SOURCES.filter(({ source }) => source.mode !== "cells").map(({ source: s }) => [
    placeKey(s.document_sha256, s.page, s.mode, s.find, s.mode === "text" ? s.occurrence : null),
    {
      sha256: s.document_sha256, page: s.page, pages: Math.max(999, s.page), width: 595, height: 842, mode: s.mode,
      found: true, boxes: [{ x0: 0.08, y0: 0.42, x1: 0.92, y1: 0.47 }],
      image: "/api/v1/sources/" + s.document_sha256 + "/pages/" + s.page + "/image",
    },
  ]),
);
// The workbook row of a text card's cell or of a position's name, where the captured brief holds no real
// view of it: the cell of the column with the wording the answer took from that edition.
const EVIDENCE_CELLS = {};
for (const { source: s, card } of EVIDENCE_SOURCES) {
  if (s.mode !== "cells" || !["text", "name", "cell"].includes(card?.kind)) continue;
  const from = card.kind === "text" && s.edition === card.change.from_edition;
  const [column, cell, raw] =
    card.kind === "name"
      ? ["Bezeichnung", s.cells[0], card.text]
      : card.kind === "cell"
        ? [card.column, s.cells[0], card.text]
      : [card.column, from ? card.from_cell : card.to_cell, (from ? card.from_text : card.to_text) || null];
  const row = (EVIDENCE_CELLS[s.document_sha256 + "/" + s.position] ??= {
    sha256: s.document_sha256, edition: s.edition, sheet: "Deutsch", position: s.position, row: Number(cell.replace(/^[A-Z]+/, "")), cells: [],
  });
  if (!row.cells.some((c) => c.cell === cell)) row.cells.push({ column, cell, raw, contract_value: null });
}
const state = {
  imports: 0, polls: 0, made: [], at: 0, agentCase: null,
  // the evidence case the tests set (PUT /api/v1/mock/evidence-case): its variant, a delay of the
  // search, a problem in place of an answer, and the agent-runs route answering a status of its own
  evidence: null, answers: new Map(), answerSeq: 0,
  // a scripted run the tests set (PUT /api/v1/mock/live-run): while one is set, the mock answers as a configured API does
  live: null, runs: new Map(),
};
/** The runs of the switch: each POST plays the script once, a step every `stepMs`, or by hand (PUT /api/v1/mock/live-step). */
function startLive(req, res, body) {
  const { name, stepMs } = state.live;
  const { steps, response, problem: refused, silent } = liveRun(name, STORED.V02, SOURCE_LINES);
  const run = { steps, told: [], silent, from: Date.now() };
  if (typeof body.progress === "string") state.runs.set(body.progress, run);
  run.next = () => {
    if (run.told.length >= steps.length) return;
    run.told.push({ at_ms: Date.now() - run.from, ...steps[run.told.length] });
    if (run.told.length < steps.length) return stepMs ? setTimeout(run.next, stepMs) : undefined;
    if (refused) return problem(res, refused.status, refused.title, refused.detail);
    // the end the page waits for: this run, asked now, for the positions it was asked about
    send(res, 200, { ...response, created_at: new Date(run.from).toISOString(), elapsed_ms: Date.now() - run.from, provider: { ...response.provider, ...state.live?.provider } });
  };
  state.current = run;
  if (stepMs) setTimeout(run.next, stepMs);
}
// "Erneut importieren" after the first import: the second job builds a new derivation under a new
// key (without 1474.10, so a position the new comparison lacks is closed), and the first
// comparison is listed as built by an earlier one (current: false); every later job changes nothing.
const KEY = IMPORT.view.comparison.comparison_key;
const NEW_KEY = "0".repeat(8) + KEY.slice(8);
const NEW_VIEW = {
  ...IMPORT.view,
  comparison: { ...IMPORT.view.comparison, comparison_key: NEW_KEY },
  positions: IMPORT.view.positions.filter((p) => p.code !== "1474.10"),
};
const rebuilt = () => state.imports > 2 || (state.imports === 2 && state.polls > 1);
// The latest import runs until it has been asked for twice: the second answer says "done".
const running = () => state.imports > 0 && state.polls < 2;
// A job is one record from its start to its end, as on the real API. Its ID and its creation
// time are made once, when its POST is accepted (analyst_store.start_job: the ID carries that
// time), and its report names it (edition_import.public_job). Its end is written once too: here
// when it is first reported done, since nothing runs in this mock. The fixture's two states are
// of two recorded jobs: each answer takes its steps and counts from one of them and its ID and
// times from the job it is of.
const time = (at) => at.toISOString().replace("Z", "000+00:00"); // as the API writes a time
// The mock's clock never goes back, although the machine's may. So an import started later is
// never older than one started before it, and listing the one started last first is the order
// of the store (created_at DESC, job_id DESC: between equal times the counter in the ID decides).
const now = () => new Date((state.at = Math.max(state.at, Date.now())));
function accept() {
  const at = now();
  state.imports += 1;
  state.polls = 0;
  const job_id = "imp-" + at.toISOString().replace(/[-:]|\.\d+/g, "") + "-" + String(state.imports).padStart(8, "0");
  state.made.push({ job_id, created_at: time(at), finished_at: null });
}
// The n-th job:
const jobAt = (n, kind) => {
  const { job_id, created_at, finished_at } = state.made[n - 1];
  if (kind !== "done") return { ...IMPORT.job_running, job_id, created_at };
  const report = { ...IMPORT.job_done.report, job_id, ...(n < 2 ? {} : { comparison_key: NEW_KEY }) };
  return { ...IMPORT.job_done, job_id, created_at, finished_at, report };
};
const job = (kind) => jobAt(state.imports, kind);
// A comparison names the import that stored it, as in the real store (analyst_store.
// save_comparison, which also writes the time of that moment). Here its time is that import's
// creation time. The first import builds the first comparison and the second the new one. Every
// later import finds the new one stored and builds none, so it stays the second import's.
const built = (comparison, n) => ({ ...comparison, job_id: state.made[n - 1].job_id, created_at: state.made[n - 1].created_at });
const FIRST = () => built(IMPORT.view.comparison, 1);
const NEW = () => built(NEW_VIEW.comparison, 2);

// Sources whose local bytes no longer match the manifest: a made-up hash, and the January list
// PDF of the fixture, so the console's "Quelle weicht ab" state can be walked in the browser.
const TAMPERED = new Set(["f".repeat(64), "d23c7fa737c34a37e84a6e722e99fc9f4aaf3d64f34caf407c03d92576007895"]);
// The page image stand-in: a page-sized SVG that says it is the mock's, not a picture of the
// original (issue #136). The console shows it in an <img>, as it shows the real API's PNG. Every line
// says it again: /change-analyst shows a strip of the page alone.
const MOCK_LINES = Array.from({ length: 54 }, (_, i) => 48 + i * 14).filter((y) => y < 364 || y > 456)
  .map((y) => `<text x="83" y="${y}" font-family="Inter, sans-serif" font-size="10" fill="#475569">Mock-Seitenbild, kein Bild des Originals</text>`).join("");
const pageImage = (page) =>
  `<svg xmlns="http://www.w3.org/2000/svg" width="595" height="842" viewBox="0 0 595 842">` +
  `<rect width="595" height="842" fill="#ffffff" stroke="#E2E8F0" stroke-width="2"/>` +
  `<text x="297.5" y="400" text-anchor="middle" font-family="Inter, sans-serif" font-size="28" fill="#0C4A6E">Mock-Seitenbild</text>` +
  `<text x="297.5" y="440" text-anchor="middle" font-family="Inter, sans-serif" font-size="18" fill="#475569">Seite ${Number(page)}: kein Bild des Originals</text>` +
  MOCK_LINES + `</svg>`;

function send(res, status, body, type = "application/json") {
  res.writeHead(status, { "content-type": type });
  res.end(typeof body === "string" || Buffer.isBuffer(body) ? body : JSON.stringify(body));
}

function problem(res, status, title, detail) {
  send(res, status, { type: "about:blank", title, status, detail }, "application/problem+json");
}

function readBody(req, then) {
  let body = "";
  req.on("data", (c) => (body += c));
  req.on("end", () => {
    let parsed;
    try {
      parsed = body ? JSON.parse(body) : undefined;
    } catch {
      parsed = undefined;
    }
    then(parsed);
  });
}

const EVIDENCE_POSITION = /^\d{4}\.\d{2}$/;
/** The question of an evidence answer, checked as the API checks it (analyst_api._evidence_question). */
function evidenceQuestion(body) {
  if (!body || typeof body !== "object" || Array.isArray(body)) return null;
  const keys = Object.keys(body).sort();
  if (keys.join(",") !== "comparison,positions") return null;
  const { comparison, positions } = body;
  if (typeof comparison !== "string" || !/^[0-9a-f]{64}$/.test(comparison)) return null;
  if (!Array.isArray(positions) || positions.length < 1 || positions.length > 2) return null;
  if (!positions.every((p) => typeof p === "string" && EVIDENCE_POSITION.test(p))) return null;
  if (new Set(positions).size !== positions.length) return null;
  return { comparison, positions: [...positions].sort() };
}

/** A recorded revision as the mock serves it: the question's ID and comparison, mode "Mock". */
function served(revision, id, comparison) {
  return { ...structuredClone(revision), answer_id: id, mode: "Mock", question: { ...revision.question, comparison_key: comparison } };
}

// The search way "Agent" (POST /api/v1/evidence-answers/{id}/agent, tools/commentary_rag/
// agent_search.py): the mock stands in for the API and its model provider at once. Its scripted
// model searches twice; each search ranks the passages of the recorded answer's cards and simple
// search in a fixed rotation, so what a search adds is computed as agent_search.contributions
// computes it. Usage is a fixed script, priced at the Claude route's rates (USD 4 per million input
// tokens, USD 20 per million output tokens). The agent case of the tests (PUT evidence-case,
// "agent"): "searched" (the default), "finished" (the model stops at once), "not_configured" (no
// provider), "injected" (a response with a false tariff sentence in an extra field and as a status
// text: the console must refuse it, not show it).
const AGENT_WAY = "Agent: das Modell entscheidet über die Nachsuche";
const AGENT_OUTCOMES = {
  finished: "Modell hat die Suche beendet",
  searches_used: "Alle erlaubten Suchaufträge gebraucht",
  not_configured: "Modell nicht eingerichtet oder nicht freigegeben",
  search_unavailable: "Einfache Suche nicht ausgeführt: keine Nachsuche",
};
const AGENT_STEPS = [
  [2140, 186],
  [3010, 154],
  [3920, 41],
];
const AGENT_FALSE = "Die Position 1368.00 kostet ab sofort 99.9 TP und gilt rückwirkend ab 1. Januar 2020.";
const usdOf = ([input, output]) => Math.round((input * 4 + output * 20)) / 1e6;

/** Each commentary sentence a revision shows, once, with the passage IDs of its parts. */
function shownSentences(answer) {
  const out = new Map();
  for (const e of [...answer.positions.flatMap((b) => b.elements), ...(answer.pair?.elements ?? [])]) {
    if (e.kind === "commentary" && !out.has(e.approval)) out.set(e.approval, new Set(e.segments.map((s) => s.passage_id)));
  }
  return [...out.entries()];
}

function contributions(runs, shown) {
  const before = new Set();
  return runs.map((ranks) => {
    const row = shown.map(([approval, parts]) => {
      if (ranks === null) return { approval, found: "nicht ermittelt" };
      const fresh = [...parts].filter((p) => ranks.includes(p) && !before.has(p));
      const found = parts.size && fresh.length === parts.size ? "alle Teile" : fresh.length ? "einzelne Teile" : "kein Teil";
      return { approval, found };
    });
    if (ranks !== null) ranks.forEach((p) => before.add(p));
    return row;
  });
}

function foundAfter(runs, shown) {
  const ranked = new Set(runs.filter(Boolean).flat());
  return shown.map(([approval, parts]) => {
    const hit = [...parts].filter((p) => ranked.has(p));
    return { approval, found: parts.size && hit.length === parts.size ? "alle Teile" : hit.length ? "einzelne Teile" : "kein Teil" };
  });
}

/** The agent's facts beside revision 2 of the asked answer, for the agent case the tests set. */
function agentFacts(second, id, comparison, seq) {
  const answer = served(second, id, comparison);
  const agentCase = state.evidence?.agent ?? "searched";
  const shown = shownSentences(answer);
  const ran = answer.search.state === "ausgeführt" && answer.search.runs.length;
  const initial = ran ? answer.search.runs[0].ranks.map((r) => r.passage_id) : null;
  const runId = "as-" + seq.toString(16).padStart(16, "0");
  const base = { schema: "agent-search/1", answer_id: id, run_id: runId, way: AGENT_WAY, allowed_searches: 2 };
  if (!ran || agentCase === "not_configured") {
    const outcome = ran ? "not_configured" : "search_unavailable";
    const runs = initial ? [initial] : [];
    const added = contributions(runs, shown);
    return {
      ...base, route: null, model: null, searched_again: false, model_searches: 0, model_requests: 0,
      searches: runs.map((ranks, n) => ({
        number: n, by: "Einfache Suche", status: "ranked", status_text: "ausgeführt",
        ranks: ranks.map((passage_id, i) => ({ rank: i + 1, passage_id })), added: added[n],
      })),
      after: runs.length ? foundAfter(runs, shown) : shown.map(([approval]) => ({ approval, found: "nicht ermittelt" })),
      steps: [], outcome, outcome_text: AGENT_OUTCOMES[outcome], technical: outcome === "not_configured",
      cost_usd: 0, cost_complete: true, elapsed_ms: 0, answer,
    };
  }
  const pool = [...new Set([...shown.flatMap(([, parts]) => [...parts]), ...initial])].sort();
  const rotated = (k) => [...pool.slice(k), ...pool.slice(0, k)].slice(0, 10);
  const searches = agentCase === "finished" ? 0 : 2;
  const runs = [initial, ...Array.from({ length: searches }, (_, n) => rotated((n + 1) * 3 % Math.max(pool.length, 1)))];
  const added = contributions(runs, shown);
  const steps = AGENT_STEPS.slice(0, searches === 0 ? 1 : 2).map(([input, output], n) => ({
    number: n + 1, model: "claude-opus-5-5", input_tokens: input, output_tokens: output,
    cache_creation_input_tokens: 0, cache_read_input_tokens: 0, latency_ms: 4200 + 900 * n,
    cost_usd: usdOf([input, output]), cost_basis: "usage", stop: searches === 0 ? "end_turn" : "tool_use",
  }));
  const outcome = searches === 0 ? "finished" : "searches_used";
  const facts = {
    ...base, route: "claude", model: "claude-opus-5-5", searched_again: searches > 0, model_searches: searches,
    model_requests: searches,
    searches: runs.map((ranks, n) => ({
      number: n, by: n === 0 ? "Einfache Suche" : "Modell", status: "ranked", status_text: "ausgeführt",
      ranks: ranks.map((passage_id, i) => ({ rank: i + 1, passage_id })), added: added[n],
    })),
    after: foundAfter(runs, shown), steps, outcome, outcome_text: AGENT_OUTCOMES[outcome], technical: false,
    cost_usd: Math.round(steps.reduce((sum, s) => sum + s.cost_usd, 0) * 1e6) / 1e6, cost_complete: true,
    elapsed_ms: steps.reduce((sum, s) => sum + s.latency_ms, 0) + 310, answer,
  };
  if (agentCase === "injected") {
    // what a model's words would look like if a server let them through: never to be shown
    facts.searches[1] = { ...facts.searches[1], status_text: AGENT_FALSE, query: AGENT_FALSE };
    facts.reasoning = AGENT_FALSE;
  }
  return facts;
}

function evidenceFailure(res, on) {
  const fail = state.evidence?.fail;
  if (!fail || fail.on !== on) return false;
  problem(res, fail.status, fail.title, fail.detail);
  return true;
}

createServer((req, res) => {
  const url = new URL(req.url, "http://mock");
  if (req.method === "POST" && url.pathname === "/api/v1/evidence-answers") {
    return readBody(req, (body) => {
      if (evidenceFailure(res, "answer")) return;
      const question = evidenceQuestion(body);
      const refused = "name a stored comparison (64 hex digits) and one or two positions in the BAG notation";
      if (!question) return problem(res, 422, "Auswahl nicht möglich", refused);
      const recorded = evidenceFixture(state.evidence?.variant ?? DEFAULT_VARIANT, question.positions);
      if (!recorded) return problem(res, 404, "Kein Mock-Fall", question.positions.join("+"));
      state.answerSeq += 1;
      const id = "ea-" + state.answerSeq.toString(16).padStart(16, "0");
      state.answers.set(id, { recorded, comparison: question.comparison });
      setTimeout(() => send(res, 200, served(recorded[0], id, question.comparison)), 150);
    });
  }
  const search = /^\/api\/v1\/evidence-answers\/([^/]+)\/search$/.exec(url.pathname);
  if (req.method === "POST" && search) {
    return readBody(req, () => {
      if (evidenceFailure(res, "search")) return;
      const asked = /^ea-[0-9a-f]{16}$/.test(search[1]) ? state.answers.get(search[1]) : undefined;
      if (!asked) return problem(res, 404, "Antwort unbekannt", "no evidence answer with this ID");
      // a stale comparison runs no search: its revision 2 is revision 1 again, as on the API
      const second = asked.recorded[1] ?? { ...asked.recorded[0], revision: 2 };
      setTimeout(() => send(res, 200, served(second, search[1], asked.comparison)), state.evidence?.searchDelayMs ?? 400);
    });
  }
  const agent = /^\/api\/v1\/evidence-answers\/([^/]+)\/agent$/.exec(url.pathname);
  if (req.method === "POST" && agent) {
    return readBody(req, () => {
      if (evidenceFailure(res, "agent")) return;
      const asked = /^ea-[0-9a-f]{16}$/.test(agent[1]) ? state.answers.get(agent[1]) : undefined;
      if (!asked) return problem(res, 404, "Antwort unbekannt", "no evidence answer with this ID");
      const second = asked.recorded[1] ?? { ...asked.recorded[0], revision: 2 };
      state.agentSeq = (state.agentSeq ?? 0) + 1;
      const facts = agentFacts(second, agent[1], asked.comparison, state.agentSeq);
      setTimeout(() => send(res, 200, facts), state.evidence?.searchDelayMs ?? 600);
    });
  }
  // The model's ordering (POST .../order, tools/commentary_rag/evidence_order.py): the recorded
  // answers hold no two sentences of one position and role, so the mock's answer is the fixed
  // order ("nothing_to_order") as revision 3. The order case "tampered" answers with a revision 3
  // whose one commentary sentence is a false one: the console must refuse it.
  const ordered = /^\/api\/v1\/evidence-answers\/([^/]+)\/order$/.exec(url.pathname);
  if (req.method === "POST" && ordered) {
    return readBody(req, () => {
      if (evidenceFailure(res, "order")) return;
      const asked = /^ea-[0-9a-f]{16}$/.test(ordered[1]) ? state.answers.get(ordered[1]) : undefined;
      if (!asked) return problem(res, 404, "Antwort unbekannt", "no evidence answer with this ID");
      const second = asked.recorded[1] ?? { ...asked.recorded[0], revision: 2 };
      const answer = { ...served(second, ordered[1], asked.comparison), revision: 3 };
      if (state.evidence?.order === "tampered") {
        const card = [...answer.positions.flatMap((b) => b.elements), ...(answer.pair?.elements ?? [])].find((e) => e.kind === "commentary");
        if (card) card.text = AGENT_FALSE;
      }
      state.orderSeq = (state.orderSeq ?? 0) + 1;
      const facts = {
        schema: "evidence-order/1", answer_id: ordered[1], run_id: "eo-" + state.orderSeq.toString(16).padStart(16, "0"),
        route: null, model: null, origin: "fixed", origin_text: "Feste Reihenfolge (Code)", status: "nothing_to_order",
        status_text: "Nichts zu ordnen: feste Reihenfolge", technical: false, groups: 0, moved: 0, steps: [],
        cost_usd: 0, cost_complete: true, elapsed_ms: 0, content_sha256: "0".repeat(64), answer,
      };
      setTimeout(() => send(res, 200, facts), 300);
    });
  }
  // Not a call of the real API, and one the console does not forward: the evidence case of the
  // next questions. {"variant": "test" | "empty" | "stale-comparison" | "stale-position" | "missing-position" | null,
  // "search_delay_ms": n, "fail": {"on": "answer" | "search" | "agent", "status", "title", "detail"},
  // "agent_runs": status, "agent": "searched" | "finished" | "not_configured" | "injected",
  // "live_runs": true, "order": "tampered"}.
  // null goes back to the default (DEFAULT_VARIANT, no failure).
  if (req.method === "PUT" && url.pathname === "/api/v1/mock/evidence-case") {
    return readBody(req, (body) => {
      const variant = body?.variant ?? null;
      if (variant !== null && !EVIDENCE_VARIANTS.includes(variant)) return problem(res, 404, "Kein Mock-Fall", String(variant));
      state.evidence =
        variant === null
          ? null
          : {
              variant,
              searchDelayMs: Number.isInteger(body.search_delay_ms) ? body.search_delay_ms : undefined,
              fail: body.fail ?? null,
              agentRuns: Number.isInteger(body.agent_runs) ? body.agent_runs : null,
              agent: ["searched", "finished", "not_configured", "injected"].includes(body.agent) ? body.agent : "searched",
              liveRuns: body.live_runs === true,
              order: body.order === "tampered" ? "tampered" : null,
            };
      send(res, 204, "");
    });
  }
  // Not calls of the real API, and none the console forwards: {"run": "<name of tests/mock-live.mjs>" | null, "step_ms": n (0: by
  // hand), "route": "claude" | "local"} makes the mock behave like a configured API, and live-step moves the run on by hand.
  if (req.method === "PUT" && url.pathname === "/api/v1/mock/live-run") {
    return readBody(req, (body) => {
      const name = body?.run ?? null;
      if (name !== null && !LIVE_RUNS.includes(name)) return problem(res, 404, "Kein Mock-Fall", String(name));
      const provider = body?.route === "local" ? { route: "local", model: "qwen3.5:9b-q4_K_M" } : { route: "claude", model: "claude-opus-5-5" };
      state.live = name === null ? null : { name, stepMs: Number.isInteger(body.step_ms) ? body.step_ms : 300, provider, configured: body.configured !== false };
      state.current = null;
      send(res, 204, "");
    });
  }
  if (req.method === "PUT" && url.pathname === "/api/v1/mock/live-step") {
    state.current?.next();
    return send(res, 200, { step: state.current?.told.at(-1)?.step ?? null, left: state.current ? state.current.steps.length - state.current.told.length : 0 });
  }
  if (req.method === "GET" && url.pathname.startsWith("/api/v1/agent-runs/progress/")) {
    const run = state.runs.get(url.pathname.split("/").pop());
    if (!run || run.silent) return problem(res, 404, "Lauf unbekannt", "no run in memory under this token");
    return send(res, 200, { elapsed_ms: Date.now() - run.from, steps: run.told });
  }
  if (req.method === "POST" && url.pathname === "/api/v1/agent-runs" && state.live) return readBody(req, (body) => startLive(req, res, body ?? {}));
  if (req.method === "POST" && url.pathname === "/api/v1/agent-runs" && state.evidence?.agentRuns) {
    return problem(res, state.evidence.agentRuns, "Agent nicht verfügbar", "the mock's agent-runs route is switched off");
  }
  if (req.method === "POST" && url.pathname === "/api/v1/agent-runs") {
    let body = "";
    req.on("data", (c) => (body += c));
    req.on("end", () => {
      const request = JSON.parse(body || "{}");
      const positions = request.positions ?? [];
      // mock: the signal that this answer is one of the mock's own hand-written runs, not one
      // generated now. The real API never sends it; the console labels such an answer as a mock.
      const run = CASES[state.agentCase];
      if (run && positions.some((p) => run.question.includes(p))) {
        const stored = run.run_id.startsWith("ca-"); // a real run's ID
        return setTimeout(() => send(res, 200, { ...run, ...(stored ? { replay: true } : { mock: true }) }), 400);
      }
      const answer = !request.comparison
        ? FIXTURE.agent // captured once
        : positions.includes("4700.00")
          ? DATES.comparison
          : positions.includes("1368.00")
            ? SEARCH.run
            : IMPORT.agent;
      // replay: the signal that this answer is a stored run, not one generated now; the console
      // labels it as a replay (issue #136). On this route only the mock sends it: a run the real API
      // generates carries neither replay nor mock. The real API sends it on its stored-runs route,
      // with the comparison runs of 20 December 2026. With the evidence case's live_runs the mock
      // answers as the API does with a provider behind it (a mock one): the same recorded run,
      // without the flag, so the console labels it LIVE.
      const live = state.evidence?.liveRuns === true;
      // the runs of 4700.00 and 1368.00 are hand-written, no recording: they go out as mock
      const origin = answer.run_id.startsWith("synthetisch-") ? { mock: true } : { replay: true };
      setTimeout(() => send(res, 200, live ? { ...answer } : { ...answer, ...origin }), 400);
    });
    return;
  }
  if (req.method === "POST" && url.pathname === "/api/v1/imports") {
    if (running()) return problem(res, 409, "Import läuft bereits", "import " + job("running").job_id + " is still running");
    accept();
    return send(res, 202, job("running"));
  }
  // Not a call of the real API, and one the console does not forward: the MOCK run of the Claude
  // route the next answer for its position is ({"case": null} goes back to the stored runs).
  if (req.method === "PUT" && url.pathname === "/api/v1/mock/agent-case") {
    let body = "";
    req.on("data", (c) => (body += c));
    req.on("end", () => {
      const name = JSON.parse(body || "{}").case ?? null;
      if (name !== null && (name.startsWith("_") || !(name in CASES))) return problem(res, 404, "Kein Mock-Fall", String(name));
      state.agentCase = name;
      send(res, 204, "");
    });
    return;
  }
  // Not a call of the real API, and one the console does not forward: the mock forgets its
  // imports, for a control that needs an installation on which none has run.
  if (req.method === "DELETE" && url.pathname === "/api/v1/imports") {
    state.imports = 0;
    state.polls = 0;
    state.made.length = 0;
    return send(res, 204, "");
  }
  const parts = url.pathname.replace(/^\/api\/v1\//, "").split("/");
  // mock: the signal that this is the mock, not the real API (which never sends it). The console
  // shows its mock notice on it (issue #136).
  if (parts[0] === "health" && state.live) return send(res, 200, { status: "ok", api_version: "1", warm: true, ...state.live.provider, configured: state.live.configured });
  if (parts[0] === "health") return send(res, 200, { status: "ok", api_version: "1", warm: true, mock: true });
  if (parts[0] === "editions") return send(res, 200, state.imports ? IMPORT.editions_after : IMPORT.editions_before);
  if (parts[0] === "stored-runs") {
    if (parts.length === 1) return send(res, 200, STORED.list);
    const run = /^[PV]\d{2}$/.test(parts[1] ?? "") ? STORED[parts[1]] : undefined;
    return run ? send(res, 200, run) : problem(res, 404, "Lauf unbekannt", "no stored run " + parts[1]);
  }
  if (parts[0] === "imports" && parts.length === 1) {
    // every job, newest first; listing asks for no job, so it moves none on
    const jobs = [];
    for (let n = state.imports; n >= 1; n--) jobs.push(jobAt(n, n === state.imports && running() ? "running" : "done"));
    return send(res, 200, jobs);
  }
  if (parts[0] === "imports" && parts[1] === "latest") {
    if (!state.imports) return problem(res, 404, "Kein Import", "no import has been started");
    state.polls += 1;
    if (state.polls === 2) state.made[state.imports - 1].finished_at = time(now());
    return send(res, 200, job(state.polls > 1 ? "done" : "running"));
  }
  if (parts[0] === "comparisons") {
    if (parts.length === 1) {
      if (!state.imports) return send(res, 200, []);
      if (!rebuilt()) return send(res, 200, [FIRST()]);
      return send(res, 200, [NEW(), { ...FIRST(), current: false }]);
    }
    const isNew = rebuilt() && parts[1] === NEW_KEY;
    // no import, no comparison: what the list does not hold is not known by its key either
    if (!state.imports || (parts[1] !== KEY && !isNew)) return problem(res, 404, "Vergleich unbekannt", parts[1]);
    // the fixture holds a reading of 2 December 2026, not the one judged on 24 December (other
    // sentences at 4700.00 and 1368.00): the real API answers false for both of its comparisons
    const reading_judged = false;
    if (parts.length === 2) {
      if (isNew) return send(res, 200, { ...NEW_VIEW, comparison: NEW(), reading_judged });
      return send(res, 200, { ...IMPORT.view, comparison: rebuilt() ? { ...FIRST(), current: false } : FIRST(), reading_judged });
    }
    if (parts.length === 3 && parts[2] === "questions") {
      return send(res, 200, { ...QUESTION_LIST, comparison_key: parts[1] });
    }
    if (parts.length === 3 && parts[2] === "list-check") {
      const asked = [...new Set(url.searchParams.getAll("position"))];
      if (!asked.every((p) => /^[0-9]{4}\.[0-9]{2}$/.test(p))) return problem(res, 422, "Auswahl nicht möglich", "name up to 10 positions in the BAG notation");
      return send(res, 200, { ...LIST_CHECK.body, comparison_key: parts[1], status: asked.map(statusOf), positions: asked.map(comparedFiles) });
    }
    if (parts.length === 3 && parts[2] === "reading-notes") {
      const asked = url.searchParams.getAll("position").sort();
      if (![1, 2].includes(asked.length)) return problem(res, 422, "Auswahl nicht möglich", "name one or two positions in the BAG notation");
      return send(res, 200, { ...READING_NOTES.body, comparison_key: parts[1], positions: asked, notes: READING_NOTES.notes[asked.join("+")] ?? [] });
    }
    const found = (state.agentCase?.startsWith("demo_") ? DEMO.positions[parts[3]] : undefined) ?? POSITIONS[parts[3]];
    if (!found || (isNew && parts[3] === "1474.10")) {
      return problem(res, 404, "Position unbekannt", parts[3] + " is not in the comparison");
    }
    return send(res, 200, { ...found, reading_judged, ...(isNew ? { comparison_key: NEW_KEY } : { current: !rebuilt() }) });
  }
  if (parts[0] === "brief") {
    const wanted = url.searchParams.getAll("position");
    const known = new Set(FIXTURE.brief.brief.positions.map((p) => p.bag_code));
    const unknown = wanted.filter((p) => !known.has(p));
    if (unknown.length) {
      return problem(res, 422, "Auswahl nicht möglich", "position " + unknown.join(", ") + " is in neither edition");
    }
    const brief = structuredClone(FIXTURE.brief);
    brief.brief.positions = brief.brief.positions.filter((p) => wanted.includes(p.bag_code));
    brief.anchors = brief.anchors.filter((a) => wanted.includes(a.position));
    return setTimeout(() => send(res, 200, brief), 400); // long enough to show the loading state
  }
  if (parts[0] === "sources") {
    const [, sha, sub, page, last] = parts;
    // the tampered sources are the old journey's control; while an evidence case is set, every
    // original the recorded answers name is intact
    if (TAMPERED.has(sha) && state.evidence === null) return problem(res, 409, "Quelle weicht ab", "the local file's SHA-256 differs");
    if (!sub) {
      res.writeHead(200, { "content-type": "application/pdf", "x-content-sha256": sha });
      return res.end("%PDF-1.4\n% mock original\n");
    }
    if (sub === "cells") {
      const view = FIXTURE.cells[sha + "/" + url.searchParams.get("position")] ?? EVIDENCE_CELLS[sha + "/" + url.searchParams.get("position")];
      return view ? send(res, 200, view) : problem(res, 404, "Position fehlt", "not in the fixture");
    }
    if (sub === "pages" && last === "image") return send(res, 200, pageImage(page), "image/svg+xml");
    if (sub === "pages") {
      const own = PASSAGE_PAGES.find((p) => p.view.sha256 === sha && p.view.page === Number(page) && p.find === url.searchParams.get("find"));
      const asked = url.searchParams.get("occurrence");
      const counted = COUNTED.find(
        (p) =>
          p.sha256 === sha &&
          p.page === Number(page) &&
          p.mode === url.searchParams.get("mode") &&
          JSON.stringify(p.find) === JSON.stringify(url.searchParams.getAll("find")) &&
          String(p.occurrence ?? "") === (asked ?? ""),
      );
      const evidence = EVIDENCE_PAGES.get(
        placeKey(sha, Number(page), url.searchParams.get("mode"), url.searchParams.getAll("find"), url.searchParams.get("occurrence")),
      );
      const view = counted?.view ?? own?.view ?? evidence ?? PAGES[sha + "/" + page];
      if (view) return send(res, 200, view);
      return send(res, 200, {
        sha256: sha, page: Number(page), pages: 999, width: 595, height: 842, mode: "none",
        found: true, boxes: [], image: "/api/v1/sources/" + sha + "/pages/" + page + "/image",
      });
    }
  }
  return problem(res, 404, "Not found", url.pathname);
}).listen(PORT, "127.0.0.1", () => console.log("mock analyst on " + PORT));
