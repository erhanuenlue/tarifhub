// folien.html -> 4_Uenlue_Erhan_Praesentation.pdf. From the repository root: node praesentation/export.mjs
// Order: renew the generated parts of folien.html, run check.py, stop if it fails, look for overflow, write the PDF.
// It changes only folien.html and the PDF. Playwright comes from apps/tarifguard/node_modules.
import { spawnSync } from "node:child_process";
import { existsSync } from "node:fs";
import { createRequire } from "node:module";
import { fileURLToPath, pathToFileURL } from "node:url";

const here = (name) => fileURLToPath(new URL(name, import.meta.url));
const REPOSITORY = "https://github.com/erhanuenlue/tarifhub/blob/main/";

function check(...options) {
  const run = spawnSync("python3", [here("check.py"), ...options], { stdio: "inherit" });
  if (run.status !== 0) {
    console.error("Export stopped: check.py has findings. No PDF was written.");
    process.exit(1);
  }
}

if (!existsSync(here("../apps/tarifguard/node_modules/@playwright/test"))) {
  console.error("Playwright is missing. Run: (cd apps/tarifguard && npm ci && npx playwright install chromium)");
  process.exit(1);
}
check("--renew");
check();

const { chromium } = createRequire(new URL("../apps/tarifguard/package.json", import.meta.url))("@playwright/test");
const browser = await chromium.launch();
try {
  const page = await browser.newPage({ viewport: { width: 1280, height: 720 } });
  await page.goto(pathToFileURL(here("folien.html")).href);
  await page.emulateMedia({ media: "print" });
  const broken = await page.evaluate(async () => {
    await document.fonts.ready;
    await Promise.all([...document.images].map((i) => i.decode().catch(() => undefined)));
    return [...document.images].filter((i) => !i.naturalWidth).map((i) => i.getAttribute("src"));
  });
  const overflow = await page.evaluate(() => {
    const found = [];
    for (const slide of document.querySelectorAll("section.slide")) {
      const box = slide.getBoundingClientRect();
      const footer = slide.querySelector("footer")?.getBoundingClientRect().top ?? box.bottom - 15;
      const name = (text) => text.trim().replace(/\s+/g, " ").slice(0, 50);
      // text in a drawing: it stays inside the margins of its page and never lies on another text
      const texts = [...slide.querySelectorAll("svg text")].map((t) => ({ says: name(t.textContent), at: t.getBoundingClientRect() }));
      texts.forEach(({ says, at }, i) => {
        if (at.left < box.left + 60 || at.right > box.right - 60 || at.top < box.top || at.bottom > footer) found.push(`Folie ${slide.dataset.nr}: «${says}» leaves the page`);
        for (const other of texts.slice(i + 1)) {
          const wide = Math.min(at.right, other.at.right) - Math.max(at.left, other.at.left);
          const high = Math.min(at.bottom, other.at.bottom) - Math.max(at.top, other.at.top);
          // a line box is about a fifth higher than its letters, above and below
          if (wide > 1 && high > 0.4 * Math.min(at.height, other.at.height)) found.push(`Folie ${slide.dataset.nr}: «${says}» lies on «${other.says}»`);
        }
      });
      for (const element of slide.querySelectorAll("*")) {
        if (element.closest("footer") || element.closest("svg")) continue;
        const r = element.getBoundingClientRect();
        if (!r.width || !r.height) continue;
        const out = r.bottom > footer + 1 || r.right > box.right - 40 || r.left < box.left + 40 || r.top < box.top;
        const inside = element.scrollWidth > element.clientWidth + 1 && getComputedStyle(element).display !== "inline";
        if (out || inside) {
          found.push(`Folie ${slide.dataset.nr}: <${element.tagName.toLowerCase()}> ${name(element.textContent)} (bottom ${Math.round(r.bottom - box.top)}, right ${Math.round(r.right - box.left)})`);
          break;
        }
      }
    }
    return found;
  });
  if (broken.length || overflow.length) {
    for (const src of broken) console.error(`missing picture: ${src}`);
    for (const line of overflow) console.error(`overflow: ${line}`);
    console.error("Export stopped. No PDF was written.");
    process.exitCode = 1;
  } else {
    // a relative link of the page leads nowhere from a PDF: in the PDF it opens the same file on GitHub
    await page.evaluate((base) => {
      for (const link of document.querySelectorAll("a[href^='../']")) link.setAttribute("href", base + link.getAttribute("href").slice(3));
    }, REPOSITORY);
    await page.pdf({ path: here("4_Uenlue_Erhan_Praesentation.pdf"), preferCSSPageSize: true, printBackground: true, tagged: true, outline: true });
    console.log("written: praesentation/4_Uenlue_Erhan_Praesentation.pdf");
  }
} finally {
  await browser.close();
}
