import { expect, type Locator, type Page } from "@playwright/test";

import type { AgentRunResponse } from "@/lib/analyst";

/**
 * The gate a demo answer has to pass (Z2 of the review of 352d7ce), shared by the LIVE gate
 * (e2e-live/demo-gate.live.spec.ts) and its offline replay (e2e/demo-gate.spec.ts). Over one run
 * the console shows in the stored comparison's drawer it holds:
 *
 * - the outcome is «answer» and the gate released at least one statement;
 * - the statements the console renders are exactly the ones the gate released in the run's record,
 *   each with the words the record holds for it, and the API sent exactly these;
 * - every amendment anchor and every commentary citation of a rendered statement is verified on
 *   its own: the document is served under its SHA-256, its page opens in the viewer, the page view
 *   the viewer asked for marks the place at the occurrence the brief counted (or, for a passage,
 *   its text) with no not-found warning, the words the viewer asked for are the place's own (an
 *   anchor's words; a passage's text), and a cited passage is the record's own: the same document
 *   and page, and the words the viewer asked for stand in the record's passage.
 *
 * The record is the API's own (the run record it wrote, or the fixture's copy of one); the page
 * views and the words they were asked for are read where the browser sent and received them.
 */

export type GateRecord = {
  /** a released statement carries its words as the model's answer in the record holds them */
  statements: { where: string; index: number; released: boolean; text?: string }[];
  passages: { passage_id: string; edition: string; page: number; document_sha256: string | null; text: string }[];
};

/** One place a released statement opens, as the gate verified it. */
export type Verified = {
  statement: string;
  kind: "amendment" | "commentary";
  passage_id: string | null;
  sha256: string;
  page: number;
  mode: string;
  occurrence: number | null;
  served: boolean;
  found: boolean;
  boxes: number;
  in_passage: boolean | null;
};

const plain = (text: string) => text.replace(/\s+/g, " ").trim();

/** The released statements' indexes in the record, in order. */
export function releasedOf(record: GateRecord): number[] {
  return record.statements
    .filter((s) => s.where === "claims" && s.released)
    .map((s) => s.index)
    .sort((a, b) => a - b);
}

async function served(page: Page, sha: string, known: Map<string, boolean>): Promise<boolean> {
  if (!known.has(sha)) {
    const response = await page.request.get("/api/analyst/sources/" + sha);
    known.set(sha, response.status() === 200 && response.headers()["x-content-sha256"] === sha);
  }
  return known.get(sha) ?? false;
}

/** Opens one place through its button and reads what the viewer was given and shows. */
async function opened(
  page: Page,
  button: Locator,
  place: { sha: string; page: number; mode: string; occurrence: number | null },
): Promise<{ found: boolean; boxes: number; find: string[] }> {
  const path = `/api/analyst/sources/${place.sha}/pages/${place.page}`;
  const viewed = page.waitForResponse((r) => new URL(r.url()).pathname === path);
  await button.click();
  const response = await viewed;
  expect(response.status(), path).toBe(200);
  const asked = new URL(response.url()).searchParams;
  expect(asked.get("mode"), path).toBe(place.mode);
  expect(asked.get("occurrence"), path + ": the occurrence asked for").toBe(place.occurrence === null ? null : String(place.occurrence));
  const view = await response.json();
  expect(view, path).toMatchObject({ sha256: place.sha, page: place.page, found: true });
  expect(view.boxes.length, path + ": marked boxes").toBeGreaterThan(0);
  const viewer = page.getByTestId("viewer");
  await expect(viewer.getByTestId("viewer-page")).toHaveText(new RegExp(`^Seite ${place.page} von \\d+$`));
  await expect(viewer.getByTestId("viewer-mark").first()).toBeVisible();
  await expect(viewer.getByTestId("viewer-not-found")).toHaveCount(0);
  await viewer.getByRole("button", { name: "Schliessen" }).click();
  await expect(viewer).toHaveCount(0);
  return { found: view.found, boxes: view.boxes.length, find: asked.getAll("find") };
}

