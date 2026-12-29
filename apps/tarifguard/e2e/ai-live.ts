import { expect, type Locator, type Page } from "@playwright/test";

import { PORT as MOCK } from "./ai-mock";

/** Helpers of the browser tests of /change-analyst: the mock's switch, and what must hold of the page at any moment. */
const mock = (path: string) => `http://127.0.0.1:${MOCK}/api/v1/mock/${path}`;

async function put(path: string, body: unknown) {
  const res = await fetch(mock(path), { method: "PUT", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  expect(res.ok, path).toBe(true);
  return res.status === 204 ? null : res.json();
}

/** The mock answers as a configured API whose next run is this script (tests/mock-live.mjs), moved on by hand (stepMs 0) or by itself. */
export const live = (run: string | null, more: { step_ms?: number; route?: "claude" | "local"; configured?: boolean } = {}) => put("live-run", { run, step_ms: 0, ...more });
/** The run's next step, once the page has asked; the page has seen it when it asked again. */
export async function step(): Promise<{ step: string; left: number }> {
  for (let i = 0; i < 100; i++) {
    const told = (await put("live-step", {})) as { step: string | null; left: number };
    if (told.step !== null) return { ...told, step: told.step };
    await new Promise((done) => setTimeout(done, 50));
  }
  throw new Error("the page asked for no run");
}
export const approvals = (variant: string | null) => put("evidence-case", { variant });

/** One import has run in the mock, so that there is a comparison to ask about. */
export async function imported() {
  const base = `http://127.0.0.1:${MOCK}/api/v1/`;
  if ((await (await fetch(base + "comparisons")).json()).length) return;
  await fetch(base + "imports", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ edition: "2026-07-01" }) });
  for (let i = 0; i < 3; i++) await fetch(base + "imports/latest");
}

export async function openPage(page: Page, query = "") {
  await page.goto("/change-analyst" + query);
  await expect(page.getByTestId("ask")).toBeEnabled();
}

/** Asks and moves the scripted run on until this step has been told `times` times; the page has shown it. */
export async function runTo(page: Page, name: string, times = 1): Promise<void> {
  for (let i = 0; i < 40; i++) {
    const told = await step();
    if (told.step === name && --times === 0) {
      await page.waitForTimeout(700); // the page asks twice a second
      return;
    }
  }
  throw new Error("the scripted run has no step " + name);
}

export async function runToEnd(page: Page) {
  while ((await step()).left > 0);
  await expect(page.getByTestId("ask")).toHaveText("Fragen");
}

export interface Drawn {
  passage: string;
  statement: number;
}
export const lines = (page: Page): Promise<Drawn[]> =>
  page.getByTestId("line").evaluateAll((all) => all.map((e) => ({ passage: e.getAttribute("data-passage")!, statement: Number(e.getAttribute("data-statement")) })));
export const sorted = (all: Drawn[]) => all.map((l) => l.statement + " " + l.passage).sort();

/** What stands outside its place on the page: past the window, over another text of the stage, or cut within itself. */
export async function faults(page: Page): Promise<string[]> {
  return page.evaluate(() => {
    const out: string[] = [];
    const root = document.documentElement;
    if (root.scrollWidth > root.clientWidth) out.push(`page ${root.scrollWidth} px wide in ${root.clientWidth}`);
    const seen = (e: Element) => {
      const r = e.getBoundingClientRect();
      return r.width > 0 && r.height > 0 && getComputedStyle(e).visibility !== "hidden" && !e.closest(".sr-only,[hidden],[aria-hidden=true]");
    };
    const LINES = "[data-testid=passage],[data-testid=search-words]";
    const name = (e: Element) => (e.getAttribute("data-testid") ?? e.tagName.toLowerCase()) + " «" + (e.textContent ?? "").trim().slice(0, 40) + "»";
    // texts that must stay whole: what ends in "…" on purpose is a passage's opening line or a second search on one line
    const texts = Array.from(document.querySelectorAll("[data-testid=ai-page] :is(h1,h2,h3,h4,p,dt,dd,td,th,button,a,li,span)")).filter(
      (e) => seen(e) && Array.from(e.childNodes).some((n) => n.nodeType === 3 && n.textContent!.trim()) && !e.closest(LINES),
    );
    const column = document.querySelector("[data-testid=column-text]")?.getBoundingClientRect();
    const boxes = texts.map((e) => {
      const range = document.createRange();
      range.selectNodeContents(e);
      return { e, rects: Array.from(range.getClientRects()).filter((r) => r.width > 1 && r.height > 1) };
    });
    // a passage's line and the box count as they are drawn, cut lines included
    const drawn = Array.from(document.querySelectorAll(LINES)).filter(seen);
    boxes.push(...drawn.map((e) => ({ e, rects: [e.getBoundingClientRect()] })));
    for (const { e, rects } of boxes) {
      const inColumn = e.closest("[data-testid=column-text]");
      for (const r of rects) {
        if (r.right > root.clientWidth + 1 || r.left < -1) out.push("past the window: " + name(e));
        if (inColumn && column && r.right > column.right + 1) out.push("past the column: " + name(e));
      }
      if (!drawn.includes(e) && e.scrollWidth > e.clientWidth + 1 && getComputedStyle(e).overflowX !== "visible") out.push("cut: " + name(e));
    }
    const inside = (a: DOMRect, r: DOMRect) => Math.min(a.right, r.right) - Math.max(a.left, r.left) > 1.5 && Math.min(a.bottom, r.bottom) - Math.max(a.top, r.top) > 3;
    for (let i = 0; i < boxes.length; i++)
      for (let k = i + 1; k < boxes.length; k++) {
        const [a, b] = [boxes[i], boxes[k]];
        if (a.e.contains(b.e) || b.e.contains(a.e)) continue;
        // what scrolls out of the column is hidden by it
        const shown = (x: typeof a) => (x.e.closest("[data-testid=column-text]") && column ? x.rects.filter((r) => r.bottom <= column.bottom + 1 && r.top >= column.top - 4) : x.rects);
        if (shown(a).some((r) => shown(b).some((q) => inside(r, q)))) out.push("over each other: " + name(a.e) + " and " + name(b.e));
      }
    return Array.from(new Set(out)).slice(0, 8);
  });
}

export const style = (at: Locator, ...names: string[]) =>
  at.evaluate((e, wanted) => Object.fromEntries(wanted.map((n) => [n, getComputedStyle(e).getPropertyValue(n)])), names);
export const NAVY = "rgb(12, 74, 110)";
export const SLATE = "rgb(71, 85, 105)";
