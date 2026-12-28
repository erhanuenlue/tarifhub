import http from "node:http";
import type { AddressInfo } from "node:net";

import { NextRequest } from "next/server";

import { GET, POST } from "@/app/api/analyst/[...path]/route";
import { randomToken } from "@/components/ai/useQuestion";
import { parseHealth } from "@/lib/ai-health";

/** The console's proxy admits the progress of a run on purpose: one path and one field, each by the pattern of a random UUID, and
 * the token stands in none of its answers. */
const RUN_UUID = "3f2b8c1e-9a4d-4c6f-8b7a-1d2e3f4a5b6c";
const at = (path: string[]) => ({ params: Promise.resolve({ path }) });
const get = (path: string[]) => GET(new NextRequest("http://localhost/api/analyst/" + path.join("/")), at(path));
const post = (body: unknown) =>
  POST(new NextRequest("http://localhost/api/analyst/agent-runs", { method: "POST", headers: { "content-type": "application/json", host: "localhost" }, body: JSON.stringify(body) }), at(["agent-runs"]));

describe("the progress of a run through the console's proxy", () => {
  const fetchMock = vi.fn();
  beforeEach(() => {
    vi.stubGlobal("fetch", fetchMock.mockReset());
    process.env.ANALYST_BASE_URL = "http://analyst.internal";
  });
  afterEach(() => {
    vi.unstubAllGlobals();
    delete process.env.ANALYST_BASE_URL;
  });

  it("is asked for under a random UUID alone", async () => {
    fetchMock.mockResolvedValueOnce(new Response(JSON.stringify({ elapsed_ms: 1, steps: [] }), { status: 200, headers: { "content-type": "application/json" } }));
    expect((await get(["agent-runs", "progress", RUN_UUID])).status).toBe(200);
    expect(fetchMock.mock.calls[0][0]).toBe("http://analyst.internal/api/v1/agent-runs/progress/" + RUN_UUID);
    fetchMock.mockClear();
    for (const path of [["agent-runs"], ["agent-runs", "progress"], ["agent-runs", "progress", "x"], ["agent-runs", "progress", RUN_UUID.replace("4c6f", "1c6f")], ["agent-runs", "other", RUN_UUID], ["agent-runs", "progress", RUN_UUID, "more"]])
      expect((await get(path)).status, path.join("/")).toBe(404);
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("names the token in no problem, whatever fails", async () => {
    fetchMock.mockRejectedValueOnce(new TypeError("fetch failed"));
    const down = await get(["agent-runs", "progress", RUN_UUID]);
    expect([down.status, (await down.text()).includes(RUN_UUID)]).toEqual([502, false]);
    fetchMock.mockResolvedValueOnce(new Response("no", { status: 500 }));
    const failed = await get(["agent-runs", "progress", RUN_UUID]);
    expect([failed.status, (await failed.text()).includes(RUN_UUID)]).toEqual([500, false]);
  });

  it("the field of agent-runs goes on only as a random UUID, and a run without it as before", async () => {
    const seen: unknown[] = [];
    const server = http.createServer((req, res) => {
      let body = "";
      req.on("data", (c) => (body += c));
      req.on("end", () => {
        seen.push(JSON.parse(body));
        res.writeHead(200, { "content-type": "application/json" }).end("{}");
      });
    });
    await new Promise<void>((done) => server.listen(0, "127.0.0.1", done));
    process.env.ANALYST_BASE_URL = "http://127.0.0.1:" + (server.address() as AddressInfo).port;
    const question = { positions: ["4700.00"], from: "2026-01-01", to: "2026-07-01" };
    expect((await post(question)).status).toBe(200);
    expect((await post({ ...question, progress: RUN_UUID })).status).toBe(200);
    expect((await post({ ...question, progress: "run-1" })).status).toBe(400);
    expect(seen).toEqual([question, { ...question, progress: RUN_UUID }]);
    server.close();
  });
});

it("the page's token is a random UUID, also where the browser has no crypto.randomUUID", () => {
  const pattern = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;
  expect(randomToken()).toMatch(pattern);
  vi.stubGlobal("crypto", { getRandomValues: (a: Uint8Array) => a.map((_, i) => i * 17) });
  expect(randomToken()).toMatch(pattern);
  vi.unstubAllGlobals();
});

it("a mock is never a configured model, and an unreadable health says nothing", () => {
  expect(parseHealth({ status: "ok", mock: true, configured: true, route: "claude", model: "m" })).toEqual({ mock: true, route: "claude", model: "m", configured: false });
  expect(parseHealth({ status: "ok", route: "local", model: "q", configured: true })).toEqual({ mock: false, route: "local", model: "q", configured: true });
  expect(parseHealth({ status: "ok" })?.configured).toBe(false);
  for (const raw of [null, "x", {}, { status: "down" }]) expect(parseHealth(raw)).toBeNull();
});