/** The gate over the run the drawer shows (`run`), the API's answer (`body`) and its record. */
export async function checkGate(page: Page, run: Locator, body: AgentRunResponse, record: GateRecord): Promise<Verified[]> {
  expect(body.outcome, body.detail ?? "").toBe("answer");
  const released = releasedOf(record);
  expect(released.length, "the gate released no statement").toBeGreaterThan(0);
  expect((body.answer?.claims ?? []).map((c) => c.index).sort((a, b) => a - b), "the API sent another set").toEqual(released);
  const rendered = await run.getByTestId("agent-claim").evaluateAll((items) => items.map((li) => Number(li.getAttribute("value")) - 1));
  expect(rendered.sort((a, b) => a - b), "the console rendered another set").toEqual(released);
  await expect(run.getByTestId("agent-without-place")).toHaveCount(0);
  // each released statement is shown with its own words: those the record holds for its index
  const words = new Map(record.statements.filter((s) => s.where === "claims" && s.released).map((s) => [s.index, s.text]));
  for (const claim of body.answer?.claims ?? []) {
    const own = words.get(claim.index);
    expect(own, `${claim.name}: the record holds no words for it`).toBeTruthy();
    expect(plain(claim.text), `${claim.name}: the API sent another text`).toBe(plain(own ?? ""));
    const shown = await run.locator(`[data-testid="agent-claim"][value="${claim.index + 1}"]`).getByTestId("agent-claim-text").innerText();
    expect(plain(shown), `${claim.name}: the console shows another text`).toBe(plain(own ?? ""));
  }

  const sent = new Map(body.passages.map((p) => [p.passage_id, p]));
  const recorded = new Map(record.passages.map((p) => [p.passage_id, p]));
  const documents = new Map<string, boolean>();
  const verified: Verified[] = [];
  for (const claim of body.answer?.claims ?? []) {
    const item = run.locator(`[data-testid="agent-claim"][value="${claim.index + 1}"]`);
    const amendments = item.getByTestId("agent-amendment");
    await expect(amendments).toHaveCount(claim.anchors.length);
    for (const [k, anchor] of claim.anchors.entries()) {
      const occurrence = anchor.mode === "text" ? (anchor.occurrence ?? null) : null;
      expect(anchor.page, `${claim.name}: the amendment anchor names no page`).not.toBeNull();
      const place = { sha: anchor.document_sha256, page: anchor.page ?? 0, mode: anchor.mode, occurrence };
      const ok = await served(page, place.sha, documents);
      expect(ok, `${claim.name}: the amendment ${place.sha.slice(0, 12)} is not served`).toBe(true);
      const { find, ...view } = await opened(page, amendments.nth(k), place);
      expect(find, `${claim.name}: the viewer asked for other words than the anchor's`).toEqual(anchor.find);
      verified.push({ statement: claim.name, kind: "amendment", passage_id: null, sha256: place.sha, page: place.page, mode: place.mode, occurrence, served: ok, ...view, in_passage: null });
    }
    const citations = item.getByTestId("agent-citation");
    await expect(citations).toHaveCount(claim.citations.length);
    for (const [k, pid] of claim.citations.entries()) {
      await expect(citations.nth(k)).toHaveAttribute("title", pid);
      const shown = sent.get(pid);
      const own = recorded.get(pid);
      expect(shown, `${claim.name}: ${pid} was not sent`).toBeTruthy();
      expect(own, `${claim.name}: ${pid} is not in the run's record`).toBeTruthy();
      if (!shown || !own) continue;
      expect([shown.document_sha256, shown.page], `${claim.name}: ${pid}`).toEqual([own.document_sha256, own.page]);
      const sha = own.document_sha256 ?? "";
      const ok = await served(page, sha, documents);
      expect(ok, `${claim.name}: ${pid} names ${sha.slice(0, 12)}, which is not served`).toBe(true);
      const { find, ...view } = await opened(page, citations.nth(k), { sha, page: own.page, mode: "text", occurrence: null });
      // the words the viewer asked the page for: the cited passage's, and they stand in the record's
      expect(find.map(plain), `${claim.name}: the viewer asked for other words than ${pid}'s`).toEqual([plain(shown.text)]);
      const inPassage = find.length > 0 && find.every((words) => plain(own.text).includes(plain(words)));
      expect(inPassage, `${claim.name}: the text the viewer looks for is not the record's passage ${pid}`).toBe(true);
      verified.push({ statement: claim.name, kind: "commentary", passage_id: pid, sha256: sha, page: own.page, mode: "text", occurrence: null, served: ok, ...view, in_passage: inPassage });
    }
  }
  return verified;
}

