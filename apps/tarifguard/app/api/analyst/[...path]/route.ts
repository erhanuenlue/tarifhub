import { request as httpRequest } from "node:http";
import { request as httpsRequest } from "node:https";
import { NextRequest, NextResponse } from "next/server";

import { z } from "zod";

import { problem, problemFromZod, upstreamProblem } from "@/lib/problem";

/**
 * Server-side proxy for the Change Analyst page (ADR-030; ADR-035, accepted): forwards a FIXED
 * set of GET paths and six POSTs to the Analyst API at ANALYST_BASE_URL and relays its answer
 * verbatim (JSON, PDF, workbook or PNG). Nothing is computed here; a value is never parsed or changed.
 *
 * Allowed GET paths (everything else is a 404 of the BFF itself):
 *   health · editions · brief · imports · imports/latest
 *   comparisons · comparisons/{key} · comparisons/{key}/positions/{code} · comparisons/{key}/questions
 *   comparisons/{key}/list-check (with one or more "position", any number in the BAG notation; the API checks them)
 *   comparisons/{key}/reading-notes (with the one or two "position" of an answer; the API checks them)
 *   sources/{sha256} · sources/{sha256}/cells · sources/{sha256}/pages/{n}[/image]
 *   agent-runs/progress/{token} (what the agent run that sent this random UUID has done so far; the
 *   token stands in no answer of this route and in no log line of the console)
 *   stored-runs · stored-runs/{cell} (the stored runs of 20 December 2026, read from committed
 *   files: no model, provider or judge is asked; cell P01 to P08 or V01 to V04 by its pattern)
 * Allowed POSTs: agent-runs (a fresh answer of the bounded agent), imports (start the import
 * of an approved edition; the API runs it in the background), and the four of the evidence answer
 * (Belegantwort, built by code, no model): evidence-answers (revision 1 of a new answer to one or
 * two positions of a stored comparison) and evidence-answers/{answer_id}/search (revision 2, the
 * simple search's ranks beside the same cards), and evidence-answers/{answer_id}/agent (the same
 * revision 2 beside the search way "Agent": the API's own provider decides whether to search again;
 * its answer carries only IDs, counts, usage and fixed status texts), and
 * evidence-answers/{answer_id}/order (revision 3: a model may reorder sentences of one position
 * and role, and the facts say so in fixed texts). These are added deliberately:
 * their bodies are checked strictly (exactly comparison and positions; an empty object for the
 * search and the agent), the answer ID by its pattern, and the API's JSON is relayed byte for byte.
 * The console chooses and checks no provider: the API process's configuration decides the route.
 * The brief's query is validated before it leaves the console (positions in the BAG notation,
 * ISO dates), so a malformed request is answered here with a 400 problem.
 */

const SHA = /^[0-9a-f]{64}$/;
const PAGE = /^[1-9][0-9]{0,3}$/;
const POSITION = /^\d{4}(\.\d{1,2})?$/;
const ISO_DATE = /^\d{4}-\d{2}-\d{2}$/;
const MAX_POSITIONS = 10;
const KEY = /^[0-9a-f]{64}$/;
const BAG_CODE = /^\d{4}\.\d{2}$/;
const STORED_CELL = /^[PV]\d{2}$/;
/** The page's token of one agent run: a random UUID (version 4), as run_progress.TOKEN asks for it. */
const RUN_TOKEN = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;
const TIMEOUT_MS = 300_000; // a cold brief on a CPU-only host can take a minute or more

function allowed(path: string[]): boolean {
  const [head, sha, sub, page, last] = path;
  if (path.length === 1) return ["health", "editions", "brief", "comparisons", "imports", "stored-runs"].includes(head);
  if (head === "agent-runs") return path.length === 3 && sha === "progress" && RUN_TOKEN.test(sub ?? "");
  if (head === "stored-runs") return path.length === 2 && STORED_CELL.test(sha ?? "");
  if (head === "imports") return path.length === 2 && sha === "latest";
  if (head === "comparisons") {
    if (!KEY.test(sha ?? "")) return false;
    // every changed position, grouped by what changed; what the official files of the list say of a position number; and what
    // the quoted sentences of an answer refer to
    if (path.length === 3) return ["questions", "list-check", "reading-notes"].includes(sub ?? "");
    return path.length === 2 || (path.length === 4 && sub === "positions" && BAG_CODE.test(page ?? ""));
  }
  if (head !== "sources" || !SHA.test(sha ?? "")) return false;
  if (path.length === 2) return true;
  if (path.length === 3) return sub === "cells";
  if (sub !== "pages" || !PAGE.test(page ?? "")) return false;
  return path.length === 4 || (path.length === 5 && last === "image");
}

