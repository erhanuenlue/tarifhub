import { expect, test } from "@playwright/test";

/**
 * Issue #136: the home page leads to the Change Analyst, and /explain shows the serving API's
 * explanation, which a rule assembles from record fields (services/serving explain.build_explanation,
 * no model), as deterministic text outside every labelled AI surface.
 */
test("a home page card leads to the Change Analyst", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("main").getByRole("link", { name: /Change Analyst/ }).click();
  await expect(page).toHaveURL(/\/change-analyst\/alle-aenderungen$/);
});

test("/explain: the deterministic explanation sits outside the AI surface", async ({ page }) => {
  await page.goto("/explain");
  await page.getByLabel("tariff code").fill("AA.00.0010");
  await page.getByRole("button", { name: "Explain" }).click();
  const explanation = page.getByTestId("explanation");
  await expect(explanation).toContainText("[deterministic] Tariff code AA.00.0010");
  expect(await explanation.evaluate((el) => el.closest(".ai-content") === null)).toBe(true);
  await expect(page.locator(".ai-content")).toHaveCount(0);
});
