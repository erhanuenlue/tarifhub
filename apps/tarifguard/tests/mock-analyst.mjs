/**
 * Mock of the Change Analyst API (tools/commentary_rag/analyst_api.py) for the offline Playwright
 * smoke. Dependency-free Node http server. It answers from tests/fixtures/analyst-brief.json, a
 * brief captured once from the real API (public BAG documents), so the console's journey runs in
 * CI with no Python, no PDFs and no network. The LIVE test against the real API and originals is
 * e2e-live/ (playwright.analyst.config.ts). Port: MOCK_ANALYST_PORT or 8798.
 */
import { readFileSync } from "node:fs";
import { createServer } from "node:http";

const PORT = Number(process.env.MOCK_ANALYST_PORT) || 8798;
const FIXTURE = JSON.parse(readFileSync(new URL("./fixtures/analyst-brief.json", import.meta.url), "utf8"));
// The edition import (ADR-035): a job, a comparison and four position briefs (4700.00, 1368.00,
// 6107.35, 1474.10) from a real import of July 2026, replayed through the current code (the
// fixture's _provenance). The mock starts with January only; POST /imports runs a job that answers
// "running" once and is done on the next poll. As on the real API (analyst_store.start_job) one
// import runs at a time: a POST while one runs is refused (409), and GET /imports lists every job,
// newest first.
const IMPORT = JSON.parse(readFileSync(new URL("./fixtures/analyst-comparison.json", import.meta.url), "utf8"));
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
const state = { imports: 0, polls: 0, made: [], at: 0, agentCase: null };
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
// original (issue #136). The console shows it in an <img>, as it shows the real API's PNG.
const pageImage = (page) =>
  `<svg xmlns="http://www.w3.org/2000/svg" width="595" height="842" viewBox="0 0 595 842">` +
  `<rect width="595" height="842" fill="#ffffff" stroke="#E2E8F0" stroke-width="2"/>` +
  `<text x="297.5" y="400" text-anchor="middle" font-family="Inter, sans-serif" font-size="28" fill="#0C4A6E">Mock-Seitenbild</text>` +
  `<text x="297.5" y="440" text-anchor="middle" font-family="Inter, sans-serif" font-size="18" fill="#475569">Seite ${Number(page)}: kein Bild des Originals</text>` +
  `</svg>`;

function send(res, status, body, type = "application/json") {
  res.writeHead(status, { "content-type": type });
  res.end(typeof body === "string" || Buffer.isBuffer(body) ? body : JSON.stringify(body));
}

function problem(res, status, title, detail) {
  send(res, status, { type: "about:blank", title, status, detail }, "application/problem+json");
}

createServer((req, res) => {
  const url = new URL(req.url, "http://mock");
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
      // replay: the mock's signal that this answer is a stored run, not one generated now. The real
      // API never sends it; the console labels such an answer as a replay (issue #136).
      setTimeout(() => send(res, 200, { ...answer, replay: true }), 400);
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
  if (parts[0] === "health") return send(res, 200, { status: "ok", api_version: "1", warm: true, mock: true });
  if (parts[0] === "editions") return send(res, 200, state.imports ? IMPORT.editions_after : IMPORT.editions_before);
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
    if (parts.length === 2) {
      if (isNew) return send(res, 200, { ...NEW_VIEW, comparison: NEW() });
      return send(res, 200, { ...IMPORT.view, comparison: rebuilt() ? { ...FIRST(), current: false } : FIRST() });
    }
    const found = (state.agentCase?.startsWith("demo_") ? DEMO.positions[parts[3]] : undefined) ?? POSITIONS[parts[3]];
    if (!found || (isNew && parts[3] === "1474.10")) {
      return problem(res, 404, "Position unbekannt", parts[3] + " is not in the comparison");
    }
    return send(res, 200, isNew ? { ...found, comparison_key: NEW_KEY } : { ...found, current: !rebuilt() });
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
    if (TAMPERED.has(sha)) return problem(res, 409, "Quelle weicht ab", "the local file's SHA-256 differs");
    if (!sub) {
      res.writeHead(200, { "content-type": "application/pdf", "x-content-sha256": sha });
      return res.end("%PDF-1.4\n% mock original\n");
    }
    if (sub === "cells") {
      const view = FIXTURE.cells[sha + "/" + url.searchParams.get("position")];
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
      const view = counted?.view ?? own?.view ?? PAGES[sha + "/" + page];
      if (view) return send(res, 200, view);
      return send(res, 200, {
        sha256: sha, page: Number(page), pages: 999, width: 595, height: 842, mode: "none",
        found: true, boxes: [], image: "/api/v1/sources/" + sha + "/pages/" + page + "/image",
      });
    }
  }
  return problem(res, 404, "Not found", url.pathname);
}).listen(PORT, "127.0.0.1", () => console.log("mock analyst on " + PORT));
