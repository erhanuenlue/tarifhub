import { expect, type Page, type Request } from "@playwright/test";

/**
 * Which import the 4700.00 journey is of, and which comparison the page has to show for it.
 *
 * The console's page shows an import's comparison unasked only when it followed that import from
 * its start to its end (ImportPanel); a page that opens when the import is over shows the newest
 * comparison the installation stores, which need not be the import's. So the journey has to know
 * whether its page started the import, and it knows by what it did, not by what went over the
 * wire: it opens the page only when no import runs, it lets the page have its answer to what it
 * asks of imports as it opens, and it starts the import itself or starts none. At the end the
 * installation's record of imports must hold, after the import that was its latest before the
 * page opened, the one the page started and no other. An import the installation records in
 * that time beside the page's own fails the step. One that starts after the step has read the
 * record is not seen by it.
 */

export type ImportJob = { job_id: string; status: string; edition?: string; report?: { comparison_key?: unknown }; [more: string]: unknown };

const POLL_MS = 3_000;
const IMPORTS = "/api/analyst/imports";
const LATEST = IMPORTS + "/latest";
const BESIDE = "another import ran beside this journey, so which comparison the page must show cannot be told";

/** The states an import job has on the API (analyst_api.ImportJob). In every one but «running» the import is at rest. */
const STATES = /^(running|done|partial|failed|interrupted)$/;

/** An answer that is an import job, as the API gives one: an ID that is not empty, in one of the API's states. */
function asJob(body: unknown, asked: string): ImportJob {
  expect(body, `${asked} was not answered with an import job`).toMatchObject({ job_id: expect.stringMatching(/./), status: expect.stringMatching(STATES) });
  return body as ImportJob;
}

/**
 * What an answer to the question for the latest import says: the job the installation reports
 * last, or null where none ran (a fresh installation, which answers 404 «Kein Import»). Every
 * other answer is a request that failed. It says nothing of imports, and is taken neither for an
 * import at rest nor for an installation without one.
 */
function latestOf(status: number, body: unknown, asked: string): ImportJob | null {
  if (status === 404 && (body as { title?: unknown } | null)?.title === "Kein Import") return null;
  expect(status, `the installation did not say which import is its latest: ${asked} answered ${status}`).toBe(200);
  return asJob(body, asked);
}

/** The import job the installation reports last; null where none ran. */
export async function latestImport(page: Page): Promise<ImportJob | null> {
  const response = await page.request.get(LATEST);
  return latestOf(response.status(), await response.json().catch(() => null), `GET ${LATEST}`);
}

/** Every import the installation records, newest first. */
export async function recordedImports(page: Page): Promise<ImportJob[]> {
  const response = await page.request.get(IMPORTS);
  expect(response.status(), `the installation did not list its imports: GET ${IMPORTS} answered ${response.status()}`).toBe(200);
  const jobs: unknown = await response.json();
  expect(Array.isArray(jobs), `GET ${IMPORTS} was not answered with a list`).toBe(true);
  return (jobs as unknown[]).map((job) => asJob(job, `GET ${IMPORTS}`));
}

/** The installation's latest import once no import runs: one under way is waited for, up to ``timeout``. */
export async function importAtRest(page: Page, timeout: number): Promise<ImportJob | null> {
  const until = Date.now() + timeout;
  let job = await latestImport(page);
  while (job?.status === "running") {
    expect(Date.now(), `the import ${job.job_id} is still running on the installation`).toBeLessThan(until);
    await page.waitForTimeout(POLL_MS);
    job = await latestImport(page);
  }
  return job;
}

/**
 * Opens the Change Analyst on an installation at rest. An import under way is waited for first.
 * Another client can still start one after that and before the page asks: the page is then told
 * of a running import it did not start, and this does not prevent that. It refuses it.
 *
 * The page asks for the latest import when its panel mounts, apart from everything else it
 * loads (ImportPanel). An answer that arrived after the page had started an import of its own
 * could name that import as over, and the page would take it for one it need not follow. So this
 * returns only when every such request the page has made is answered in full, and each answer
 * says what the installation said before the page opened: the same import in the same state, or
 * «Kein Import» where it had none. An answer that failed says neither. The page shows no import
 * after it, as it does where there is none, so the answer is read and not only the page. Where
 * an import was at rest before the page opened, the page must also show that one, at rest.
 *
 * Returns the installation's latest import before the page opened; null where it had none.
 */
