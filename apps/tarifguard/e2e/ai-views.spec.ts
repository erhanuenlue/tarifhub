import { expect, type Page, test } from "@playwright/test";

import { controlsWithoutName } from "../tests/page-checks";
import { approvals, faults, imported, live, NAVY, openPage, runTo, runToEnd, step, style } from "./ai-live";

/**
 * /change-analyst at every width, for all six questions, by keyboard and with reduced motion: nothing is cut, nothing overlaps, and at
 * 1280 x 720 nothing scrolls but the answer to 4700.00: all four reasons remain, with the point about this position first. The views
 * «Vorbereitung» and «Messung» show committed data and ask the API for no measurement.
 */
const QUESTIONS = ["pair-a", "pair-b", "4700.00", "1368.00", "1012.00", "1745.00"];
const SIZES = [[1280, 720], [1024, 768], [768, 1024], [390, 844]] as const;
const PREPARATION = ["dokument", "stellen", "vektoren", "index"];
const MEASUREMENT = ["suche", "agent", "entwurf", "pruefung", "antwort", "finetuning"];

async function choose(page: Page, at: number) {
  await page.getByTestId("chooser").click();
  await page.getByRole("option").nth(at).click();
  await expect(page.getByTestId("chooser-list")).toHaveCount(0);
}

test.beforeEach(async () => {
  await imported();
  await approvals("real");
});
test.afterEach(async () => {
  await live(null);
  await approvals(null);
});

for (const [width, height] of SIZES) {
  test(`${width} x ${height}: every step of all six questions stands whole`, async ({ page }) => {
    test.setTimeout(120_000);
    await page.setViewportSize({ width, height });
    await live("v02", { step_ms: 40 });
    await openPage(page);
    expect(await faults(page), "before").toEqual([]);
    for (const [i, id] of QUESTIONS.entries()) {
      if (i) await choose(page, i);
      expect(await faults(page), id + " chosen").toEqual([]);
      await page.getByTestId("ask").click();
      await expect(page.getByTestId("picture")).toHaveAttribute("data-form", width >= 1000 ? "lines" : "stacked", { timeout: 15_000 });
      await expect(page.getByTestId("tile-note-pruefung")).toHaveText("12 von 15", { timeout: 15_000 });
      for (const step of ["suche", "agent", "entwurf", "pruefung", "antwort"]) {
        await page.getByTestId("tile-" + step).click();
        await page.waitForTimeout(320);
        expect(await faults(page), `${id} ${step}`).toEqual([]);
        const size = await page.evaluate(() => [document.documentElement.scrollWidth, document.documentElement.scrollHeight]);
        expect(size[0], `${id} ${step}`).toBeLessThanOrEqual(width);
        if (width === 1280 && !(id === "4700.00" && step === "antwort")) expect(size[1], `${id} ${step}`).toBeLessThanOrEqual(height);
      }
      await expect(page.getByTestId("answer-headline")).toBeVisible();
      expect(await page.getByTestId("answer-headline").evaluate((e) => e.getBoundingClientRect().height / parseFloat(getComputedStyle(e).lineHeight)), id).toBeLessThanOrEqual(width >= 1000 ? 2.05 : 9);
    }
    expect(await page.evaluate(controlsWithoutName)).toEqual([]);
  });

  test(`${width} x ${height}: every step of «Vorbereitung» and «Messung» stands whole`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    const asked: string[] = [];
    page.on("request", (r) => r.url().includes("/api/") && asked.push(new URL(r.url()).pathname));
    for (const [view, steps] of [["vorbereitung", PREPARATION], ["messung", MEASUREMENT]] as const) {
      await page.goto("/change-analyst?ansicht=" + view);
      for (const id of steps) {
        await page.getByTestId("tile-" + id).last().click();
        await expect(page.getByTestId(view === "messung" ? "measurement" : "preparation")).toHaveAttribute("data-step", id);
        await expect(page).toHaveURL(new RegExp(`ansicht=${view}&teil=${id}$`));
        await page.waitForTimeout(view === "messung" ? 650 : 150);
        expect(await faults(page), id).toEqual([]);
        const size = await page.evaluate(() => [document.documentElement.scrollWidth, document.documentElement.scrollHeight]);
        expect(size[0], id).toBeLessThanOrEqual(width);
        if (width === 1280) expect(size[1], id).toBeLessThanOrEqual(id === "finetuning" ? height : height + 60); // include the mock notice for Finetuning
      }
    }
    expect(Array.from(new Set(asked)).sort()).toEqual(["/api/analyst/comparisons", "/api/analyst/health"]);
  });
}

