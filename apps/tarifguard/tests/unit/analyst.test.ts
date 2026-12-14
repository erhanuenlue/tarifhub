import { NextRequest } from "next/server";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { createServer } from "node:http";
import type { AddressInfo } from "node:net";

import { GET, POST } from "@/app/api/analyst/[...path]/route";
import {
  type AgentEvidence,
  bffPath,
  changeCount,
  checksRanText,
  CLAIM_LABELS,
  countsText,
  evidenceMatchLabel,
  HOW_LABEL,
  isOutdated,
  linkLabel,
  longDate,
  OUTDATED_NOTICE,
  parsePositions,
  quoteAnchor,
  REASON_ORDER,
  reasonBadgeText,
  reasonCounts,
  reasonLabel,
  reasonTotals,
  roleQuotes,
  searchesText,
  shownStatements,
  stepSummary,
  unrelatedCitationsText,
} from "@/lib/analyst";

/**
 * The Change Analyst BFF (app/api/analyst) forwards a fixed set of read-only paths to
 * ANALYST_BASE_URL and relays the answer; it validates a brief's query before it leaves the
 * console. The helpers only format (dates, paths, the position field), never a value.
 */

const BASE = "http://analyst.internal";
const SHA = "a".repeat(64);
const fetchMock = vi.fn();

function call(path: string[], search = "") {
  const req = new NextRequest("http://localhost/api/analyst/" + path.join("/") + search);
  return GET(req, { params: Promise.resolve({ path }) });
}

beforeEach(() => {
  vi.stubGlobal("fetch", fetchMock);
  fetchMock.mockReset();
  process.env.ANALYST_BASE_URL = BASE + "/";
});

afterEach(() => {
  vi.unstubAllGlobals();
  delete process.env.ANALYST_BASE_URL;
});