/** Opens the stored comparison's drawer of `codes[0]` and, for a pair, asks with `codes[1]`. */
export async function openPair(page: Page, codes: string[]): Promise<void> {
  const comparison = page.getByTestId("comparison");
  await comparison.getByLabel("Position suchen").fill(codes[0]);
  await comparison.getByTestId("row-" + codes[0]).click();
  await expect(page.getByTestId("brief")).toBeVisible({ timeout: 60_000 });
  if (codes.length > 1) {
    await page.getByTestId("ask-with-input").fill(codes[1]);
    await expect(page.getByTestId("ask-with-loaded")).toContainText(codes[1], { timeout: 60_000 });
  }
}

/** The SHA-256 the manifest pins for the amendment of 1 July 2026 (data/manifests/bag-al.json). */
export const AMENDMENT_SHA256 = "ea19b151280ec1e64c167491b6f331d3c05258729ac320bd4f768062113f8441";

/**
 * The official line of `code` comes first in the answer, names the edition's date and opens the
 * amendment at `pageNumber`, where the page view the viewer received marks the position.
 */
export async function checkOfficial(page: Page, run: Locator, code: string, pageNumber: number): Promise<Verified> {
  await expect(run.locator(":scope > *").first()).toHaveAttribute("data-testid", "agent-official");
  const line = run.getByTestId("official-line-" + code);
  await expect(line).toContainText("gültig ab 1. Juli 2026");
  const known = new Map<string, boolean>();
  const ok = await served(page, AMENDMENT_SHA256, known);
  expect(ok, "the amendment is not served").toBe(true);
  const path = `/api/analyst/sources/${AMENDMENT_SHA256}/pages/${pageNumber}`;
  const viewed = page.waitForResponse((r) => new URL(r.url()).pathname === path);
  await line.getByRole("button").click();
  const response = await viewed;
  expect(response.status(), path).toBe(200);
  const mode = new URL(response.url()).searchParams.get("mode") ?? "none";
  const find = new URL(response.url()).searchParams.getAll("find");
  expect(find[0], `the official line of ${code} looks for another position`).toBe(code);
  const view = await response.json();
  expect(view, path).toMatchObject({ sha256: AMENDMENT_SHA256, page: pageNumber, found: true });
  expect(view.boxes.length, path + ": marked boxes").toBeGreaterThan(0);
  const viewer = page.getByTestId("viewer");
  await expect(viewer.getByTestId("viewer-page")).toHaveText(new RegExp(`^Seite ${pageNumber} von \\d+$`));
  await expect(viewer.getByTestId("viewer-mark").first()).toBeVisible();
  await expect(viewer.getByTestId("viewer-not-found")).toHaveCount(0);
  await viewer.getByRole("button", { name: "Schliessen" }).click();
  await expect(viewer).toHaveCount(0);
  return { statement: "official line " + code, kind: "amendment", passage_id: null, sha256: AMENDMENT_SHA256, page: pageNumber, mode, occurrence: null, served: ok, found: view.found, boxes: view.boxes.length, in_passage: null };
}