function briefQueryProblem(query: URLSearchParams): string | null {
  const positions = query.getAll("position");
  if (positions.length < 1 || positions.length > MAX_POSITIONS) {
    return `name between 1 and ${MAX_POSITIONS} positions`;
  }
  const bad = positions.filter((p) => !POSITION.test(p));
  if (bad.length) return `not a position in the BAG notation: ${bad.join(", ").slice(0, 120)}`;
  for (const key of ["from", "to"]) {
    if (!ISO_DATE.test(query.get(key) ?? "")) return `${key}: an edition date YYYY-MM-DD is required`;
  }
  return null;
}

function baseUrl(): string | null {
  const url = process.env.ANALYST_BASE_URL;
  return url ? url.replace(/\/+$/, "") : null;
}

export async function GET(req: NextRequest, context: { params: Promise<{ path: string[] }> }) {
  const { path } = await context.params;
  // a problem names the path it is about, but never the token of a run
  const instance = path[0] === "agent-runs" ? "/api/analyst/agent-runs/progress" : req.nextUrl.pathname;
  if (!allowed(path)) {
    return problem({ status: 404, detail: "no such Change Analyst path", instance });
  }
  if (path[0] === "brief") {
    const detail = briefQueryProblem(req.nextUrl.searchParams);
    if (detail) return problem({ status: 400, detail, instance });
  }
  const base = baseUrl();
  if (!base) {
    return problem({
      status: 502,
      title: "Analyst-Dienst nicht konfiguriert",
      detail: "ANALYST_BASE_URL is not set on the console server",
      instance,
    });
  }
  const target = `${base}/api/v1/${path.map(encodeURIComponent).join("/")}${req.nextUrl.search}`;
  let upstream: Response;
  try {
    upstream = await fetch(target, { cache: "no-store", signal: AbortSignal.timeout(TIMEOUT_MS) });
  } catch (err) {
    return problem({
      status: 502,
      title: "Analyst-Dienst nicht erreichbar",
      detail: `the Analyst API did not answer: ${(err as Error).name}`,
      instance,
    });
  }
  const type = upstream.headers.get("content-type") ?? "application/octet-stream";
  if (!upstream.ok) {
    const body = type.includes("json") ? await upstream.json().catch(() => null) : null;
    return upstreamProblem({
      status: upstream.status,
      body,
      instance,
      fallbackDetail: `the Analyst API answered ${upstream.status}`,
    });
  }
  const headers = new Headers({ "content-type": type, "cache-control": "no-store" });
  for (const name of ["content-disposition", "x-content-sha256", "content-length"]) {
    const value = upstream.headers.get(name);
    if (value) headers.set(name, value);
  }
  return new NextResponse(upstream.body, { status: upstream.status, headers });
}

/**
 * POST /api/analyst/agent-runs: a fresh answer of the bounded agent to one brief's question. The
 * body is validated here (positions in the BAG notation, ISO edition dates, the brief's run ID);
 * the provider is chosen by the Analyst API's configuration, never by the browser.
 */
const AgentRunBody = z.object({
  positions: z.array(z.string().regex(POSITION)).min(1).max(MAX_POSITIONS),
  from: z.string().regex(ISO_DATE),
  to: z.string().regex(ISO_DATE),
  brief_run_id: z.string().regex(/^ca-\d{8}T\d{6}Z-[0-9a-f]{8}$/).optional(),
  comparison: z.string().regex(KEY).optional(),
  progress: z.string().regex(RUN_TOKEN).optional(),
});
const ImportBody = z.object({ edition: z.string().regex(ISO_DATE) });
/** The evidence answer's question: exactly the comparison's key and one or two distinct positions. */
const EvidenceBody = z
  .strictObject({
    comparison: z.string().regex(KEY),
    positions: z.array(z.string().regex(BAG_CODE)).min(1).max(2),
  })
  .refine((body) => new Set(body.positions).size === body.positions.length, {
    message: "the positions must be distinct",
    path: ["positions"],
  });
