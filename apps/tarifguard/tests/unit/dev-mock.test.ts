// @vitest-environment node
import { spawn } from "node:child_process";
import type { ChildProcess } from "node:child_process";
import { once } from "node:events";
import { createServer } from "node:net";
import type { AddressInfo } from "node:net";
import { connect } from "node:net";
import { networkInterfaces } from "node:os";

import { afterAll, beforeAll, expect, it } from "vitest";

import preparation from "@/lib/preparation.json";
import approved from "../fixtures/evidence/real-pair-a.json";

/**
 * `npm run dev:mock`, the start the repository README gives a reader who has no backend: the
 * console with data. It is started here as that reader starts it, with the mock APIs on the
 * script's own default ports and only the console moved to a free one, and asked through the
 * console's own routes, so an answer shows that the console reached both mock APIs.
 * Unlike its neighbours this test starts `next dev`: run the suite with no development server
 * running from this directory, because two of them share `.next` and break each other.
 */

const freePort = () =>
  new Promise<number>((resolve) => {
    const probe = createServer().listen(0, "127.0.0.1", () => {
      const { port } = probe.address() as AddressInfo;
      probe.close(() => resolve(port));
    });
  });

/** The addresses under which other machines reach this one (a link-local one needs a zone, so it is left out). */
const outside = Object.values(networkInterfaces())
  .flatMap((entries) => entries ?? [])
  .filter((entry) => !entry.internal && !entry.scopeid)
  .map((entry) => entry.address);

const answers = (host: string, port: number) =>
  new Promise<boolean>((resolve) => {
    const socket = connect({ host, port, timeout: 2_000 });
    const done = (open: boolean) => {
      socket.destroy();
      resolve(open);
    };
    socket.once("connect", () => done(true)).once("error", () => done(false)).once("timeout", () => done(false));
  });

let started: ChildProcess;
let web = 0;
let base = "";

beforeAll(async () => {
  web = await freePort();
  base = `http://127.0.0.1:${web}`;
  let output = "";
  started = spawn("npm", ["run", "dev:mock", "--", "-p", String(web)], {
    detached: true, // a process group of its own, so that afterAll stops all of it
    stdio: ["ignore", "pipe", "pipe"],
  });
  started.stdout?.on("data", (chunk) => (output += chunk));
  started.stderr?.on("data", (chunk) => (output += chunk));
  const up = () => fetch(base).then((response) => response.ok, () => false);
  for (let tries = 0; tries < 240 && started.exitCode === null && !(await up()); tries++) {
    await new Promise((resolve) => setTimeout(resolve, 250));
  }
  if (!(await up())) throw new Error(`npm run dev:mock did not bring the console up:\n${output}`);
}, 120_000);

afterAll(async () => {
  if (started.exitCode !== null) return;
  process.kill(-started.pid!, "SIGTERM");
  await once(started, "exit");
});

it("shows the fixture records of the mock serving API", async () => {
  const response = await fetch(`${base}/api/tariffs`);
  expect(response.status).toBe(200);
  const records = (await response.json()) as { tariff_code: string; version: number; designation: { de: string } }[];
  // the list holds the latest version of each record: the fixture's second version of AA.00.0010
  expect(records.find((record) => record.tariff_code === "AA.00.0010")).toMatchObject({
    version: 2,
    designation: { de: "Grundkonsultation (rev)" },
  });
}, 60_000);

it("reaches the mock Change Analyst API, which says it is the mock (the console's mock notice, issue #136)", async () => {
  const response = await fetch(`${base}/api/analyst/health`);
  expect(response.status).toBe(200);
  expect(await response.json()).toEqual({ status: "ok", api_version: "1", warm: true, mock: true });
}, 60_000);

it("answers the first question with the author's approvals, and counts the passages of today's index", async () => {
  const api = async (path: string, body?: object) => {
    const response = await fetch(`${base}/api/analyst/${path}`, body && { method: "POST", headers: { "content-type": "application/json", origin: base }, body: JSON.stringify(body) });
    expect(response.ok, path).toBe(true);
    return response.json();
  };
  await api("imports", { edition: "2026-07-01" });
  for (let polls = 0; polls < 3; polls++) await api("imports/latest");
  const [comparison] = await api("comparisons");
  const passages = (documents: { edition: string; passages: number }[]) => documents.map((d) => [d.edition, d.passages]);
  expect(passages(comparison.summary.index.coverage.documents)).toEqual(passages(preparation.documents));

  const answer = await api("evidence-answers", { comparison: comparison.comparison_key, positions: ["1368.00", "4700.00"] });
  expect(answer.mode).toBe("Mock");
  expect(answer.overview.statements).toEqual(approved[0].overview.statements);
  expect(JSON.stringify(answer.overview.statements)).toContain("Die Erhöhung gleicht die tiefere Auftragstaxe aus");
}, 60_000);

it.skipIf(outside.length === 0)(
  "answers on this machine only, the console and both mock APIs (skipped where the machine has no other address)",
  async () => {
    const ports = [web, Number(process.env.MOCK_PORT ?? 8789), Number(process.env.MOCK_ANALYST_PORT ?? 8788)];
    for (const port of ports) {
      expect(await answers("127.0.0.1", port), `127.0.0.1:${port}`).toBe(true);
      for (const host of outside) expect(await answers(host, port), `${host}:${port}`).toBe(false);
    }
  },
  60_000,
);
