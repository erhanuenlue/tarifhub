import { expect, type Page, test } from "@playwright/test";

import v02 from "../tests/fixtures/stored-runs/V02.json";
import { approvals, faults, imported, lines, live, NAVY, openPage, runTo, runToEnd, SLATE, sorted, step, style } from "./ai-live";

/**
 * /change-analyst, the view «Frage», with runs the mock plays as a configured API (tests/mock-live.mjs): the stage follows the
 * server and stays where the reader put it, nothing of a statement is on the page before the whole gate is through, and at the
 * end the picture shows exactly the citations of the response.
 */
const RUN = v02.served.run;
const WORDING = RUN.answer.claims.map((c) => c.text);
const stage = (page: Page) => page.getByTestId("stage");
const note = (page: Page, id: string) => page.getByTestId("tile-note-" + id);
/** Where a draft or a statement of a model stands, the page says once how it can be wrong and which answer is valid. */
const AMOUNTS =
  "Ein Sprachmodell kann einen Betrag der falschen Position zuordnen oder einen Vorschlag als Entscheid darstellen. Gültig ist die Antwort, die Code baut.";
const amounts = (page: Page) => page.getByTestId("amount-note").allTextContents();
/** At «Prüfung» code says how many of the approved reasons no shown statement rests on; it never says that none is missing. */
const missing = (page: Page) => page.getByTestId("missing-reasons").allTextContents();

/** Every window of a statement's wording that is no wording of the BAG, looked for in the page with its attributes. */
const OFFICIAL = RUN.passages.map((p) => p.text).join(" ").replace(/\s+/g, " ");
async function expectNothingOfADraft(page: Page) {
  const html = (await page.content()).replace(/&amp;/g, "&").replace(/\s+/g, " ");
  for (const text of WORDING)
    for (let i = 0; i + 24 <= text.length; i += 6) {
      const part = text.slice(i, i + 24);
      if (!OFFICIAL.includes(part)) expect(html, part).not.toContain(part);
    }
  expect(html).not.toMatch(/line-through|data-state="(withheld|released)"|zurückgehalten|Aussage \d+(,|:) bestanden/);
  await expect(page.getByTestId("line")).toHaveCount(0);
}

/** The lines are the citations of the response, and every number says in words what its lines show. */
async function expectTheCitations(page: Page, claims: { index: number; citations: string[] }[], passages: { passage_id: string; page: number }[], statements: number) {
  expect(sorted(await lines(page))).toEqual(sorted(claims.flatMap((c) => c.citations.map((id) => ({ passage: id, statement: c.index + 1 })))));
  await expect(page.getByTestId("statement")).toHaveCount(statements);
  const pageOf = new Map(passages.map((p) => [p.passage_id, p.page]));
  for (let n = 1; n <= statements; n++) {
    const claim = claims.find((c) => c.index === n - 1);
    const places = claim?.citations.map((id) => "Seite " + pageOf.get(id)) ?? [];
    const said = places.length ? (places.length > 1 ? places.slice(0, -1).join(", ") + " und " + places.at(-1) : places[0]) : "im Änderungsdokument";
    await expect(page.locator(`[data-testid=statement][data-number="${n}"]`)).toHaveAttribute("aria-label", claim ? `Aussage ${n}, bestanden, Beleg ${said}` : `Aussage ${n}, zurückgehalten`);
  }
}

test.beforeEach(async () => {
  await imported();
  await approvals("real");
});
test.afterEach(async () => {
  await live(null);
  await approvals(null);
});

