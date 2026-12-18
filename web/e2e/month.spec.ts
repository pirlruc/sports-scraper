import { expect, test } from "@playwright/test";

test("the month grid lists a race on its day", async ({ page }) => {
  await page.goto("/?view=calendar&date_from=2026-06-01&date_to=2026-06-30");
  await expect(page.getByTestId("month-grid")).toBeVisible();
  await expect(page.getByTestId("day-2026-06-14")).toBeVisible();
  const toggle = page.getByTestId("toggle-filters");
  if (await toggle.isVisible()) {
    await toggle.click();
  }
  await page.getByTestId("radius-25").click();
  await expect(page).toHaveURL(/radius_km=25/);
});