async function openAtRest(page: Page, timeout: number): Promise<ImportJob | null> {
  const before = await importAtRest(page, timeout);
  const asked: Request[] = [];
  const note = (request: Request) => {
    if (new URL(request.url()).pathname === LATEST) asked.push(request);
  };
  page.on("request", note);
  await page.goto("/change-analyst/vergleichsarm");
  await expect(page.getByTestId("editions").getByRole("listitem").first()).toBeVisible();
  await expect.poll(() => asked.length, { message: "the page did not ask for the installation's latest import as it opened" }).toBeGreaterThan(0);
  // a panel that mounts twice asks twice: every request made by now, and any made meanwhile
  for (let n = 0; n < asked.length; n++) {
    const response = await asked[n].response();
    expect(response, "the page's request for the latest import was not answered").not.toBeNull();
    expect(await response!.finished(), "the answer to the page's request for the latest import broke off").toBeNull();
    const told = latestOf(response!.status(), await response!.json().catch(() => null), `the page's GET ${LATEST}`);
    expect(told && [told.job_id, told.status], `${BESIDE}: as it opened, the page was told of another latest import than the installation had before`).toEqual(before && [before.job_id, before.status]);
  }
  page.off("request", note);
  const panel = page.getByTestId("import-job");
  if (before) {
    await expect(panel.locator(".chip-version"), `${BESIDE}: before the page opened the installation's latest import was ${before.job_id}, and the page shows another`).toHaveText(before.job_id);
    await expect(page.getByTestId("import-status"), `${BESIDE}: the page shows ${before.job_id} running, which was at rest before the page opened`).not.toHaveText("läuft");
  } else {
    await expect(panel, `${BESIDE}: the installation had no import before the page opened, and the page shows one`).toHaveCount(0);
  }
  return before;
}

/**
 * The installation's record of imports since it was found at rest: after ``before`` (its latest
 * import then; null where it had none) it must hold ``started`` and nothing else, or nothing at
 * all where the page started none, and its newest import must be over. Returns that newest one.
 */
async function expectNoOtherImport(page: Page, before: ImportJob | null, started: string | null): Promise<ImportJob> {
  const recorded = await recordedImports(page);
  const known = before ? recorded.findIndex((job) => job.job_id === before.job_id) : recorded.length;
  expect(known, `the installation no longer records the import ${before?.job_id}, its latest before the page opened`).toBeGreaterThanOrEqual(0);
  expect(
    recorded.slice(0, known).map((job) => job.job_id),
    `${BESIDE}: since the installation was found at rest it records other imports than ${started ? "the one this page started" : "none, and this page started none"}`,
  ).toEqual(started ? [started] : []);
  const [job] = recorded;
  expect(job, "the installation records no import").toBeDefined();
  expect(job.status, `${BESIDE}: the import ${job.job_id} is running`).not.toBe("running");
  return job;
}

export type ImportStep = {
  /** The import the edition on the page comes from: the one this page started, or the one at rest before it opened. */
  job: ImportJob;
  /** Whether this page started it and followed it to its end: only then the page shows its comparison unasked. */
  startedHere: boolean;
  /** How long the import this page started took, in seconds; null where the page started none. */
  seconds: number | null;
};

/**
 * The journey's import step: opens the Change Analyst and imports the edition the page offers,
 * with one click, where it offers one (``button``; an installation that has the edition is not
 * imported again).
 *
 * The page opens on an installation at rest and has its answer to what it asked of imports
 * before anything is clicked (``openAtRest``). Where the page starts an import, that import is
 * the one its own click was answered with: the page has to show that one running, and the same
 * one when it is over. At the end the installation must record, since it was found at rest, that
 * import and no other, or none where the page started none (``expectNoOtherImport``). Otherwise
 * another import ran beside the journey, and which comparison the page must show cannot be told:
 * the step fails.
 */
