// Takes the pictures of the demo path for the appendix from a running console. No model is asked: everything comes
// from the stored run of the demo question, opened by «Früheren Lauf ansehen, ohne Modellaufruf». The window is 1024 px
// wide, so that the smallest word stays readable when the picture fills a slide. It prints the numbers each picture
// shows. From the repository root, with API and console started:
//   node praesentation/bilder/aufnahmen.mjs http://127.0.0.1:3057
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

const require = createRequire(new URL("../../apps/tarifguard/package.json", import.meta.url));
const { chromium } = require("@playwright/test");
const base = process.argv[2] ?? "http://127.0.0.1:3000";
const out = (name) => fileURLToPath(new URL(name, import.meta.url));

const browser = await chromium.launch();
const context = await browser.newContext({ viewport: { width: 1024, height: 720 }, deviceScaleFactor: 2, locale: "de-CH" });
const page = await context.newPage();
const pause = (ms = 1200) => page.waitForTimeout(ms);
const tile = (name) => page.getByRole("button", { name: new RegExp(name) }).first();

/** A rectangle of the page as it stands, and the numbers of the words inside it. */
async function shot(name, clip) {
  await page.screenshot({ path: out(name), clip });
  const numbers = await page.evaluate(({ x, y, width, height }) => {
    // a number counts when the place where it is painted lies in the picture and inside every box that cuts it off
    const boxes = (element) => {
      const cut = [{ left: x, right: x + width, top: y, bottom: y + height }];
      for (let at = element; at && at !== document.body; at = at.parentElement) if (getComputedStyle(at).overflow !== "visible") cut.push(at.getBoundingClientRect());
      return cut;
    };
    const seen = [];
    const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    while (walk.nextNode()) {
      const node = walk.currentNode;
      if (!node.parentElement.checkVisibility({ opacityProperty: true, visibilityProperty: true })) continue;
      const cut = boxes(node.parentElement);
      for (const found of node.textContent.matchAll(/\d+(?:[.,:]\d+)*/g)) {
        const range = document.createRange();
        range.setStart(node, found.index);
        range.setEnd(node, found.index + found[0].length);
        const r = range.getBoundingClientRect();
        if (r.width && cut.every((c) => r.left < c.right - 2 && r.right > c.left + 2 && r.top < c.bottom - 2 && r.bottom > c.top + 2)) seen.push(found[0]);
      }
    }
    return seen;
  }, clip);
  console.log(`${name} ${Math.round(clip.width)}x${Math.round(clip.height)}: ${numbers.join(" ")}`);
}

/** From the top of the first element to the bottom of the last, over the width of the content. */
async function band(name, first, last, foot = 10, head = 8) {
  const [a, b] = [await first.boundingBox(), await last.boundingBox()];
  await shot(name, { x: 20, y: a.y - head, width: 984, height: b.y + b.height - a.y + head + foot });
}

await page.goto(`${base}/change-analyst`);
await page.waitForFunction(() => document.querySelector("[data-testid=ask]")?.disabled === false);
await page.getByText("Früheren Lauf ansehen, ohne Modellaufruf").click();
await pause(2500);

await tile("Agent").click();
await pause();
await page.getByText("Das Modell sucht mit eigenen Wörtern weiter").first().click();
await pause();
const heading = (text) => page.getByRole("heading", { name: text }).first();
const lastPassage = page.getByText("Ebenso weisen die Antragstellenden").first();
await band("agent.png", heading(/sucht selbst weiter/), lastPassage);

await tile("Prüfung").click();
await pause();
await page.getByRole("button", { name: /(^|\D)3(\D|$)/ }).first().click();
await pause();
// this step says more below its headline, so the headline stands closer to the tiles
await band("pruefung.png", heading(/Aussagen bestehen/), lastPassage, 10, 3);

await tile("Antwort").click();
await pause(2000);
// the whole step: the code's sentence and values, and beside them the marked sentence of the original
await band("antwort.png", page.getByText("Code, ohne Sprachmodell", { exact: false }).first(), page.getByText("Verrechnet das Labor pro Auftrag").first(), 14);

// the marked sentence again, as the step shows it, at a size that can be read from the back of a room
const passage = await page.getByTestId("answer-original").locator("xpath=../preceding-sibling::*[1]").boundingBox();
await shot("original.png", passage);
await browser.close();