test("one click: the steps run, the picture grows with them, and the check opens at the end", async ({ page }) => {
  const asked: string[] = [];
  page.on("request", (r) => r.method() === "POST" && asked.push(new URL(r.url()).pathname));
  await live("v02");
  await openPage(page);
  await expect(page.getByTestId("mock-notice")).toHaveCount(0);
  await expect(page.getByTestId("who-answers")).toHaveText("Claude, in der Cloud");
  await expect(page.getByTestId("stage-idle")).toBeVisible();
  await page.getByTestId("ask").click();

  await expect(note(page, "suche")).toHaveText("sucht …");
  await expect(page.getByTestId("tile-suche")).toHaveAttribute("data-state", "running");
  await expect(note(page, "antwort")).toHaveText("freigegeben"); // the answer of code is there at once
  await expect(page.getByTestId("tile-antwort")).toBeEnabled();
  await expect(page.getByTestId("tile-pruefung")).toBeDisabled();
  await expect(page.getByTestId("footer")).toHaveText("LIVEJede Bewegung folgt einer Meldung des Servers.");
  expect(asked.sort()).toEqual(["/api/analyst/agent-runs", "/api/analyst/evidence-answers"]);

  await runTo(page, "call");
  await expect(stage(page)).toHaveAttribute("data-stage", "agent");
  await expect(page.getByTestId("headline")).toHaveText("Das Modell liest und entscheidet");
  await expect(page.getByTestId("lead")).toHaveText("Claude Opus 5.5 in der Cloud. Genügen die fünf Stellen, schreibt es. Fehlt etwas, sucht es weiter.");
  await expect(note(page, "suche")).toHaveText("5 Stellen");
  await expect(note(page, "agent")).toHaveText("liest …");
  await expect(note(page, "entwurf")).toHaveText("wartet");
  await expect(page.getByTestId("passage")).toHaveCount(5);
  await expect(page.getByTestId("statement")).toHaveCount(0);
  await expectNothingOfADraft(page);
  // a passage can be read while the run goes on
  await page.getByTestId("passage").nth(3).click();
  await expect(page.getByTestId("passage-detail")).toContainText("Seite 6, Abschnitt 2.5");
  await expect(page.getByTestId("passage-why")).toHaveText("nennt beide Positionen");
  await expect(page.getByTestId("passage-cited")).toHaveCount(0);
  await page.getByTestId("passage").nth(3).click();
  await expect(page.getByTestId("passage-detail")).toHaveCount(0);

  await runTo(page, "call");
  await expect(stage(page)).toHaveAttribute("data-stage", "agent");
  await expect(page.getByTestId("headline")).toHaveText("Das reicht dem Modell nicht, es sucht selbst weiter");
  await expect(page.getByTestId("lead")).toHaveText(/^Claude Opus 5\.5 in der Cloud, \d+ Sekunden?\. Code findet mit diesen Wörtern fünf neue Stellen\.$/);
  await expect(note(page, "agent")).toHaveText("sucht weiter");
  await expect(note(page, "entwurf")).toHaveText("schreibt …");
  await expect(page.getByTestId("search-words")).toContainText("(KI-Text)");
  await expect(page.getByTestId("passage")).toHaveCount(10);
  await expectNothingOfADraft(page);

  await runTo(page, "reply", 2);
  await expect(stage(page)).toHaveAttribute("data-stage", "pruefung");
  await expect(page.getByTestId("headline")).toHaveText("15 Aussagen sind geschrieben, jetzt werden sie nachgelesen");
  await expect(page.getByTestId("lead")).toHaveText("Code und zwei Prüfmodelle in der Cloud");
  await expect(page.getByTestId("replies")).toHaveText("2 Antworten der Prüfmodelle sind da");
  await expect(note(page, "pruefung")).toHaveText("liest nach …");
  await expect(page.getByTestId("statement")).toHaveCount(15);
  for (const number of await page.getByTestId("statement").all()) {
    await expect(number).toBeDisabled();
    await expect(number).toHaveAttribute("aria-label", /^Aussage \d+, noch nicht geprüft$/);
  }
  await expectNothingOfADraft(page);

  await runToEnd(page);
  await expect(stage(page)).toHaveAttribute("data-stage", "pruefung");
  await expect(page.getByTestId("headline")).toHaveText("Zwölf Aussagen bestehen, drei werden nicht gezeigt");
  await expect(note(page, "pruefung")).toHaveText("12 von 15");
  await expectTheCitations(page, RUN.answer.claims, RUN.passages, 15);
  await expect(page.getByTestId("statement-detail")).toContainText("Aussage 13: bestanden");
  await expect(page.getByTestId("statement-text")).toHaveText(WORDING[9]);
  const line = page.getByTestId("statement-link");
  await expect(line).toHaveText("Zur Quelle, nicht zur Aussage: Abschnitt 2.5 (S. 6) nennt 4700.00 und 1368.00 an der zitierten Stelle.");
  await page.getByTestId("statement").nth(4).click(); // two sections: the service's two lines, what they speak of said once
  await expect(line).toHaveText("Zur Quelle, nicht zur Aussage: Abschnitt 2.4 (S. 4) nennt 4700.00 an der zitierten Stelle, mit dem Namen «Auftragstaxe». Abschnitt 2.5 (S. 6) nennt 1368.00 an der zitierten Stelle.");
  await page.getByTestId("statement").nth(2).click(); // withheld
  await expect(page.getByTestId("statement-detail")).toHaveAttribute("data-state", "withheld");
  await expect(line).toHaveCount(0);
  await expect(page.getByTestId("footer")).toHaveText(/^LIVELauf von \d{2}:\d{2} Uhr, \d+\.\d Sekunden, USD 0\.76\. Trace und Kosten$/);
  await expect(page.getByTestId("announce")).toHaveText("Prüfung: 12 von 15");
});

