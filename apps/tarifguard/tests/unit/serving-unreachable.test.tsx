import { render, screen } from "@testing-library/react";
import { NextRequest } from "next/server";
import { afterEach, beforeEach, expect, it, vi } from "vitest";

import { POST as codingCheck } from "@/app/api/coding-check/route";
import { POST as explain } from "@/app/api/explain/route";
import { GET as search } from "@/app/api/search/route";
import { GET as tariffs } from "@/app/api/tariffs/route";
import SearchPage from "@/app/search/page";
import DetailPage from "@/app/tariffs/[system]/[code]/page";
import { getTariff, ServingError, ServingUnavailable } from "@/lib/api";

const message =
  "Die Tarifdaten sind nicht erreichbar: Der Datendienst antwortet nicht. Der Change Analyst ist davon nicht betroffen.";
const NOT_SET = "Die Tarifdaten sind nicht erreichbar: Die Adresse des Datendienstes ist nicht eingerichtet.";
const HTTP_ERROR = "Die Tarifdaten sind nicht verfügbar: Der Datendienst meldet einen Fehler.";
const UNREADABLE = "Die Tarifdaten sind nicht verfügbar: Die Antwort des Datendienstes ist nicht lesbar.";
const position = { system: "EAL", code: "1234.00" };
const detail = () => DetailPage({ params: Promise.resolve(position) });
const request = (path: string, body?: object) =>
  new NextRequest("http://localhost" + path, body && {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body),
  });

beforeEach(() => {
  vi.stubEnv("SERVING_BASE_URL", "http://serving.invalid");
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("fetch failed")));
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

/** A reply whose connection breaks while its body is read, as undici reports it. */
const broken = () => new Response(new ReadableStream({ start: (c) => c.error(new TypeError("terminated")) }));

it.each([
  ["a network failure", () => undefined],
  ["a connection that breaks while the body is read", () => vi.mocked(fetch).mockResolvedValue(broken())],
])("getJson maps %s to an unavailable service", async (_, fail) => {
  fail();
  const result = getTariff(position.system, position.code);
  await expect(result).rejects.toBeInstanceOf(ServingUnavailable);
  await expect(result).rejects.toMatchObject({ status: 502, message });
  expect(fetch).toHaveBeenCalled();
});

it.each([undefined, "", " ", "/", "localhost:8000", "/serving", "http://demo@127.0.0.1:8000"])("getJson asks nothing and says so with SERVING_BASE_URL %j", async (url) => {
  vi.stubEnv("SERVING_BASE_URL", url);
  const result = getTariff(position.system, position.code);
  await expect(result).rejects.toBeInstanceOf(ServingUnavailable);
  await expect(result).rejects.toMatchObject({ status: 502, message: NOT_SET });
  expect(fetch).not.toHaveBeenCalled();
});

it.each([500, 502, 404])("getJson keeps the status of an HTTP %i, in a fixed sentence", async (status) => {
  vi.mocked(fetch).mockResolvedValue(new Response("Traceback", { status, statusText: "Internal Server Error" }));
  const result = getTariff(position.system, position.code);
  await expect(result).rejects.toMatchObject({ name: "ServingError", status, message: HTTP_ERROR });
  await expect(result).rejects.not.toBeInstanceOf(ServingUnavailable);
});

it.each(["<html>proxy</html>", "", '{"tariff_code": '])("getJson calls the reply %j unreadable, without the parser's text", async (body) => {
  vi.mocked(fetch).mockResolvedValue(new Response(body));
  const result = getTariff(position.system, position.code);
  await expect(result).rejects.toMatchObject({ name: "ServingError", status: 502, message: UNREADABLE });
  await expect(result).rejects.not.toBeInstanceOf(ServingUnavailable);
});

const ROUTES = [
  ["list", () => tariffs(request("/api/tariffs?limit=12"))],
  ["search", () => search(request("/api/search?q=Glukose"))],
  ["explain", () => explain(request("/api/explain", { code: position.code }))],
  ["coding check", () => codingCheck(request("/api/coding-check", { positions: [position] }))],
] as const;

describe.each([
  ["no connection", () => undefined, message],
  ["no address", () => vi.stubEnv("SERVING_BASE_URL", undefined), NOT_SET],
  ["an HTTP 500", () => vi.mocked(fetch).mockResolvedValue(new Response(null, { status: 500 })), HTTP_ERROR],
  ["an unreadable reply", () => vi.mocked(fetch).mockResolvedValue(new Response("<html>")), UNREADABLE],
] as const)("with %s", (_, fail, sentence) => {
  it.each(ROUTES)("%s returns the fixed German detail on 502", async (_name, route) => {
    fail();
    const response = await route();
    expect(response.status).toBe(502);
    expect(await response.json()).toMatchObject({ status: 502, detail: sentence });
  });
});

it("still treats an upstream 404 as a missing record in explain and in the coding check", async () => {
  vi.mocked(fetch).mockImplementation(async () => new Response(null, { status: 404 }));
  expect((await explain(request("/api/explain", { code: position.code }))).status).toBe(404);
  const checked = await codingCheck(request("/api/coding-check", { positions: [position] }));
  expect(await checked.json()).toMatchObject({ flags: [{ found: false }] });
  await expect(detail()).rejects.toMatchObject({ digest: expect.stringContaining("404") });
});

it("renders the list route's failure on the search page", async () => {
  const upstream = fetch;
  vi.stubGlobal("fetch", (url: string) =>
    url.startsWith("/api/") ? tariffs(request(url)) : upstream(url)
  );
  render(<SearchPage />);
  expect(await screen.findByText(message)).toBeVisible();
});

it.each([
  ["http://serving.invalid", message],
  [undefined, NOT_SET],
])("renders the message on record detail with SERVING_BASE_URL %j", async (url, sentence) => {
  vi.stubEnv("SERVING_BASE_URL", url);
  render(await detail());
  expect(screen.getByText(sentence)).toBeVisible();
});

it.each([
  ["an HTTP 500", () => new Response(null, { status: 500 }), HTTP_ERROR],
  ["an upstream HTTP 502, distinct from a connection failure", () => new Response(null, { status: 502 }), HTTP_ERROR],
  ["an unreadable reply", () => new Response("<html>"), UNREADABLE],
])("renders the message on record detail after %s", async (_, reply, sentence) => {
  vi.mocked(fetch).mockResolvedValue(reply());
  render(await detail());
  expect(screen.getByRole("alert")).toHaveTextContent(sentence);
});

it("still throws an error on record detail that is none of the data service", async () => {
  // half a character pair has no address: the request fails before it is sent
  await expect(DetailPage({ params: Promise.resolve({ system: "EAL", code: "\ud800" }) })).rejects.toThrow(URIError);
});
