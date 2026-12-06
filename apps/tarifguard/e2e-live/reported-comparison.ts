import { expect, type Page } from "@playwright/test";

/**
 * What the page itself is told about imports, from this call on (make it before the page opens).
 * The console's page shows a job's comparison unasked at the job's end only when it saw that job
 * running, in the answer to its own start of it or to one of its own polls (ImportPanel). What
 * was reported about the job before the page opened, or beside it, says nothing about the page.
 */
export function watchImports(page: Page): { sawRunning(jobId: string): Promise<boolean> } {
  const running = new Set<string>();
  const read: Promise<void>[] = [];
  page.on("response", (response) => {
    if (!/\/api\/analyst\/imports(\/latest)?$/.test(new URL(response.url()).pathname)) return;
    read.push(
      response.json().then(
        (job) => {
          if (job?.status === "running" && typeof job.job_id === "string") running.add(job.job_id);
        },
        () => undefined, // an answer the page could not read either told it nothing
      ),
    );
  });
  return {
    async sawRunning(jobId: string) {
      await Promise.all(read);
      return running.has(jobId);
    },
  };
}

/**
 * The comparison on screen is the one the import reports: an installation may hold others, and
 * the import's need not be the newest of them (an import that finds its comparison stored
 * reports that one and builds none).
 *
 * ``witnessed`` says whether this page saw the import running and finish (``watchImports``). If
 * it did, the page itself has to show the import's comparison, and nothing is selected for it. A
 * page that first heard of the import when it was over shows the newest stored comparison: there
 * the reported one is opened through «Gespeicherter Vergleich», the picker the page draws where
 * it lists more than one.
 */
export async function expectComparisonOf(
  page: Page,
  job: { report?: { comparison_key?: unknown } },
  witnessed: boolean,
): Promise<string> {
  const key = String(job.report?.comparison_key);
  expect(key, "the import reports no comparison").toMatch(/^[0-9a-f]{64}$/);
  const comparison = page.getByTestId("comparison");
  if (!witnessed) {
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
