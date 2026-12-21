import { render, screen } from "@testing-library/react";
import { NextRequest } from "next/server";
import { afterEach, beforeEach, expect, it, vi } from "vitest";

import { POST as codingCheck } from "@/app/api/coding-check/route";
import { POST as explain } from "@/app/api/explain/route";
import { GET as search } from "@/app/api/search/route";
import { GET as tariffs } from "@/app/api/tariffs/route";
import SearchPage from "@/app/search/page";
import DetailPage from "@/app/tariffs/[system]/[code]/page";
import { getTariff, ServingError } from "@/lib/api";

const message =
  "Die Tarifdaten sind nicht erreichbar: Der Datendienst antwortet nicht. Der Change Analyst ist davon nicht betroffen.";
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

it.each(["network failure", "missing URL"])("getJson maps %s to a serving error", async (failure) => {
  if (failure === "missing URL") vi.stubEnv("SERVING_BASE_URL", undefined);
  const result = getTariff(position.system, position.code);
  await expect(result).rejects.toBeInstanceOf(ServingError);
  await expect(result).rejects.toMatchObject({ status: 502, message });
  if (failure === "missing URL") expect(fetch).not.toHaveBeenCalled();
});

it.each([
  ["list", () => tariffs(request("/api/tariffs?limit=12"))],
  ["search", () => search(request("/api/search?q=Glukose"))],
  ["explain", () => explain(request("/api/explain", { code: position.code }))],
  ["coding check", () => codingCheck(request("/api/coding-check", { positions: [position] }))],
] as const)("%s returns the German detail on 502", async (_, route) => {
  const response = await route();
  expect(response.status).toBe(502);
  expect(await response.json()).toMatchObject({ status: 502, detail: message });
});

it("renders the list route's failure on the search page", async () => {
  const upstream = fetch;
  vi.stubGlobal("fetch", (url: string) =>
    url.startsWith("/api/") ? tariffs(request(url)) : upstream(url)
  );
  render(<SearchPage />);
  expect(await screen.findByText(message)).toBeVisible();
});

it("renders the message on record detail", async () => {
  render(await detail());
  expect(screen.getByText(message)).toBeVisible();
});

it("keeps an actual upstream HTTP 502 distinct from a connection failure", async () => {
  vi.mocked(fetch).mockResolvedValue(new Response(null, { status: 502 }));
  await expect(detail()).rejects.toThrow("serving GET /api/v1/tariffs/EAL/1234.00 -> 502");
});
