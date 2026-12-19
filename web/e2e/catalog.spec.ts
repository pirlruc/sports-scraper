import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

test("search, region, and load more use the seeded catalog", async ({ page }) => {
  await page.goto("/?past=true");
  await expect(page.getByTestId("result-count")).toHaveText("12 provas encontradas");
  await page.getByTestId("search").fill("Serra");
  await expect(page.getByTestId("event-trail-da-serra-ficticia-2026-sintra")).toBeVisible();
  await expect(page.getByTestId("result-count")).toHaveText("1 prova encontrada");
  await page.goto("/?past=true");
  const toggle = page.getByTestId("toggle-filters");
  if (await toggle.isVisible()) {
    await toggle.click();
  }
  await page.getByTestId("region-madeira").click();
  await expect(page.getByTestId("result-count")).toHaveText("2 provas encontradas");
  await page.goto("/?past=true&limit=2");
  await expect(page.getByTestId("result-window")).toHaveText("A mostrar 2 de 12");
  await page.getByTestId("load-more").click();
  await expect(page.getByTestId("result-window")).toHaveText("A mostrar 4 de 12");
});

test("explorer has no serious accessibility violations", async ({ page }) => {
  await page.goto("/?past=true");
  await expect(page.getByTestId("result-count")).toBeVisible();
  const results = await new AxeBuilder({ page }).analyze();
  const blocking = results.violations.filter((item) => item.impact === "serious" || item.impact === "critical");
  expect(blocking).toEqual([]);
});
