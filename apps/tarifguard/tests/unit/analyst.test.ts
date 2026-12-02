import { NextRequest } from "next/server";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { createServer } from "node:http";
import type { AddressInfo } from "node:net";

import { GET, POST } from "@/app/api/analyst/[...path]/route";
import { bffPath, longDate, parsePositions, quoteAnchor, shownStatements, stepSummary } from "@/lib/analyst";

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
