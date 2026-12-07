import http from "node:http";
import type { AddressInfo } from "node:net";

import { expect, type Page, test } from "@playwright/test";

import { expectComparisonOf, importAtRest, type ImportJob, importOnThePage, latestImport, openAfterTheImport } from "../e2e-live/reported-comparison";

/**
 * Control of the live 4700.00 journey's import step and of how it finds the comparison an import
 * reports (e2e-live/reported-comparison.ts), on the mocked console.
 *
 * An import that finds its comparison stored reports that one and builds none, so the import's
 * comparison need not be the newest the installation stores; a page opened afresh shows the
 * newest. The journey must then open the reported one itself, and must not do so where its page
 * started the import and followed it to its end: there the page has to show it unasked. Whether
 * the page started it the journey knows from what it did (it opens the page only when no import
 * runs, lets the page take in what it asks as it opens, and starts the import itself or starts
 * none), and an import the installation records beside it fails the step. The mock refuses a
 * second import while one runs, as the real API does, so every other import here starts when the
 * one before it is over. Every control makes the installation it needs: none depends on a test
 * before it.
 */

const NEWER = "b".repeat(64); // a comparison stored after the one the import reports
const EDITION = { data: { edition: "2026-07-01" } };
const WAIT = 30_000; // the mocked import is over at the second ask
const IMPORTS = "/api/analyst/imports";
const BESIDE = /another import ran beside this journey, so which comparison the page must show cannot be told/;

/** The same installation with one more comparison, stored later: listed first, as the store
 * orders them (newest first), with the content of ``like`` under its key. */
async function withNewerComparison(page: Page, like: string): Promise<void> {
  await page.route("**/api/analyst/comparisons", async (route) => {
    const response = await route.fetch();
    const list = await response.json();
    await route.fulfill({ response, json: [{ ...list[0], comparison_key: NEWER, created_at: "2026-12-07T00:00:00+00:00" }, ...list] });
  });
  await page.route("**/api/analyst/comparisons/" + NEWER, async (route) => {
    const response = await route.fetch({ url: route.request().url().replace(NEWER, like) });
    const view = await response.json();
    await route.fulfill({ response, json: { ...view, comparison: { ...view.comparison, comparison_key: NEWER } } });
  });
}

/** An installation that has the edition, with no import running: imported here where the mock is fresh. */
async function withTheEditionImported(page: Page): Promise<string> {
  if (!(await latestImport(page))) await page.request.post(IMPORTS, EDITION);
  await importAtRest(page, WAIT);
  const stored = (await (await page.request.get("/api/analyst/comparisons")).json()) as { comparison_key: string }[];
  expect(stored.length).toBeGreaterThan(0);
  return stored[0].comparison_key;
}

/** Another client starts an import, which the installation accepts only when none runs. */
async function startedByAnother(page: Page): Promise<ImportJob> {
  const answer = await page.request.post(IMPORTS, EDITION);
  expect(answer.status(), "the installation did not accept the other client's import").toBe(202);
  return answer.json();
}

const isPost = (request: { method(): string; url(): string }) => request.method() === "POST" && new URL(request.url()).pathname === IMPORTS;

test("control: a fresh page opens a newer comparison, and the journey opens the one the import reports", async ({ page }) => {
  const reported = await withTheEditionImported(page);
  expect(reported).not.toBe(NEWER);

  await withNewerComparison(page, reported);
  await page.goto("/change-analyst");
  const comparison = page.getByTestId("comparison");
  await expect(comparison.locator(`[title="${NEWER}"]`), "the fresh page does not open the newest comparison").toBeVisible();

  // where the page started the import it has to show the import's comparison unasked: the
  // journey selects nothing then, and a page that shows another one fails
  const job = { report: { comparison_key: reported } };
  await expect(expectComparisonOf(page, job, true)).rejects.toThrow(/does not show the comparison the import reports/);
  await expect(comparison.locator(`[title="${NEWER}"]`)).toBeVisible();

  // on a page that did not start the import, the journey opens the reported comparison
  expect(await expectComparisonOf(page, job, false)).toBe(reported);
  await expect(comparison.locator(`[title="${reported}"]`)).toBeVisible();
  await expect(page.getByLabel("Gespeicherter Vergleich")).toHaveValue(reported);
});