export async function importOnThePage(
  page: Page,
  options: { timeout: number; button?: "import-start" | "import-again"; beforeStart?: () => Promise<void> },
): Promise<ImportStep> {
  const { timeout, button = "import-start" } = options;
  const before = await openAtRest(page, timeout);
  const start = page.getByTestId(button);
  const status = page.getByTestId("import-status");
  const shown = page.getByTestId("import-job").locator(".chip-version");

  let started: string | null = null;
  let seconds: number | null = null;
  if (await start.isVisible()) {
    await options.beforeStart?.();
    const began = Date.now();
    const answered = page.waitForResponse((response) => response.request().method() === "POST" && new URL(response.url()).pathname === IMPORTS);
    await start.click();
    const answer = await (await answered).json();
    expect(answer, "the page's start of the import was not answered with a running import").toMatchObject({ job_id: expect.any(String), status: "running" });
    started = answer.job_id as string;
    // the page shows the import it started, running, and the same one when it is over
    await expect(shown, "the page does not show the import it started").toHaveText(started);
    await expect(status).toHaveText("läuft");
    await expect(status, `the import ${started} is still running`).not.toHaveText("läuft", { timeout });
    await expect(shown, `${BESIDE}: the page started ${started} and now shows another`).toHaveText(started);
    seconds = Math.round((Date.now() - began) / 1000);
  } else {
    expect(before, "the installation reports no import and the page offers none to start: nothing names the comparison this journey is of").not.toBeNull();
  }
  const job = await expectNoOtherImport(page, before, started);
  return { job, startedHere: started !== null, seconds };
}

/**
 * A page for a test that starts no import, opened after the installation's latest import: the
 * installation is at rest before the page opens, the page shows that import at rest, and the
 * installation records none after it. Returns that import, in whatever state it ended. Where it
 * reports a comparison, that one is among those the page lists, since the page loaded its list
 * when the import was over (``expectComparisonOf`` with ``startedHere`` false opens it). An
 * import that failed or was interrupted need not report one, and ``expectComparisonOf`` fails
 * for it.
 */
export async function openAfterTheImport(page: Page, timeout: number): Promise<ImportJob> {
  const before = await openAtRest(page, timeout);
  expect(before, "the installation reports no import: run the journey that imports the edition first").not.toBeNull();
  return expectNoOtherImport(page, before, null);
}

/**
 * The comparison on screen is the one the import reports: an installation may hold others, and
 * the import's need not be the newest of them (an import that finds its comparison stored
 * reports that one and builds none).
 *
 * ``startedHere`` says whether this page started the import and followed it to its end
 * (``importOnThePage``). If it did, the page itself has to show the import's comparison, and
 * nothing is selected for it. A page that opened when the import was over shows the newest stored
 * comparison: there the reported one is opened through «Gespeicherter Vergleich», the picker the
 * page draws where it lists more than one.
 */
export async function expectComparisonOf(
  page: Page,
  job: { report?: { comparison_key?: unknown } },
  startedHere: boolean,
): Promise<string> {
  const key = String(job.report?.comparison_key);
  expect(key, "the import reports no comparison").toMatch(/^[0-9a-f]{64}$/);
  const comparison = page.getByTestId("comparison");
  if (!startedHere) {
    // a comparison is on screen once the list it comes from is loaded, the picker with it
    await expect(comparison).toBeVisible();
    const picker = page.getByLabel("Gespeicherter Vergleich");
    if (await picker.isVisible()) {
      await expect(
        picker.locator(`option[value="${key}"]`),
        "the installation does not list the comparison the import reports",
      ).toHaveCount(1);
      await picker.selectOption(key);
    }
  }
  await expect(comparison.locator(`[title="${key}"]`), "the page does not show the comparison the import reports").toBeVisible();
  return key;
}