test("a larger window shows the same page larger, never beyond 1.3", async ({ page }) => {
  await live("v02");
  for (const [width, height, zoom] of [[1920, 1080, 1.3], [1408, 792, 1.1], [1920, 720, 1]] as const) {
    await page.setViewportSize({ width, height });
    await openPage(page);
    const found = await page.evaluate(() => Number(getComputedStyle(document.querySelector("[data-testid=ai-page] > div")!).zoom));
    expect(found).toBeCloseTo(zoom, 2);
    expect(await page.evaluate(() => document.documentElement.scrollHeight)).toBeLessThanOrEqual(height);
  }
});

test("«Vorbereitung» shows the real index, and «Messung» the committed numbers with their limits and records", async ({ page }) => {
  await page.goto("/change-analyst?ansicht=vorbereitung");
  await expect(page.getByTestId("tile-stellen")).toContainText("43 Textstellen");
  await expect(page.getByTestId("preparation")).toContainText("2026-07-01/p6/s2.5/5");
  for (const picture of await page.getByTestId("preparation").getByRole("img").all()) expect(await picture.evaluate((e) => (e as HTMLImageElement).naturalWidth)).toBeGreaterThan(300);
  await page.getByTestId("tile-vektoren").click();
  const painted = await page.getByTestId("vector").evaluate((e) => new Set((e as HTMLCanvasElement).getContext("2d")!.getImageData(0, 0, 1280, 320).data).size);
  expect(painted).toBeGreaterThan(40);
  await page.getByTestId("new-edition").click();
  await expect(page).toHaveURL(/\/vergleichsarm$/);

  await page.goto("/change-analyst?ansicht=messung");
  const notes = ["73 von 76", "18 von 19", "36 von 71", "1 von 4", "3 Runden", "offen"];
  for (const [i, id] of MEASUREMENT.entries()) {
    await expect(page.getByTestId("tile-note-" + id).last()).toHaveText(notes[i]);
    await page.getByTestId("tile-" + id).last().click();
    await expect(page.getByTestId("limit").first()).toBeVisible();
    await expect(page.getByTestId("source-path")).toContainText("Nachweis: docs/evidence/");
  }
  await expect(page.getByTestId("training-run")).toHaveText(["2 → 0", "0 → 7", "1 → 10"]);
  // a row is two models, each trained on its own data, not one training before and after
  for (const pair of [1, 2, 3]) await expect(page.getByTestId("training")).toContainText(`${pair}. Paar`);
});

test("the links between the views lead to the step they speak of", async ({ page }) => {
  await openPage(page);
  await page.getByTestId("open-stored").click();
  await page.getByTestId("tile-agent").click();
  await page.getByRole("button", { name: "Wie ein Computer nach Sinn sucht" }).click();
  await expect(page.getByTestId("preparation")).toHaveAttribute("data-step", "vektoren");
  await page.goBack();
  await page.getByRole("button", { name: "Zur Messung" }).click();
  await expect(page.getByTestId("measurement")).toHaveAttribute("data-step", "agent");
  await page.goBack();
  await page.getByTestId("tile-pruefung").click();
  await page.getByTestId("to-measured").click();
  await expect(page.getByTestId("measurement")).toHaveAttribute("data-step", "entwurf");
  // the full answer, asked once by its own page
  await page.getByTestId("tab-frage").click();
  await page.getByTestId("tile-antwort").click();
  await page.getByTestId("whole-answer").click();
  await expect(page).toHaveURL(/\/alle-aenderungen\?frage=pair-a$/);
  await expect(page.getByTestId("evidence-answer")).toBeVisible();
});