test("control: an import under way is waited for before the page opens: the page started none, and the journey opens that import's comparison itself", async ({ page }) => {
  await withTheEditionImported(page);
  // an import is started and reported as running, before any page is open
  const started = await startedByAnother(page);
  expect(started.status).toBe("running");
  // what the page is told of imports, once it is open: every answer, read to its end
  const told: Promise<string>[] = [];
  page.on("response", (response) => {
    if (new URL(response.url()).pathname === IMPORTS + "/latest") told.push(response.json().then((job) => String(job.status)));
  });

  const step = await importOnThePage(page, { timeout: WAIT });
  expect(step).toMatchObject({ startedHere: false, seconds: null, job: { job_id: started.job_id, status: "done" } });
  await expect(page.getByTestId("import-status")).toHaveText("erledigt");
  // a page may ask more than once as it opens: it is told at least once, and never that the import runs
  const statuses = await Promise.all(told);
  expect(statuses.length, "the page did not ask for the installation's latest import").toBeGreaterThan(0);
  expect([...new Set(statuses)], "the page was told of the import when it was over, and never that it ran").toEqual(["done"]);

  // with a newer comparison stored, such a page opens that one, not the import's
  const reported = String(step.job.report?.comparison_key);
  await withNewerComparison(page, reported);
  await page.goto("/change-analyst");
  const comparison = page.getByTestId("comparison");
  await expect(comparison.locator(`[title="${NEWER}"]`)).toBeVisible();
  // a journey that waited for the page to show the import's comparison unasked would wait in vain
  await expect(expectComparisonOf(page, step.job, true)).rejects.toThrow(/does not show the comparison the import reports/);
  // the journey knows its page started none, and opens the reported comparison itself
  expect(await expectComparisonOf(page, step.job, step.startedHere)).toBe(reported);
  await expect(page.getByLabel("Gespeicherter Vergleich")).toHaveValue(reported);
});

test("control: a page that starts an import and follows it to its end shows that import's comparison unasked, although a newer one is stored", async ({ page }) => {
  await withNewerComparison(page, await withTheEditionImported(page));
  const comparison = page.getByTestId("comparison");
  const step = await importOnThePage(page, {
    timeout: WAIT,
    button: "import-again",
    // before its import the page shows the newest stored comparison, as every fresh page does
    beforeStart: () => expect(comparison.locator(`[title="${NEWER}"]`)).toBeVisible(),
  });
  expect(step.startedHere).toBe(true);
  await expect(page.getByTestId("import-status")).toHaveText("erledigt");
  await expect(page.getByTestId("edition-2026-07-01")).toContainText("importiert ·");
  const reported = String(step.job.report?.comparison_key);
  expect(reported).not.toBe(NEWER);

  // nothing is selected for the page: it left the newest comparison for the import's by itself
  expect(await expectComparisonOf(page, step.job, step.startedHere)).toBe(reported);
  await expect(comparison.locator(`[title="${NEWER}"]`)).toHaveCount(0);
  await expect(page.getByLabel("Gespeicherter Vergleich")).toHaveValue(reported);
});