test("a clicked step stays until the next question, through a change of view and the end of the run", async ({ page }) => {
  await live("v02");
  await openPage(page);
  await page.getByTestId("ask").click();
  await runTo(page, "start");
  await page.getByTestId("tile-suche").click();
  await runTo(page, "search");
  await expect(stage(page)).toHaveAttribute("data-stage", "suche");
  await page.getByTestId("tab-messung").click();
  await expect(page).toHaveURL(/\?ansicht=messung$/);
  await expect(page.getByTestId("ai-page")).toHaveAttribute("data-view", "messung");
  await runTo(page, "checking");
  await page.goBack();
  await expect(page).toHaveURL(/\/change-analyst$/);
  await expect(stage(page)).toHaveAttribute("data-stage", "suche");
  await expect(note(page, "pruefung")).toHaveText("liest nach …");
  await page.getByTestId("tab-vorbereitung").click();
  await runToEnd(page);
  await page.getByTestId("tab-frage").click();
  await expect(stage(page)).toHaveAttribute("data-stage", "suche");
  await expect(note(page, "pruefung")).toHaveText("12 von 15");
  await expect(page.getByTestId("line")).toHaveCount(15);
  // the next question starts anew
  await page.getByTestId("ask").click();
  await expect(page.getByTestId("line")).toHaveCount(0);
  await expect(page.getByTestId("passage")).toHaveCount(0);
  await runTo(page, "start");
  await expect(stage(page)).toHaveAttribute("data-stage", "agent");
});

test("a run by itself within a few seconds: every movement follows the server", async ({ page }) => {
  await live("v02", { step_ms: 350 });
  await openPage(page);
  await page.getByTestId("ask").click();
  await expect(page.getByTestId("seconds")).toHaveText("1 s");
  await expect(page.getByTestId("headline")).toHaveText("Zwölf Aussagen bestehen, drei werden nicht gezeigt", { timeout: 15_000 });
  await expect(page.locator("[data-testid=statement][aria-pressed=true]")).toHaveAttribute("data-number", "13", { timeout: 5_000 });
});

