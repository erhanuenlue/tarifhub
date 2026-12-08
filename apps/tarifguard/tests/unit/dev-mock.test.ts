// @vitest-environment node
import { spawn } from "node:child_process";
import type { ChildProcess } from "node:child_process";
import { once } from "node:events";
import { createServer } from "node:net";
import type { AddressInfo } from "node:net";

import { afterAll, beforeAll, expect, it } from "vitest";

/**
 * `npm run dev:mock`, the start the repository README gives a reader who has no backend: the
 * console with data. It is started here as that reader starts it, on ports of its own, and asked
 * through the console's own routes, so an answer shows that the console reached both mock APIs.
 */

const freePort = () =>
  new Promise<number>((resolve) => {
    const probe = createServer().listen(0, "127.0.0.1", () => {
      const { port } = probe.address() as AddressInfo;
      probe.close(() => resolve(port));
    });
  });

let started: ChildProcess;
let base = "";

beforeAll(async () => {
  const [web, serving, analyst] = [await freePort(), await freePort(), await freePort()];
  base = `http://127.0.0.1:${web}`;
  let output = "";
  started = spawn("npm", ["run", "dev:mock", "--", "-p", String(web), "-H", "127.0.0.1"], {
    env: { ...process.env, MOCK_PORT: String(serving), MOCK_ANALYST_PORT: String(analyst) },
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

it("reaches the mock Change Analyst API", async () => {
  const response = await fetch(`${base}/api/analyst/health`);
  expect(response.status).toBe(200);
  expect(await response.json()).toEqual({ status: "ok", api_version: "1", warm: true });
}, 60_000);