test("control: the page has its answer to what it asked of imports as it opened before the journey starts an import on it", async ({ page }) => {
  await withNewerComparison(page, await withTheEditionImported(page));
  // What the page asks of imports as it opens is answered late: once an import the page started
  // meanwhile is over on the installation, or after two seconds. An answer that then names the
  // page's own import as over tells the page there is nothing to follow, and the page would
  // never show that import's comparison.
  const order: string[] = [];
  let held = 0;
  let answered = 0;
  page.on("request", (request) => {
    if (isPost(request)) order.push("the page starts its import");
  });
  const posted = () => order.includes("the page starts its import");
  await page.route("**" + IMPORTS + "/latest", async (route) => {
    if (posted()) {
      // the page following its own import: let through once every answer held back has gone out
      while (answered < held) await new Promise((resolve) => setTimeout(resolve, 50));
      return route.continue();
    }
    held += 1;
    const until = Date.now() + 2_000;
    while (!posted() && Date.now() < until) await new Promise((resolve) => setTimeout(resolve, 50));
    if (posted()) await importAtRest(page, WAIT);
    const response = await route.fetch();
    await route.fulfill({ response });
    order.push("the page has its answer");
    answered += 1;
  });

  const comparison = page.getByTestId("comparison");
  const step = await importOnThePage(page, { timeout: WAIT, button: "import-again" });
  expect(step.startedHere).toBe(true);
  expect(held, "the page asked nothing of imports as it opened").toBeGreaterThan(0);
  expect.soft(order, "the journey started the import before the page had its answer").toEqual([...Array(held).fill("the page has its answer"), "the page starts its import"]);
  // so the page followed its import to its end, and shows that import's comparison unasked
  const reported = String(step.job.report?.comparison_key);
  expect(reported).not.toBe(NEWER);
  expect(await expectComparisonOf(page, step.job, step.startedHere)).toBe(reported);
  await expect(comparison.locator(`[title="${NEWER}"]`)).toHaveCount(0);
});

test("control: an import that another starts and ends before the page starts its own fails the journey's import step, although the page shows only its own", async ({ page }) => {
  await withTheEditionImported(page);
  // the page is open and offers the import; before the journey clicks, another client's import runs to its end
  let other: ImportJob | null = null;
  const step = importOnThePage(page, {
    timeout: WAIT,
    button: "import-again",
    beforeStart: async () => {
      other = await startedByAnother(page);
      expect(await importAtRest(page, WAIT)).toMatchObject({ job_id: other.job_id, status: "done" });
    },
  });
  await expect(step).rejects.toThrow(BESIDE);
  // the page's own import started, ran and ended on the page, which shows nothing of the other
  expect(other).not.toBeNull();
  const latest = await importAtRest(page, WAIT);
  expect(latest?.job_id).not.toBe(other!.job_id);
  await expect(page.getByTestId("import-job").locator(".chip-version")).toHaveText(latest!.job_id);
  await expect(page.getByTestId("import-status")).toHaveText("erledigt");
});

test("control: an import that another starts once the page's own is over, before the page has seen it end, fails the journey's import step: the page then follows the other one", async ({ page }) => {
  await withTheEditionImported(page);
  // The page starts its import. When it first asks how the import goes, the import has ended on
  // the installation and another client has started one more: the page is told of that one.
  let started = false;
  let other: ImportJob | null = null;
  let refused = 0;
  let staged: Promise<void> | null = null;
  page.on("request", (request) => {
    if (isPost(request)) started = true;
  });
  await page.route("**" + IMPORTS + "/latest", async (route) => {
    if (started) {
      staged ??= (async () => {
        // while the page's import runs the installation starts no other
        refused = (await page.request.post(IMPORTS, EDITION)).status();
        await importAtRest(page, WAIT);
        other = await startedByAnother(page);
      })();
      await staged;
    }
    await route.continue();
  });

  await expect(importOnThePage(page, { timeout: WAIT, button: "import-again" })).rejects.toThrow(BESIDE);
  expect(refused, "the mock started a second import while one ran, which the real API refuses").toBe(409);
  // the page did follow the other import to its end, and shows it, over
  expect(other).not.toBeNull();
  await expect(page.getByTestId("import-job").locator(".chip-version")).toHaveText(other!.job_id);
  await expect(page.getByTestId("import-status")).toHaveText("erledigt", { timeout: WAIT });
  expect(await importAtRest(page, WAIT)).toMatchObject({ job_id: other!.job_id, status: "done" });
});

