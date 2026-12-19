import { expect, test } from "@playwright/test";

test("the map counts races that have no coordinates", async ({ page }) => {
  await page.goto("/?past=true");
  await page.getByTestId("view-map").click();
  await expect(page.getByTestId("map")).toBeVisible();
  await expect(page.getByTestId("map-missing")).toHaveText("Provas sem coordenadas: 1");
  await expect(page.getByTestId("concelho-Sintra")).toHaveText("Sintra 1");
});