const CASES: [string, { statements: number; released: number; passages: number; agent: string; headline: string; form: string; missing?: string }][] = [
  ["twenty", { statements: 20, released: 16, passages: 10, agent: "sucht weiter", headline: "16 Aussagen bestehen, vier werden nicht gezeigt", form: "lines" }],
  ["twenty-three", { statements: 23, released: 19, passages: 10, agent: "sucht weiter", headline: "19 Aussagen bestehen, vier werden nicht gezeigt", form: "stacked" }],
  ["code-confirmed", { statements: 15, released: 12, passages: 10, agent: "sucht weiter", headline: "Zwölf Aussagen bestehen, drei werden nicht gezeigt", form: "lines" }],
  ["no-search", { statements: 15, released: 7, passages: 5, agent: "reicht aus", headline: "Sieben Aussagen bestehen, acht werden nicht gezeigt", form: "lines", missing: "Hier fehlen mindestens 5 von 7 freigegebenen Gründen." }],
  ["two-searches", { statements: 15, released: 12, passages: 10, agent: "sucht weiter", headline: "Zwölf Aussagen bestehen, drei werden nicht gezeigt", form: "lines" }],
  ["none-left", { statements: 15, released: 7, passages: 5, agent: "keine Suche frei", headline: "Sieben Aussagen bestehen, acht werden nicht gezeigt", form: "lines", missing: "Hier fehlen mindestens 5 von 7 freigegebenen Gründen." }],
  ["lost", { statements: 15, released: 12, passages: 10, agent: "sucht weiter", headline: "Zwölf Aussagen bestehen, drei werden nicht gezeigt", form: "lines" }],
  ["nothing", { statements: 4, released: 0, passages: 10, agent: "sucht weiter", headline: "Keine Aussage besteht", form: "lines", missing: "Hier fehlen alle 7 freigegebenen Gründe." }],
  ["single", { statements: 1, released: 1, passages: 10, agent: "sucht weiter", headline: "Eine Aussage besteht", form: "lines", missing: "Hier fehlen mindestens 5 von 7 freigegebenen Gründen." }],
  ["queued", { statements: 15, released: 12, passages: 10, agent: "sucht weiter", headline: "Zwölf Aussagen bestehen, drei werden nicht gezeigt", form: "lines" }],
];
for (const [name, want] of CASES) {
  test(`run «${name}»: the picture holds the response and nothing overlaps at 1280 x 720`, async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 720 });
    await live(name);
    await openPage(page);
    const response = page.waitForResponse((r) => r.url().endsWith("/api/analyst/agent-runs"));
    await page.getByTestId("ask").click();
    if (name === "queued") {
      await runTo(page, "waiting");
      await expect(note(page, "suche")).toHaveText("wartet auf früheren Lauf");
      await runTo(page, "loading");
      await expect(note(page, "suche")).toHaveText("lädt Suchmodell …");
    }
    if (name === "lost") {
      await runTo(page, "search");
      await expect(page.getByTestId("passage")).toHaveCount(6);
      await runTo(page, "again");
      await expect(page.getByTestId("passage")).toHaveCount(5);
      await expect(page.getByTestId("search-words")).toHaveCount(0);
      await expect(page.getByTestId("lead")).toHaveText("Der erste Anlauf brachte keinen Entwurf, das Modell beginnt noch einmal.");
    }
    if (name === "two-searches") {
      await runTo(page, "search");
      await step(); // the next call offers the search once more
      await page.waitForTimeout(700);
      await expect(note(page, "agent")).toHaveText("liest …");
      await expect(page.getByTestId("search-words")).toBeVisible();
    }
    if (name !== "none-left") {
      await runTo(page, "written");
      expect(await faults(page)).toEqual([]);
    }
    await runToEnd(page);
    const run = (await (await response).json()) as typeof RUN;
    await expect(page.getByTestId("headline")).toHaveText(want.headline);
    await expect(page.getByTestId("picture")).toHaveAttribute("data-form", want.form);
    await expect(page.getByTestId("passage")).toHaveCount(want.passages);
    await expect(note(page, "agent")).toHaveText(want.agent);
    await expect(note(page, "pruefung")).toHaveText(`${want.released} von ${want.statements}`);
    if (want.form === "lines") await expectTheCitations(page, run.answer.claims, run.passages, want.statements);
    else await expect(page.getByTestId("line")).toHaveCount(0);

    if (want.form === "lines") expect(await page.evaluate(() => document.documentElement.scrollHeight)).toBeLessThanOrEqual(720);
    for (const id of ["suche", "agent", "entwurf", "pruefung", "antwort"]) {
      await page.getByTestId("tile-" + id).click();
      await page.waitForTimeout(350);
      expect(await faults(page), id).toEqual([]);
      expect(await amounts(page), id).toEqual(id === "entwurf" || (id === "pruefung" && want.released) ? [AMOUNTS] : []);
      expect(await missing(page), id).toEqual(id === "pruefung" && want.missing ? [want.missing] : []);
    }
    await page.getByTestId("tile-pruefung").click();
    if (name === "nothing") await expect(page.getByTestId("statement-detail")).toHaveAttribute("data-state", "withheld");
    if (name === "code-confirmed") {
      await page.locator('[data-number="1"]').click();
      await expect(page.getByTestId("statement-sources")).toHaveText("Code hat diese Aussage am amtlichen Änderungsdokument bestätigt. Änderungsdokument, Seite 25");
      await page.getByTestId("open-amendment").click();
      await expect(page.getByTestId("viewer")).toBeVisible();
    }
    if (name === "no-search") {
      await expect(page.getByTestId("search-words")).toHaveCount(0);
      await page.getByTestId("tile-agent").click();
      await expect(page.getByTestId("headline")).toHaveText("Das Modell entscheidet: Diese Stellen reichen");
      await expect(page.getByTestId("lead")).toHaveText("Es sucht nicht weiter und schreibt den Entwurf.");
      await page.getByTestId("tile-entwurf").click();
      await expect(page.getByTestId("given-list")).toContainText("Fünf, alle von Code.");
    }
    if (name === "none-left") {
      await page.getByTestId("tile-agent").click();
      await expect(page.getByTestId("headline")).toHaveText("Für eine Suche des Modells ist keine mehr frei");
      await expect(page.getByTestId("lead")).toHaveText("Code hat schon nachgesucht, weil eine Position in keiner Stelle vorkam. Erlaubt sind zwei Suchen.");
    }
    if (name === "two-searches") {
      await page.getByTestId("tile-agent").click();
      await expect(page.getByTestId("headline")).toHaveText("Das Modell sucht zweimal mit eigenen Wörtern weiter (KI-Text)");
      await page.getByTestId("search-words").click();
      await expect(page.getByTestId("words-text")).toHaveText(run.searches.map((s) => s.arguments.query));
    }
  });
}

