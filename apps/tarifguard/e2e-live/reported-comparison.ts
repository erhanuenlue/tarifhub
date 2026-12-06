import { expect, type Page } from "@playwright/test";

/**
 * Which import the 4700.00 journey is of, and which comparison the page has to show for it.
 *
 * The console's page shows an import's comparison unasked only when it followed that import from
 * its start to its end (ImportPanel); a page that opens when the import is over shows the newest
 * comparison the installation stores, which need not be the import's. So the journey has to know
 * whether its page started the import, and it knows by what it did, not by what went over the
 * wire: it opens the page only when no import runs, it starts the import itself or starts none,
 * and at the end the installation's latest import must be the one the page started, or the one
 * that was at rest before the page opened. Any other import that ran beside the journey fails it.
 */

export type ImportJob = { job_id: string; status: string; edition?: string; report?: { comparison_key?: unknown }; [more: string]: unknown };

const POLL_MS = 3_000;

/** The import job the installation reports last; null where none ran (a fresh installation). */
export async function latestImport(page: Page): Promise<ImportJob | null> {
  const response = await page.request.get("/api/analyst/imports/latest");
  return response.status() === 404 ? null : await response.json();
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
 * An import under way is waited for before the page opens, so the page is never told of an import
 * it did not start. Where the page starts one, the import is the one its own click was answered
 * with: the page has to show that one running, and the same one when it is over. At the end the
 * installation's latest import has to be that one, or, where the page started none, the one that
 * was at rest before the page opened. Otherwise another import ran beside the journey, and which
 * comparison the page must show cannot be told: the step fails.
 */
export async function importOnThePage(
  page: Page,
  options: { timeout: number; button?: "import-start" | "import-again"; beforeStart?: () => Promise<void> },
): Promise<ImportStep> {
  const { timeout, button = "import-start" } = options;
  const before = await importAtRest(page, timeout);
  await page.goto("/change-analyst");
  await expect(page.getByTestId("editions").getByRole("listitem").first()).toBeVisible();
  const start = page.getByTestId(button);
  const status = page.getByTestId("import-status");
  const shown = page.getByTestId("import-job").locator(".chip-version");
  const beside = "another import ran beside this journey, so which comparison the page must show cannot be told";

  let started: string | null = null;
  let seconds: number | null = null;
  if (await start.isVisible()) {
    await options.beforeStart?.();
    const began = Date.now();
    const answered = page.waitForResponse(
      (response) => response.request().method() === "POST" && new URL(response.url()).pathname === "/api/analyst/imports",
    );
    await start.click();
    const answer = await (await answered).json();
    expect(answer, "the page's start of the import was not answered with a running import").toMatchObject({ job_id: expect.any(String), status: "running" });
    started = answer.job_id as string;
    // the page shows the import it started, running, and the same one when it is over
    await expect(shown, "the page does not show the import it started").toHaveText(started);
    await expect(status).toHaveText("läuft");
    await expect(status, `the import ${started} is still running`).not.toHaveText("läuft", { timeout });
    await expect(shown, `${beside}: the page started ${started} and now shows another`).toHaveText(started);
    seconds = Math.round((Date.now() - began) / 1000);
  } else {
    expect(before, "the installation reports no import and the page offers none to start: nothing names the comparison this journey is of").not.toBeNull();
    // the page shows the import that was at rest before it opened, at rest
    await expect(shown, `${beside}: before the page opened the installation's latest import was ${before!.job_id}, and the page shows another`).toHaveText(before!.job_id);
    await expect(status, `${beside}: the page shows ${before!.job_id} running, which was at rest before the page opened`).not.toHaveText("läuft");
  }
  const job = await latestImport(page);
  expect(
    { job_id: job?.job_id, running: job?.status === "running" },
    `${beside}: the installation's latest import is not the one ${started ? "this page started" : "at rest before the page opened"}`,
  ).toEqual({ job_id: started ?? before!.job_id, running: false });
  return { job: job!, startedHere: started !== null, seconds };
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
