// One Chromium that stays open on the product page while a stage runs, as a user's would.
const path = require("node:path");
const { chromium } = require(path.resolve("apps/tarifguard/node_modules/@playwright/test"));

(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
  await page.goto(process.argv[2] + "/change-analyst");
  const close = () => browser.close().finally(() => process.exit(0));
  process.on("SIGTERM", close);
  process.on("SIGINT", close);
  setInterval(() => {}, 60_000);
})().catch((e) => {
  console.error(e.name);
  process.exit(1);
});