test("everything works by keyboard with a visible focus", async ({ page }) => {
  await openPage(page);
  await page.getByTestId("tab-frage").focus();
  await page.keyboard.press("ArrowRight");
  await expect(page.getByTestId("tab-messung")).toBeFocused();
  await expect(page.getByTestId("tab-messung")).toHaveAttribute("aria-selected", "true");
  await page.keyboard.press("Home");
  await expect(page.getByTestId("tab-vorbereitung")).toBeFocused();
  await page.keyboard.press("ArrowRight");
  await expect(page.getByTestId("ai-page")).toHaveAttribute("data-view", "frage");

  await page.keyboard.press("Tab");
  await expect(page.getByTestId("chooser")).toBeFocused();
  expect((await style(page.getByTestId("chooser"), "outline-style", "outline-width"))["outline-width"]).toBe("3px");
  await page.keyboard.press("Enter");
  await page.keyboard.press("End");
  await expect(page.getByRole("option").nth(5)).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(page.getByTestId("chooser")).toBeFocused();
  await page.keyboard.press("ArrowDown");
  await page.keyboard.press("ArrowDown");
  await page.keyboard.press("Enter");
  await expect(page.getByTestId("question-about")).toHaveText("ABO/RH1 (D)-Antigen, Kontrolle 1012.00 und Verträglichkeitsprobe nach Type and Screen 1745.00, 1. Juli 2026");
  await page.keyboard.press("ArrowDown");
  await page.keyboard.press("Home");
  await page.keyboard.press("Enter");

  await page.getByTestId("open-stored").focus();
  await page.keyboard.press("Enter");
  await expect(page.getByTestId("line")).toHaveCount(15);
  await page.getByTestId("tile-pruefung").focus();
  await page.keyboard.press("Enter");
  // the focus on a number lights its lines and leaves the column as it is; Enter opens the statement
  const chosen = page.locator('[data-testid=statement][data-number="13"]');
  await expect(chosen).toHaveAttribute("aria-pressed", "true");
  await page.locator('[data-testid=statement][data-number="4"]').focus();
  await page.keyboard.press("Tab");
  await expect(page.locator('[data-testid=statement][data-number="5"]')).toBeFocused();
  await expect(page.locator('[data-testid=line][data-lit=true]')).toHaveCount(2);
  await expect(page.getByTestId("statement-detail")).toContainText("Aussage 13");
  await page.keyboard.press("Enter");
  await expect(page.getByTestId("statement-detail")).toContainText("Aussage 5: bestanden");

  await page.getByTestId("open-trace").focus();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("button", { name: "Schliessen" })).toBeFocused();
  for (let i = 0; i < 4; i++) await page.keyboard.press("Tab");
  expect(await page.evaluate(() => !!document.activeElement?.closest("[data-testid=side-panel]"))).toBe(true);
  await page.keyboard.press("Escape");
  await expect(page.getByTestId("open-trace")).toBeFocused();
});

test("who answers never covers the arrow of the question list, whatever is set up", async ({ page }) => {
  const setUps = [null, { route: "claude" }, { route: "local" }, { configured: false }] as const;
  for (const setUp of setUps) {
    await live(setUp && "v02", setUp ?? {});
    await openPage(page);
    await expect(page.getByTestId("who-answers").locator("i")).toBeVisible();
    for (const width of [1000, 1024, 1100, 1279, 1280, 1440]) {
      await page.setViewportSize({ width, height: 768 });
      const [arrow, sign] = await Promise.all([page.getByTestId("chooser").locator("svg").boundingBox(), page.getByTestId("who-answers").locator("i").boundingBox()]);
      expect(sign!.x - arrow!.x - arrow!.width, `${JSON.stringify(setUp)} at ${width}`).toBeGreaterThanOrEqual(8);
    }
  }
});