const SearchBody = z.strictObject({});
const ANSWER_ID = /^ea-[0-9a-f]{16}$/;
const EVIDENCE_TIMEOUT_MS = 300_000; // the first search of a cold process loads the e5 model

type EvidenceStep = "answer" | "search" | "agent" | "order";

/** The evidence answer's POSTs: evidence-answers and evidence-answers/{answer_id}/search,
 * /agent and /order. */
function evidencePath(path: string[]): EvidenceStep | null {
  if (path[0] !== "evidence-answers") return null;
  if (path.length === 1) return "answer";
  if (path.length === 3 && ANSWER_ID.test(path[1]) && ["search", "agent", "order"].includes(path[2])) {
    return path[2] as EvidenceStep;
  }
  return null;
}
const AGENT_TIMEOUT_MS = 900_000; // a local model on a CPU-only host can take minutes; a question ends before (QUESTION_S, analyst_api.py)

/**
 * One JSON POST with an idle limit of `timeoutMs`. Node's global fetch stops waiting for the
 * response headers after 300 s whatever its AbortSignal says (undici's headersTimeout); a fresh
 * local answer on a CPU-only host can take longer (2026-12-02), so the agent run goes through
 * node:http, whose socket timeout is the only limit.
 */
function postJson(url: string, body: string, timeoutMs: number): Promise<{ status: number; text: string }> {
  return new Promise((resolve, reject) => {
    const target = new URL(url);
    const send = target.protocol === "https:" ? httpsRequest : httpRequest;
    const request = send(
      target,
      {
        method: "POST",
        headers: { "content-type": "application/json", "content-length": Buffer.byteLength(body) },
        timeout: timeoutMs,
      },
      (response) => {
        const chunks: Buffer[] = [];
        response.on("data", (chunk: Buffer) => chunks.push(chunk));
        response.on("end", () => resolve({ status: response.statusCode ?? 502, text: Buffer.concat(chunks).toString("utf8") }));
        response.on("error", reject);
      },
    );
    request.on("timeout", () => request.destroy(Object.assign(new Error("timeout"), { name: "TimeoutError" })));
    request.on("error", reject);
    request.end(body);
  });
}

/**
 * A state-changing request must come from this console's own page: an allowed Host (loopback or
 * CONSOLE_ALLOWED_HOSTS, against DNS rebinding), a JSON body (a cross-site form cannot send one
 * without a CORS preflight, which this route never answers) and, where the browser says where it
 * comes from, the same origin. Without this check any page the user visits could start an import or
 * an agent run on the local installation (CSRF).
 */
const LOCAL_HOSTS = ["localhost", "127.0.0.1", "[::1]"];

/** The host name of a Host header ("127.0.0.1:3300" -> "127.0.0.1", "[::1]:3300" -> "[::1]"). */
function hostName(host: string | null): string {
  if (!host) return "";
  return host.startsWith("[") ? host.slice(0, host.indexOf("]") + 1) : host.split(":")[0];
}

/** The hosts this console answers state-changing requests on: loopback, plus CONSOLE_ALLOWED_HOSTS
 * (comma-separated host names) for a deployment behind another name. A page that reaches the console
 * through a rebound DNS name (DNS rebinding) sends its own name as Host and is refused. */
function allowedHost(req: NextRequest): boolean {
  const extra = (process.env.CONSOLE_ALLOWED_HOSTS ?? "").split(",").map((h) => h.trim().toLowerCase()).filter(Boolean);
  return [...LOCAL_HOSTS, ...extra].includes(hostName(req.headers.get("host") ?? req.nextUrl.host).toLowerCase());
}

function fromThisConsole(req: NextRequest): boolean {
  if (!allowedHost(req)) return false;
  const type = (req.headers.get("content-type") ?? "").toLowerCase();
  if (!type.startsWith("application/json")) return false;
  const site = req.headers.get("sec-fetch-site");
  if (site && site !== "same-origin" && site !== "none") return false;
  const origin = req.headers.get("origin");
  if (origin) {
    try {
      if (new URL(origin).host !== (req.headers.get("host") ?? req.nextUrl.host)) return false;
    } catch {
      return false;
    }
  }
  return true;
}