test("a run that ends without a draft says so in the service's words and slides over to nothing", async ({ page }) => {
  await live("fails");
  await openPage(page);
  await page.getByTestId("ask").click();
  await runToEnd(page);
  await expect(stage(page)).toHaveAttribute("data-stage", "entwurf");
  await expect(page.getByTestId("headline")).toHaveText("Keine Antwort");
  await expect(page.getByTestId("lead")).toContainText(/^Claude hat das Ausgabelimit von 32'000 Tokens/);
  expect(await faults(page)).toEqual([]);
  expect(await page.evaluate(() => document.documentElement.scrollHeight)).toBeLessThanOrEqual(720);
  await expect(note(page, "entwurf")).toHaveText("kein Entwurf");
  await expect(note(page, "pruefung")).toHaveText("nicht gelaufen");
  await expect(note(page, "antwort")).toHaveText("freigegeben");
  await expect(page.getByTestId("run-tag")).toHaveText("LIVE");
  await expect(page.getByText("GESPEICHERT")).toHaveCount(0);
  await page.getByTestId("open-stored").click();
  await expect(page.getByTestId("run-tag")).toHaveText("GESPEICHERT");
});

for (const [name, tile, why] of [
  ["uncalled", "nicht gelaufen", "Kostenbücher nicht beschreibbar: kein weiterer Modellaufruf"],
  ["silent", "kein Entscheid", "Zeitlimit erreicht"],
])
  test(`a run that ends before the model chose («${name}») claims no decision of the model`, async ({ page }) => {
    await live(name);
    await openPage(page);
    await page.getByTestId("ask").click();
    await runToEnd(page);
    await expect(note(page, "suche")).toHaveText("5 Stellen");
    await expect(note(page, "agent")).toHaveText(tile);
    await expect(note(page, "entwurf")).toHaveText("kein Entwurf");
    await expect(note(page, "pruefung")).toHaveText("nicht gelaufen");
    for (const id of ["entwurf", "agent"]) {
      await page.getByTestId("tile-" + id).click();
      await expect(page.getByTestId("headline")).toHaveText("Keine angenommene Antwort: " + why);
      await expect(page.getByTestId("lead")).toHaveText("Der Lauf ist trotzdem vollständig verbucht und aufgezeichnet. Früheren Lauf ansehen, ohne Modellaufruf");
      await expect(page.getByTestId("stage")).not.toContainText("Diese Stellen reichen");
      expect(await faults(page), id).toEqual([]);
      expect(await page.evaluate(() => document.documentElement.scrollHeight), id).toBeLessThanOrEqual(720);
    }
  });

test("a refused run names the service's title, and the answer of code is there all the same", async ({ page }) => {
  await live("refused");
  await openPage(page);
  await page.getByTestId("ask").click();
  await runToEnd(page);
  await expect(page.getByTestId("not-run")).toContainText("Claude nicht freigegeben");
  for (const id of ["suche", "agent", "entwurf", "pruefung"]) await expect(note(page, id)).toHaveText("nicht gelaufen");
  await expect(page.getByTestId("open-stored")).toBeVisible();
  await page.getByTestId("tile-antwort").click();
  await expect(page.getByTestId("answer-headline")).toHaveText("Die Erhöhung gleicht die tiefere Auftragstaxe aus");
  await expect(page.getByTestId("footer")).toHaveText("Diese Antwort baut Code bei jeder Frage neu, ohne Modellaufruf.");
});

test("without progress the tiles stand still, the seconds run, and the footer says why", async ({ page }) => {
  await live("unheard");
  await openPage(page);
  await page.getByTestId("ask").click();
  await expect(page.getByTestId("footer")).toHaveText("LIVEDer Server meldet keine Zwischenschritte.", { timeout: 8_000 });
  await expect(page.getByTestId("seconds")).toHaveText(/^[3-9] s$/);
  await expect(note(page, "suche")).toHaveText("sucht …");
  await expect(page.getByTestId("passage")).toHaveCount(0);
  await runToEnd(page);
  await expect(page.getByTestId("headline")).toHaveText("Zwölf Aussagen bestehen, drei werden nicht gezeigt");
});

test("without check models the page says so in today's words and shows what code confirmed", async ({ page }) => {
  await live("no-checks", { route: "local" });
  await openPage(page);
  await expect(page.getByTestId("who-answers")).toHaveText("Lokales Modell, auf diesem Rechner");
  const [question, who] = [await page.getByTestId("chooser").boundingBox(), await page.getByTestId("who-answers").boundingBox()];
  expect(who!.x - (question!.x + question!.width)).toBeGreaterThanOrEqual(20);
  await page.getByTestId("ask").click();
  await runTo(page, "checking");
  await expect(page.getByTestId("lead")).toHaveText("Code");
  await runToEnd(page);
  await expect(page.getByTestId("lead")).toContainText("Übernommen ist nur, was der Code am amtlichen Änderungsdokument bestätigt");
  await expect(note(page, "pruefung")).toHaveText("2 von 15");
  expect(await amounts(page)).toEqual([]); // no check model has passed anything: code confirmed what is shown
  expect(await missing(page)).toEqual(["Hier fehlen alle 7 freigegebenen Gründe."]);
  expect(await faults(page)).toEqual([]);
  expect(await page.evaluate(() => document.documentElement.scrollHeight)).toBeLessThanOrEqual(720);
  await page.getByTestId("tile-agent").click();
  await expect(page.getByTestId("lead")).toContainText("qwen3.5:9b-q4_K_M auf diesem Rechner.");
});

test("the mock without the switch: the answer from code, four steps not run, and V02 opens as stored", async ({ page }) => {
  const asked: string[] = [];
  page.on("request", (r) => asked.push(r.method() + " " + new URL(r.url()).pathname));
  await openPage(page);
  await expect(page.getByTestId("mock-notice")).toHaveText(/^Mock-Modus: .* Antworten sind aufgezeichnet oder erfunden, kein Modell läuft\.$/);
  await expect(page.getByTestId("who-answers")).toHaveText("Mock, kein Sprachmodell");
  await page.getByTestId("ask").click();
  await expect(stage(page)).toHaveAttribute("data-stage", "antwort");
  await expect(page.getByTestId("answer-headline")).toHaveText("Die Erhöhung gleicht die tiefere Auftragstaxe aus");
  for (const id of ["suche", "agent", "entwurf", "pruefung"]) await expect(note(page, id)).toHaveText("nicht gelaufen");
  await page.getByTestId("tile-agent").click();
  await expect(page.getByTestId("not-run")).toContainText("Für diese Schritte braucht es ein Sprachmodell. Hier ist keines eingerichtet.");
  await page.getByTestId("open-stored").click();
  await expect(stage(page)).toHaveAttribute("data-stage", "agent"); // the step the reader chose
  for (const id of ["suche", "agent", "entwurf", "pruefung"]) {
    await page.getByTestId("tile-" + id).click();
    await expect(page.getByTestId("footer")).toHaveText("GESPEICHERTLauf vom 20. Dezember 2026, 62.6 Sekunden, USD 0.76. Trace und Kosten");
    expect(await amounts(page), id).toEqual(id === "entwurf" || id === "pruefung" ? [AMOUNTS] : []);
    expect(await missing(page), id).toEqual([]); // each of the seven has a shown statement on its passage
  }
  await expectTheCitations(page, RUN.answer.claims, RUN.passages, 15);
  await page.getByTestId("tile-antwort").click();
  await expect(page.getByTestId("run-tag")).toHaveCount(0);
  await expect(page.getByTestId("footer")).toHaveText("Diese Antwort hat Code gebaut. Im Mock-Modus kommt sie aus einer Aufzeichnung.");
  expect(asked.filter((a) => a.includes("agent-runs"))).toEqual([]);
});

test("the picture stays in its place on all four steps", async ({ page }) => {
  await openPage(page);
  await page.getByTestId("open-stored").click();
  const places = [];
  for (const id of ["suche", "agent", "entwurf", "pruefung"]) {
    await page.getByTestId("tile-" + id).click();
    places.push(await page.getByTestId("picture").boundingBox());
  }
  expect(places).toEqual(places.map(() => places[0]));
});

test("on «Antwort» the marks come with the page of the BAG", async ({ page }) => {
  let drawn = () => {};
  const held = new Promise<void>((done) => (drawn = done));
  await page.route("**/pages/*/image", async (route) => {
    await held;
    await route.continue();
  });
  await openPage(page);
  await page.getByTestId("ask").click();
  await expect(page.getByTestId("answer-page").locator("img")).toBeAttached();
  await expect(page.getByTestId("answer-mark")).toHaveCount(0);
  drawn();
  await expect(page.getByTestId("answer-mark")).toHaveCount(4);
});

test("a page of the BAG that cannot be drawn says so on «Antwort»", async ({ page }) => {
  await page.route("**/pages/*/image", (route) => route.fulfill({ status: 503 }));
  await openPage(page);
  await page.getByTestId("ask").click();
  await expect(page.getByTestId("answer-page-missing")).toHaveText("Darstellung nicht verfügbar");
  await expect(page.getByTestId("answer-mark")).toHaveCount(0);
});

test("a stale comparison gives no values, and its tile says so", async ({ page }) => {
  await approvals("stale-comparison");
  await openPage(page);
  await page.getByTestId("ask").click();
  await expect(note(page, "antwort")).toHaveText("nicht verfügbar");
  await expect(page.getByTestId("stage")).toContainText("Vergleich veraltet");
  await expect(page.getByTestId("answer-value")).toHaveCount(0);
});

test("the stored run is offered for its own question alone", async ({ page }) => {
  await openPage(page);
  await expect(page.getByTestId("open-stored")).toBeVisible();
  await page.getByTestId("chooser").click();
  await page.getByRole("option", { name: "4700.00 Auftragstaxe", exact: true }).click();
  await expect(page.getByTestId("open-stored")).toHaveCount(0);
  await page.getByTestId("ask").click();
  await page.getByTestId("tile-suche").click();
  await expect(page.getByTestId("not-run")).toBeVisible();
  await expect(page.getByTestId("open-stored")).toHaveCount(0);
});

test("the visual law: a model's words are slate on their label, a frozen value navy mono with version and hash", async ({ page }) => {
  await openPage(page);
  await page.getByTestId("open-stored").click();
  await page.getByTestId("tile-pruefung").click();
  await page.locator('[data-number="5"]').click();
  const surface = page.getByTestId("statement-detail").getByTestId("ai-surface");
  await expect(surface.getByTestId("ai-label")).toHaveText("KI-Text, kein Abrechnungswert");
  expect(await style(surface.getByTestId("statement-text"), "color", "font-weight")).toEqual({ color: SLATE, "font-weight": "400" });
  await expect(surface.locator(".value-certified")).toHaveCount(0);
  const box = page.getByTestId("search-words");
  await expect(box).toContainText("(KI-Text)");
  expect(await style(box, "color", "font-weight")).toEqual({ color: SLATE, "font-weight": "400" });

  await page.getByTestId("tile-antwort").click();
  const rows = page.getByTestId("answer-value");
  await expect(rows).toHaveCount(2);
  for (const row of await rows.all()) {
    const value = row.locator(".value-certified");
    expect(await style(value, "color", "font-weight")).toEqual({ color: NAVY, "font-weight": "600" });
    expect((await style(value, "font-family"))["font-family"]).toContain("JetBrains Mono");
    await expect(row.getByTestId("frozen-chip")).toHaveText([/^v\d+ [0-9a-f]{12}…$/, /^v\d+ [0-9a-f]{12}…$/]);
  }
  // no text of a model on the stage of the answer
  const said = (await page.getByTestId("stage-antwort").innerText()).replace(/\s+/g, " ");
  for (const text of WORDING) expect(said).not.toContain(text.slice(0, 40));
  await expect(page.getByTestId("stage-antwort").locator(".ai-text")).toHaveCount(0);
});

test("what the model gets: the rules at once, question and facts only once the run is over", async ({ page }) => {
  await live("v02");
  await openPage(page);
  await page.getByTestId("ask").click();
  await runTo(page, "search");
  await page.getByTestId("open-given").click();
  await expect(page.getByTestId("given-rules")).toContainText("Use only the passages inside <passagen>.");
  await expect(page.getByTestId("given-facts")).toHaveCount(0);
  await page.keyboard.press("Escape");
  await expect(page.getByTestId("side-panel")).toHaveCount(0);
  await expect(page.getByTestId("open-given")).toBeFocused();
  await runToEnd(page);
  await page.getByTestId("tile-entwurf").click();
  await page.getByTestId("open-given").click();
  await expect(page.getByTestId("given-question")).toHaveText(RUN.question);
  expect(await page.getByTestId("given-facts").textContent()).toBe(RUN.evidence.facts);
  await page.keyboard.press("Escape");
  await page.getByTestId("open-trace").click();
  await expect(page.getByTestId("trace-row")).toHaveCount(4);
  // this run's record names no check model, so none is named
  await expect(page.getByTestId("trace")).not.toContainText("gpt-");
});

test("without a stored comparison the page says today's sentence and leads to the import", async ({ page }) => {
  await fetch(`http://127.0.0.1:${process.env.PLAYWRIGHT_MOCK_ANALYST_PORT ?? 8798}/api/v1/imports`, { method: "DELETE" });
  await page.goto("/change-analyst");
  await expect(page.getByTestId("no-comparison")).toContainText("Noch kein vorbereiteter Vergleich gespeichert.");
  await expect(page.getByTestId("ask")).toBeDisabled();
  await page.getByTestId("to-import").click();
  await expect(page).toHaveURL(/\/change-analyst\/vergleichsarm$/);
  await imported();
});