test("control: an import that another starts while the page opens fails the journey's import step too, where the page starts none", async ({ page }) => {
  await withTheEditionImported(page);
  // the installation is at rest when the journey asks, and another import starts as the page opens
  let staged: Promise<ImportJob> | null = null;
  await page.route("**" + IMPORTS + "/latest", async (route) => {
    await (staged ??= startedByAnother(page));
    await route.continue();
  });

  await expect(importOnThePage(page, { timeout: WAIT })).rejects.toThrow(BESIDE);
  expect(staged).not.toBeNull();
  const other = await staged!;
  await expect(page.getByTestId("import-job").locator(".chip-version")).toHaveText(other.job_id);
  await expect(page.getByTestId("import-status")).toHaveText("erledigt", { timeout: WAIT });
  expect(await importAtRest(page, WAIT)).toMatchObject({ job_id: other.job_id, status: "done" });
});

test("control: a test that starts no import opens its page only when the installation is at rest, on the import that is then its latest", async ({ page }) => {
  await withTheEditionImported(page);
  // an import is under way when the test begins: a page opened now would be told that it runs
  const started = await startedByAnother(page);
  const told: Promise<string>[] = [];
  page.on("response", (response) => {
    if (new URL(response.url()).pathname === IMPORTS + "/latest") told.push(response.json().then((job) => String(job.status)));
  });
  const job = await openAfterTheImport(page, WAIT);
  expect(job).toMatchObject({ job_id: started.job_id, status: "done" });
  const statuses = await Promise.all(told);
  expect(statuses.length).toBeGreaterThan(0);
  expect([...new Set(statuses)]).toEqual(["done"]);
  await expect(page.getByTestId("import-job").locator(".chip-version")).toHaveText(started.job_id);
  // the page opened after the import lists its comparison, and the journey opens it
  expect(await expectComparisonOf(page, job, false)).toBe(String(job.report?.comparison_key));

  // an import that another starts as such a page opens fails it
  let staged: Promise<ImportJob> | null = null;
  await page.route("**" + IMPORTS + "/latest", async (route) => {
    await (staged ??= startedByAnother(page));
    await route.continue();
  });
  await expect(openAfterTheImport(page, WAIT)).rejects.toThrow(BESIDE);
  await expect(page.getByTestId("import-status")).toHaveText("erledigt", { timeout: WAIT });
});

test("control: a status request that fails is neither an import at rest nor a fresh installation", async ({ browser }) => {
  // a console that answers the question for the latest import as this control says
  let answer: { status: number; body: unknown } = { status: 503, body: {} };
  const server = http.createServer((_, res) => {
    res.writeHead(answer.status, { "content-type": answer.status === 200 ? "application/json" : "application/problem+json" });
    res.end(JSON.stringify(answer.body));
  });
  await new Promise<void>((resolve) => server.listen(0, "127.0.0.1", resolve));
  const context = await browser.newContext({ baseURL: `http://127.0.0.1:${(server.address() as AddressInfo).port}` });
  try {
    const page = await context.newPage();
    const problem = (status: number, title: string) => ({ status, body: { type: "about:blank", title, status, detail: "as the console's proxy answers" } });
    const unsaid = /the installation did not say which import is its latest: GET \/api\/analyst\/imports\/latest answered \d+/;
    // the proxy without its Analyst API, the API not ready, a path that is no import's
    for (const failed of [problem(502, "Analyst-Dienst nicht erreichbar"), problem(503, "Dienst nicht bereit"), problem(500, "Internal Server Error"), problem(404, "Not Found")]) {
      answer = failed;
      await expect(latestImport(page), `${failed.status} was read as an answer`).rejects.toThrow(unsaid);
      await expect(importAtRest(page, WAIT), `${failed.status} was taken for an installation at rest`).rejects.toThrow(unsaid);
    }
    // a success that names no job
    answer = { status: 200, body: { status: "ok" } };
    await expect(importAtRest(page, WAIT)).rejects.toThrow(/was not answered with an import job/);
    // the two documented answers are read: no import yet, and a job
    answer = problem(404, "Kein Import");
    expect(await importAtRest(page, WAIT)).toBeNull();
    answer = { status: 200, body: { job_id: "imp-20261207T000000Z-00000000", status: "done" } };
    expect(await importAtRest(page, WAIT)).toEqual({ job_id: "imp-20261207T000000Z-00000000", status: "done" });
  } finally {
    await context.close();
    server.closeAllConnections();
    await new Promise((resolve) => server.close(resolve));
  }
});
