// @vitest-environment node
// (the mock reads its fixtures beside its own file, which it finds as Node gives it)
import { createServer } from "node:net";
import type { AddressInfo } from "node:net";

import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";

/**
 * The mocked Analyst API of the offline browser tests (tests/mock-analyst.mjs), asked directly and
 * with a clock the test sets. What it records of imports and of the comparisons they build has to
 * be something the real API could answer (tools/commentary_rag/analyst_store.py: a comparison
 * names the import that stored it; imports are listed by created_at DESC, job_id DESC). The mock
 * runs in this process, on a port of its own.
 */

type Job = {
  job_id: string;
  status: string;
  created_at: string;
  finished_at: string | null;
  report: { job_id: string; comparison_key: string } | null;
};
type Comparison = { comparison_key: string; job_id: string; created_at: string };

let base = "";

async function ask<T>(path: string, method = "GET"): Promise<T> {
  const response = await fetch(`${base}/api/v1/${path}`, { method });
  return (response.status === 204 ? null : await response.json()) as T;
}

/** One import from its start to its end: the mock answers «done» at the second ask. */
async function imported(): Promise<Job> {
  const started = await ask<Job>("imports", "POST");
  await ask<Job>("imports/latest");
  const ended = await ask<Job>("imports/latest");
  expect(ended).toMatchObject({ job_id: started.job_id, status: "done" });
  return ended;
}

const at = (time: string | null) => Date.parse(String(time));
const ids = (jobs: Job[]) => jobs.map((job) => job.job_id);

beforeAll(async () => {
  const port = await new Promise<number>((resolve) => {
    const probe = createServer().listen(0, "127.0.0.1", () => {
      const { port: free } = probe.address() as AddressInfo;
      probe.close(() => resolve(free));
    });
  });
  process.env.MOCK_ANALYST_PORT = String(port);
  base = `http://127.0.0.1:${port}`;
  await import("../mock-analyst.mjs");
  const up = () => fetch(`${base}/api/v1/health`).then((response) => response.ok, () => false);
  for (let tries = 0; tries < 100 && !(await up()); tries++) await new Promise((resolve) => setTimeout(resolve, 20));
});

// every test begins on a mock that records no import (the call the mock has for that)
beforeEach(() => ask("imports", "DELETE"));
afterEach(() => vi.useRealTimers());

describe("the mocked Analyst API", () => {
  it("names, for every comparison, the import that built it: in the list, in its view, and after an import that finds it stored", async () => {
    /** The listed comparisons: each is of an import the record holds, was made while that import ran, and its view says the same. */
    async function listed(): Promise<Comparison[]> {
      const recorded = await ask<Job[]>("imports");
      const comparisons = await ask<Comparison[]>("comparisons");
      for (const comparison of comparisons) {
        const job = recorded.find((candidate) => candidate.job_id === comparison.job_id);
        expect(
          job,
          `the comparison ${comparison.comparison_key.slice(0, 8)} names the import ${comparison.job_id}, and the record of imports holds ${ids(recorded).join(", ")}`,
        ).toBeDefined();
        expect(at(comparison.created_at), "the comparison is older than the import that built it").toBeGreaterThanOrEqual(at(job!.created_at));
        expect(at(comparison.created_at), "the comparison is younger than the end of the import that built it").toBeLessThanOrEqual(at(job!.finished_at));
        const view = await ask<{ comparison: Comparison }>("comparisons/" + comparison.comparison_key);
        expect(view.comparison, "the view of the comparison names another import or time than the list").toMatchObject({
          job_id: comparison.job_id,
          created_at: comparison.created_at,
        });
      }
      return comparisons;
    }
    const built = (comparisons: Comparison[]) => comparisons.map((comparison) => [comparison.comparison_key, comparison.job_id]);

    const first = await imported();
    expect(built(await listed())).toEqual([[first.report?.comparison_key, first.job_id]]);

    // the second import builds a new comparison; the first one stays, as the first import built it
    const second = await imported();
    expect(second.report?.comparison_key).not.toBe(first.report?.comparison_key);
    const both = [
      [second.report?.comparison_key, second.job_id],
      [first.report?.comparison_key, first.job_id],
    ];
    expect(built(await listed())).toEqual(both);

    // the third import finds the new comparison stored, reports it and builds none
    const third = await imported();
    expect(third.report?.comparison_key).toBe(second.report?.comparison_key);
    expect(built(await listed())).toEqual(both);

    // a mock that records no import lists no comparison and knows none by its key
    await ask("imports", "DELETE");
    expect(await ask<Comparison[]>("comparisons")).toEqual([]);
    expect(await ask<{ status: number }>("comparisons/" + first.report?.comparison_key)).toMatchObject({ status: 404 });
  });

  it("lists its imports in the store's order (created_at DESC, job_id DESC) although the clock goes back between two starts", async () => {
    const storeOrder = (a: Job, b: Job) => at(b.created_at) - at(a.created_at) || (a.job_id < b.job_id ? 1 : -1);

    vi.setSystemTime("2026-12-07T10:00:00Z");
    const first = await imported();
    vi.setSystemTime("2026-12-07T09:59:50Z"); // ten seconds back
    const started = await ask<Job>("imports", "POST");
    vi.setSystemTime("2026-12-07T09:59:40Z"); // and back once more before that import ends
    await ask<Job>("imports/latest");
    const second = await ask<Job>("imports/latest");
    expect(second).toMatchObject({ job_id: started.job_id, status: "done" });

    const recorded = await ask<Job[]>("imports");
    expect(ids(recorded), "the import started last is not listed first").toEqual([second.job_id, first.job_id]);
    expect(ids(recorded), "the list is not in the order the store gives it").toEqual(ids([...recorded].sort(storeOrder)));
    expect(at(second.finished_at), "the import ended before it began").toBeGreaterThanOrEqual(at(second.created_at));
    expect((await ask<Job>("imports/latest")).job_id, "the latest import is not the first of that order").toBe(recorded[0].job_id);
  });
});