describe("analyst BFF route", () => {
  it("forwards an allowed path with its query and relays the body and status", async () => {
    fetchMock.mockResolvedValueOnce(
      new Response(JSON.stringify({ run_id: "ca-1" }), { status: 200, headers: { "content-type": "application/json" } }),
    );
    const res = await call(["brief"], "?position=4700.00&position=1368.00&from=2026-01-01&to=2026-07-01");
    expect(fetchMock.mock.calls[0][0]).toBe(
      BASE + "/api/v1/brief?position=4700.00&position=1368.00&from=2026-01-01&to=2026-07-01",
    );
    expect(res.status).toBe(200);
    expect(await res.json()).toEqual({ run_id: "ca-1" });
  });

  it("relays an upstream problem verbatim (a source whose hash differs stays an error)", async () => {
    const body = { title: "Quelle weicht ab", status: 409, detail: "differs" };
    fetchMock.mockResolvedValueOnce(
      new Response(JSON.stringify(body), { status: 409, headers: { "content-type": "application/problem+json" } }),
    );
    const res = await call(["sources", SHA, "pages", "25"]);
    expect(res.status).toBe(409);
    expect(await res.json()).toEqual(body);
  });

  it("refuses paths outside the allowlist without calling the API", async () => {
    for (const path of [["admin"], ["sources", "x".repeat(64)], ["sources", SHA, "pages", "0"], ["sources", SHA, "raw"]]) {
      const res = await call(path);
      expect(res.status).toBe(404);
    }
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("refuses a malformed brief query with a 400 problem", async () => {
    for (const search of ["?from=2026-01-01&to=2026-07-01", "?position=47OO&from=2026-01-01&to=2026-07-01", "?position=4700.00&from=Juli&to=2026-07-01"]) {
      const res = await call(["brief"], search);
      expect(res.status).toBe(400);
      expect(res.headers.get("content-type")).toBe("application/problem+json");
    }
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("answers 502 when the API is not configured or does not answer", async () => {
    delete process.env.ANALYST_BASE_URL;
    expect((await call(["health"])).status).toBe(502);
    process.env.ANALYST_BASE_URL = BASE;
    fetchMock.mockRejectedValueOnce(new TypeError("fetch failed"));
    const res = await call(["health"]);
    expect(res.status).toBe(502);
    expect((await res.json()).title).toBe("Analyst-Dienst nicht erreichbar");
  });
});

describe("analyst BFF import and comparison paths (ADR-035)", () => {
  it("forwards the job and comparison paths and refuses malformed keys and codes", async () => {
    const KEY = "b".repeat(64);
    for (const path of [["imports", "latest"], ["comparisons"], ["comparisons", KEY], ["comparisons", KEY, "positions", "6107.35"]]) {
      fetchMock.mockResolvedValueOnce(new Response("{}", { status: 200, headers: { "content-type": "application/json" } }));
      expect((await call(path)).status).toBe(200);
    }
    expect(fetchMock.mock.calls.map((c) => c[0])).toEqual([
      BASE + "/api/v1/imports/latest",
      BASE + "/api/v1/comparisons",
      BASE + "/api/v1/comparisons/" + KEY,
      BASE + "/api/v1/comparisons/" + KEY + "/positions/6107.35",
    ]);
    fetchMock.mockReset();
    for (const path of [["imports", "other"], ["comparisons", "x"], ["comparisons", KEY, "positions", "6107"], ["comparisons", KEY, "briefs", "6107.35"]]) {
      expect((await call(path)).status).toBe(404);
    }
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("validates an import request before it leaves the console", async () => {
    const post = (body: unknown) =>
      POST(
        new NextRequest("http://localhost/api/analyst/imports", {
          method: "POST",
          headers: { "content-type": "application/json" },
          body: JSON.stringify(body),
        }),
        { params: Promise.resolve({ path: ["imports"] }) },
      );
    expect((await post({ edition: "Juli" })).status).toBe(400);
    expect((await post({})).status).toBe(400);
  });

  it("refuses a state-changing request from another site or without a JSON body (CSRF)", async () => {
    const post = (headers: Record<string, string>) =>
      POST(
        new NextRequest("http://localhost/api/analyst/imports", {
          method: "POST",
          headers,
          body: JSON.stringify({ edition: "2026-07-01" }),
        }),
        { params: Promise.resolve({ path: ["imports"] }) },
      );
    for (const headers of [
      { "content-type": "text/plain" },
      { "content-type": "application/json", "sec-fetch-site": "cross-site" },
      { "content-type": "application/json", origin: "https://example.org", host: "localhost" },
      { "content-type": "application/json", origin: "http://rebound.example:3300", host: "rebound.example:3300" },
    ]) {
      const res = await post(headers);
      expect(res.status).toBe(403);
    }
    expect(fetchMock).not.toHaveBeenCalled();
  });
});

describe("analyst BFF agent route", () => {
  it("relays a fresh answer from the API over node:http and its problem verbatim", async () => {
    const seen: string[] = [];
    const server = createServer((req, res) => {
      let body = "";
      req.on("data", (c) => (body += c));
      req.on("end", () => {
        seen.push(req.method + " " + req.url + " " + body);
        const ok = JSON.parse(body).positions[0] === "4700.00";
        res.writeHead(ok ? 200 : 409, { "content-type": "application/json" });
        res.end(JSON.stringify(ok ? { run_id: "ca-20261202T164503Z-aa555ec4" } : { title: "Lauf verweigert", status: 409, detail: "locked" }));
      });
    });
    await new Promise<void>((resolve) => server.listen(0, "127.0.0.1", resolve));
    process.env.ANALYST_BASE_URL = "http://127.0.0.1:" + (server.address() as AddressInfo).port;
    const post = (positions: string[]) =>
      POST(
        new NextRequest("http://localhost/api/analyst/agent-runs", {
          method: "POST",
          headers: { "content-type": "application/json" },
          body: JSON.stringify({ positions, from: "2026-01-01", to: "2026-07-01" }),
        }),
        { params: Promise.resolve({ path: ["agent-runs"] }) },
      );
    const answered = await post(["4700.00"]);
    expect(answered.status).toBe(200);
    expect(await answered.json()).toEqual({ run_id: "ca-20261202T164503Z-aa555ec4" });
    const refused = await post(["1368.00"]);
    expect(refused.status).toBe(409);
    expect((await refused.json()).detail).toBe("locked");
    expect(seen[0]).toBe('POST /api/v1/agent-runs {"positions":["4700.00"],"from":"2026-01-01","to":"2026-07-01"}');
    expect(fetchMock).not.toHaveBeenCalled(); // no global fetch: its 300 s header limit is gone
    await new Promise((resolve) => server.close(resolve));
  });
});

describe("analyst helpers", () => {
  it("says in one line what each import step did, from its counts only", () => {
    expect(stepSummary({ step: "tariffs", label: "", status: "done", counts: { records_added: 1280 } })).toBe(
      "1280 Datensätze neu gespeichert",
    );
    expect(
      stepSummary({
        step: "comparison",
        label: "",
        status: "done",
        counts: { affected: 174, text_only: 161, counts: { changed: 12, added: 1, removed: 0 } },
      }),
    ).toBe("174 Positionen betroffen: 12 Wert geändert, 1 neu, 0 gestrichen, 161 nur Text");
    expect(
      stepSummary({ step: "index", label: "", status: "done", counts: { published: false, revision: 1, embedded: 0, documents: [] } }),
    ).toBe("keine neue Revision (Dateien unverändert, Revision 1), 0 eingebettet");
    expect(stepSummary({ step: "reading", label: "", status: "running", counts: { section: 3, sections: 10 } })).toBe(
      "Abschnitt 3 von 10",
    );
    expect(stepSummary({ step: "reasons", label: "", status: "already_present", counts: {} })).toBe("nichts neu geschrieben");
  });

  it("opens a reason quote at its page in the commentary original", () => {
    const anchor = quoteAnchor(
      {
        section: "4.1",
        section_title: "Diverse Änderungen",
        sid: "S2",
        page: 8,
        text: "In einigen Positionen fehlte die Ziffer 8.",
        edition: "2026-07-01",
        document_sha256: "c".repeat(64),
        source_url: "https://www.bag.admin.ch/k.pdf",
        names_position: false,
      },
      "6107.35",
    );
    expect(anchor).toMatchObject({ mode: "text", page: 8, find: ["In einigen Positionen fehlte die Ziffer 8."], kind: "commentary_pdf" });
    expect(anchor.bag_url).toBe("https://www.bag.admin.ch/k.pdf#page=8");
  });

  it("shows every statement of an answer but those the check against the brief withheld", () => {
    const answer = {
      status: "partial",
      claims: [
        { text: "4700.00: keine Änderung dokumentiert.", citations: [] },
        { text: "1368.00 steigt von 59.4 auf 64.4 TP.", citations: ["p"] },
      ],
      missing_evidence: ["Es fehlt eine Erwähnung von 4700.00.", "Begründung für 6107.35 offen."],
    };
    const verification = {
      status: "contradicted" as const,
      withheld: [
        { where: "claims" as const, index: 0, text: "", positions: ["4700.00"], kind: "change", reason: "" },
        { where: "missing_evidence" as const, index: 0, text: "", positions: ["4700.00"], kind: "mention", reason: "" },
      ],
      checks: [],
    };
    expect(shownStatements({ answer, verification })).toEqual({
      claims: [{ text: "1368.00 steigt von 59.4 auf 64.4 TP.", citations: ["p"] }],
      missing: ["Begründung für 6107.35 offen."],
    });
  });

  it("shows no statement the source check left unconfirmed (#176)", () => {
    const answer = {
      status: "answered",
      claims: [
        { text: "4700.00 sinkt von 21.6 auf 16.6 TP.", citations: ["a"] },
        { text: "Alle Änderungen gelten ab 1. Juli 2026.", citations: ["b"] },
      ],
      missing_evidence: ["Es fehlt der Zusammenhang mit 1368.00."],
    };
    const verification = {
      status: "contradicted" as const,
      withheld: [
        { where: "missing_evidence" as const, index: 0, text: "", positions: [], kind: "gap_stated_by_source", reason: "" },
      ],
      unconfirmed: [
        { where: "claims" as const, index: 1, text: "", positions: [], kind: "not_confirmed", cause: "says_nothing", reason: "" },
      ],
      checks: [],
    };
    expect(shownStatements({ answer, verification })).toEqual({
      claims: [{ text: "4700.00 sinkt von 21.6 auf 16.6 TP.", citations: ["a"] }],
      missing: [],
    });
  });

  it("says which checks ran: the code checks alone, or with the source check and its judges (#176)", () => {
    expect(checksRanText(undefined)).toBe("Nur Code-Prüfungen.");
    expect(checksRanText({ status: "off", reason: "no judge key set", judges: [] })).toBe(
      "Nur Code-Prüfungen (Quellenprüfung aus: kein Schlüssel gesetzt).",
    );
    expect(checksRanText({ status: "off", reason: "TARIFHUB_ANALYST_VERIFIER=off", judges: [] })).toBe(
      "Nur Code-Prüfungen (Quellenprüfung ausgeschaltet).",
    );
    const judge = (name: string) => ({ name, model: `x/${name}`, threshold: 0.9, latency_s: 1, cost_usd: 0.01, calls: 1, failed: 0 });
    expect(
      checksRanText({ status: "ran", judges: [judge("luna"), judge("astra")], latency_s: 6.2, cost_usd: 0.0351 }),
    ).toBe("Code-Prüfungen und Quellenprüfung: luna, astra (6.2 s, USD 0.0351).");
    expect(checksRanText({ status: "failed", judges: [judge("luna")], latency_s: 10.3, cost_usd: 0 })).toBe(
      "Code-Prüfungen; die Quellenprüfung (luna) ist fehlgeschlagen: keine Aussage gilt als bestätigt.",
    );
    // a replayed answer was not checked now: its line names what the record holds, as recorded
    expect(checksRanText(undefined, true)).toBe(
      "Nur Code-Prüfungen (gespeicherte Antwort: die Quellenprüfung lief bei der Wiedergabe nicht).",
    );
    expect(checksRanText({ status: "ran", judges: [judge("luna")], latency_s: 1, cost_usd: 0 }, true)).toBe(
      "Gespeicherte Antwort: Code-Prüfungen und Quellenprüfung (luna) wie aufgezeichnet; bei der Wiedergabe nicht neu ausgeführt.",
    );
    expect(checksRanText({ status: "failed", judges: [judge("luna")], latency_s: 1, cost_usd: 0 }, true)).toBe(
      "Gespeicherte Antwort: die aufgezeichnete Quellenprüfung (luna) ist fehlgeschlagen; bei der Wiedergabe nicht neu ausgeführt.",
    );
  });

  it("reads positions from a free-text field, in order and without repeats", () => {
    expect(parsePositions(" 4700.00, 1368.00;6107.35\n4700.00 ")).toEqual(["4700.00", "1368.00", "6107.35"]);
  });

  it("formats an ISO edition date in German and leaves anything else as it is", () => {
    expect(longDate("2026-07-01")).toBe("1. Juli 2026");
    expect(longDate("AS 2026 336")).toBe("AS 2026 336");
  });

  it("maps an API path to the console's own proxy path", () => {
    expect(bffPath("/api/v1/sources/" + SHA + "/pages/25/image")).toBe("/api/analyst/sources/" + SHA + "/pages/25/image");
  });
});

describe("the section reading's labels (Erhan's decision of 2026-12-03)", () => {
  it("names every reason status in German, never as its raw value", () => {
    expect(REASON_ORDER.map(reasonLabel)).toEqual([
      "Grund genannt",
      "beschrieben, Grund nicht genannt",
      "nicht im Kommentar gefunden",
      "widersprüchlich",
      "nicht gelesen",
      "gemischt",
    ]);
    expect(reasonLabel("a_status_added_later")).toBe("Status unbekannt");
  });

  it("says how a change is linked to the commentary, with the words of a content or context link", () => {
    expect(linkLabel("named")).toBe("der Abschnitt nennt die Position");
    expect(linkLabel("designation")).toBe("der Abschnitt nennt die Bezeichnung");
    expect(linkLabel("content", ["811.11"])).toBe(
      "der Abschnitt nennt die Position nicht; verknüpft über den Inhalt der Änderung («811.11»)",
    );
    expect(linkLabel("context", ["1779.00"])).toBe(
      "der Satz nennt die Position; die geänderte Nummer «1779.00» steht im Satz davor",
    );
    expect(linkLabel("content", [])).toBe("der Abschnitt nennt die Position nicht; verknüpft über den Inhalt der Änderung");
    expect(linkLabel("content")).toBe("der Abschnitt nennt die Position nicht; verknüpft über den Inhalt der Änderung");
    expect(linkLabel(null)).toBe("");
    expect(linkLabel(undefined)).toBe("");
  });

  it("counts a position's changes per status for the panel header", () => {
    expect(countsText({ described: 2 })).toBe("2 Änderungen: 2 beschrieben, Grund nicht genannt");
    expect(countsText({ documented: 1 })).toBe("1 Änderung: 1 Grund genannt");
    expect(countsText({ described: 1, documented: 1 })).toBe(
      "2 Änderungen: 1 Grund genannt · 1 beschrieben, Grund nicht genannt",
    );
    expect(countsText({})).toBe("keine Änderung gruppiert");
    expect(changeCount(1)).toBe("1 Änderung");
    expect(changeCount(14)).toBe("14 Änderungen");
  });

  it("shows a mixed position by its counts", () => {
    expect(reasonBadgeText("mixed", { documented: 1, described: 1 })).toBe("gemischt: 1 Grund genannt · 1 beschrieben");
    expect(reasonBadgeText("mixed", undefined)).toBe("gemischt");
    expect(reasonBadgeText("described", { described: 2 })).toBe("beschrieben, Grund nicht genannt");
    expect(reasonBadgeText("not_found", {})).toBe("nicht im Kommentar gefunden");
  });

  it("reads a reading stored before the counts and the background and validity lists", () => {
    const named = { gid: "G1", kind: "text", label: "Spalte X", status: "documented", reasons: [], statements: [], linked_by: "named" as const, detail: "" };
    const open = { gid: "G2", kind: "text", label: "Spalte Y", status: "not_found", reasons: [], statements: [], linked_by: null, detail: "" };
    expect(reasonCounts({ status: "mixed", changes: [named, open, open] })).toEqual({ documented: 1, not_found: 2 });
    expect(reasonCounts({ status: "documented", counts: { documented: 2 }, changes: [named] })).toEqual({ documented: 2 });
    expect(roleQuotes(named, "background")).toEqual([]);
    expect(roleQuotes(named, "validity")).toEqual([]);
    expect(roleQuotes(named, "reasons")).toEqual([]);
  });

  it("says how a sentence of the deterministic brief reaches the position", () => {
    expect(evidenceMatchLabel({ match: "number" })).toBe("nennt die Position");
    expect(evidenceMatchLabel({ match: "designation" })).toBe("nennt die Bezeichnung");
    expect(evidenceMatchLabel({ match: "content", matched: ["811.11"] })).toBe(
      "beschreibt die Änderung über ihren Inhalt («811.11»), nennt die Position nicht",
    );
    expect(evidenceMatchLabel({ match: "content" })).toBe("beschreibt die Änderung über ihren Inhalt, nennt die Position nicht");
    expect(evidenceMatchLabel({ match: "section" })).toBe("");
    expect(CLAIM_LABELS.commentary_content).toBe("BAG-Kommentar, Satz über den Inhalt der Änderung");
  });

  it("totals the positions and the changes per status for the overview", () => {
    expect(
      reasonTotals({
        reasons: { documented: 160, described: 12, not_found: 1, mixed: 1 },
        reasons_by_change: { documented: 172, described: 14, not_found: 1 },
      }),
    ).toEqual([
      { status: "documented", positions: 160, changes: 172 },
      { status: "described", positions: 12, changes: 14 },
      { status: "not_found", positions: 1, changes: 1 },
      { status: "conflicting", positions: 0, changes: 0 },
      { status: "error", positions: 0, changes: 0 },
      { status: "mixed", positions: 1, changes: null },
    ]);
    // a summary stored before the changes were counted: no number is made up
    expect(reasonTotals({ reasons: { documented: 3 } }).map((t) => t.changes)).toEqual([null, null, null, null, null, null]);
  });

  it("marks a comparison built by an earlier derivation, and only that one", () => {
    expect(isOutdated({ current: false })).toBe(true);
    expect(isOutdated({ current: true })).toBe(false);
    expect(isOutdated({})).toBe(false);
    expect(OUTDATED_NOTICE).toBe(
      "Vergleich aus einer früheren Auswertung: ein erneuter Import erstellt ihn mit den aktuellen Regeln " +
        "(gespeicherte Lesungen werden wiederverwendet).",
    );
  });
});

describe("the agent run's labels", () => {
  const evidence: AgentEvidence = {
    mode: "brief",
    question: "Was hat sich geändert?",
    facts: "",
    seeded: [],
    follow_ups: [{ position: "6107.35", query: "6107.35", outcome: "passages", returned: [], added: [] }],
    agent_search_rounds: 1,
    uncovered: ["6107.35"],
  };

  it("says who searched: the model and the service share one budget", () => {
    expect(searchesText({ searches: [], evidence: { ...evidence, searches: { budget: 2, service: 1, model: 0, left: 1 } } })).toBe(
      "Suchen: Modell 0, Dienst 1 von 2",
    );
    // a run recorded before the count: the model's searches and the follow-ups, no budget made up
    expect(searchesText({ searches: [], evidence })).toBe("Suchen: Modell 0, Dienst 1");
    expect(HOW_LABEL.followup).toBe("Nachsuche des Dienstes");
  });

  it("names the citations of a claim about the validity that belong to other changes", () => {
    expect(unrelatedCitationsText({ unrelated_citations: ["2026-07-01/p3/s2.1/2", "2026-07-01/p4/s2.4/4"] })).toBe(
      "Zitate ohne Bezug zur Position: 2026-07-01/p3/s2.1/2, 2026-07-01/p4/s2.4/4",
    );
    expect(unrelatedCitationsText({ unrelated_citations: [] })).toBe("");
    expect(unrelatedCitationsText({})).toBe(""); // a run checked before the list existed
  });
});