export async function POST(req: NextRequest, context: { params: Promise<{ path: string[] }> }) {
  const instance = req.nextUrl.pathname;
  const { path } = await context.params;
  const evidence = evidencePath(path);
  if (evidence) return evidencePost(req, path, evidence, instance);
  if (path.length !== 1 || !["agent-runs", "imports"].includes(path[0])) {
    return problem({ status: 404, detail: "no such Change Analyst path", instance });
  }
  if (!fromThisConsole(req)) {
    return problem({ status: 403, title: "Anfrage abgelehnt", detail: "only this console's own page may start an import or an agent run", instance });
  }
  let raw: unknown;
  try {
    raw = await req.json();
  } catch {
    return problem({ status: 400, detail: "invalid JSON body", instance });
  }
  const parsed = (path[0] === "imports" ? ImportBody : AgentRunBody).safeParse(raw);
  if (!parsed.success) return problemFromZod(parsed.error, instance);
  const base = baseUrl();
  if (!base) {
    return problem({ status: 502, title: "Analyst-Dienst nicht konfiguriert", detail: "ANALYST_BASE_URL is not set on the console server", instance });
  }
  let upstream: { status: number; text: string };
  try {
    upstream = await postJson(base + "/api/v1/" + path[0], JSON.stringify(parsed.data), AGENT_TIMEOUT_MS);
  } catch (err) {
    return problem({ status: 502, title: "Analyst-Dienst nicht erreichbar", detail: "the Analyst API did not answer: " + (err as Error).name, instance });
  }
  let body: unknown = null;
  try {
    body = JSON.parse(upstream.text);
  } catch {
    body = null;
  }
  if (upstream.status < 200 || upstream.status >= 300) {
    return upstreamProblem({ status: upstream.status, body, instance, fallbackDetail: "the Analyst API answered " + upstream.status });
  }
  return NextResponse.json(body, { status: upstream.status, headers: { "cache-control": "no-store" } });
}

/**
 * The evidence answer's POSTs: the same origin check as every state-changing request, a strictly
 * checked body, and the API's answer relayed verbatim (its JSON text unchanged, a problem as the
 * API wrote it). No provider is chosen or checked here.
 */
async function evidencePost(req: NextRequest, path: string[], which: EvidenceStep, instance: string) {
  if (!fromThisConsole(req)) {
    return problem({ status: 403, title: "Anfrage abgelehnt", detail: "only this console's own page may ask for an evidence answer", instance });
  }
  let raw: unknown;
  try {
    raw = await req.json();
  } catch {
    return problem({ status: 400, detail: "invalid JSON body", instance });
  }
  const parsed = (which === "answer" ? EvidenceBody : SearchBody).safeParse(raw);
  if (!parsed.success) return problemFromZod(parsed.error, instance);
  const base = baseUrl();
  if (!base) {
    return problem({ status: 502, title: "Analyst-Dienst nicht konfiguriert", detail: "ANALYST_BASE_URL is not set on the console server", instance });
  }
  const target = base + "/api/v1/" + path.map(encodeURIComponent).join("/");
  let upstream: { status: number; text: string };
  try {
    // the agent's run has its own deadline (600 s) and model calls of the API's route
    const limit = which === "agent" || which === "order" ? AGENT_TIMEOUT_MS : EVIDENCE_TIMEOUT_MS;
    upstream = await postJson(target, which === "answer" ? JSON.stringify(parsed.data) : "{}", limit);
  } catch (err) {
    return problem({ status: 502, title: "Analyst-Dienst nicht erreichbar", detail: "the Analyst API did not answer: " + (err as Error).name, instance });
  }
  if (upstream.status < 200 || upstream.status >= 300) {
    let body: unknown = null;
    try {
      body = JSON.parse(upstream.text);
    } catch {
      body = null;
    }
    return upstreamProblem({ status: upstream.status, body, instance, fallbackDetail: "the Analyst API answered " + upstream.status });
  }
  return new NextResponse(upstream.text, {
    status: upstream.status,
    headers: { "content-type": "application/json", "cache-control": "no-store" },
  });
}