test("a long statement is shown whole: its column scrolls, also by keyboard", async ({ page }) => {
  await page.setViewportSize({ width: 1024, height: 768 });
  await openPage(page);
  await page.getByTestId("open-stored").click();
  await page.locator('[data-testid=statement][data-number="5"]').click();
  const column = page.getByTestId("column-text");
  const whole = await column.evaluate((e) => [e.scrollHeight, e.clientHeight]);
  if (whole[0] > whole[1]) {
    await expect(column).toHaveAttribute("tabindex", "0");
    await column.focus();
    await page.keyboard.press("End");
    await expect.poll(() => column.evaluate((e) => Math.round(e.scrollTop + e.clientHeight - e.scrollHeight))).toBeGreaterThanOrEqual(-1);
  }
  await expect(page.getByTestId("statement-text")).toHaveText(/jährlich rund CHF 85 Millionen eingespart werden\.$/);
});

test("pointing at a passage lights its lines and leaves the column", async ({ page }) => {
  await openPage(page);
  await page.getByTestId("open-stored").click();
  await page.getByTestId("tile-entwurf").click();
  await page.mouse.move(5, 5);
  await expect(page.locator("[data-testid=line][data-lit=true]")).toHaveCount(15);
  await page.getByTestId("passage").nth(3).hover();
  await expect(page.locator("[data-testid=line][data-lit=true]")).toHaveCount(4);
  await expect(page.getByTestId("given-list")).toBeVisible();
  await page.getByTestId("search-words").hover();
  await expect(page.locator("[data-testid=line][data-lit=true]")).toHaveCount(6);
  await page.getByTestId("passage").nth(3).click();
  await expect(page.getByTestId("passage-cited")).toHaveText("Die Aussagen 1, 2, 13 und 14 haben diese Stelle als Beleg.");
  await page.getByTestId("open-original").click();
  await expect(page.getByTestId("viewer")).toBeVisible();
});

test.describe("with reduced motion", () => {
  test.use({ contextOptions: { reducedMotion: "reduce" } });
  test("nothing moves and nothing is missing", async ({ page }) => {
    await live("v02");
    await openPage(page);
    await page.getByTestId("ask").click();
    const moving = () => page.evaluate(() => document.getAnimations().filter((a) => a.playState === "running").length);
    await runTo(page, "start");
    expect(await moving()).toBe(0);
    await step();
    await runTo(page, "reply");
    expect(await moving()).toBe(0);
    await expect(page.getByTestId("statement")).toHaveCount(15);
    await runToEnd(page);
    expect(await moving()).toBe(0);
    await expect(page.getByTestId("line")).toHaveCount(15);
    expect((await style(page.getByTestId("line").first(), "stroke-dasharray"))["stroke-dasharray"]).toBe("none");
  });
});

test("the page is marked as German, carries the logo once, and its valid answer is the navy tile", async ({ page }) => {
  await openPage(page);
  await expect(page.getByTestId("ai-page")).toHaveAttribute("lang", "de");
  await expect(page.getByRole("img", { name: "tarifhub" })).toHaveCount(1);
  await expect(page.getByRole("navigation", { name: "Weitere Seiten" }).getByRole("link")).toHaveText(["Frühere Läufe", "Alle 174 Änderungen", "Übernommene Basis"]);
  await expect(page.getByRole("link", { name: "Search" })).toHaveCount(0); // no navigation bar here
  await page.getByTestId("ask").click();
  await expect(page.getByTestId("tile-antwort")).toHaveCSS("background-color", NAVY);
  await page.goto("/change-analyst/alle-aenderungen");
  await expect(page.getByRole("link", { name: "Search" })).toBeVisible();
});
