import { expect, test } from "@playwright/test";

test("a favourite stays in this browser and can be removed", async ({ page }) => {
  await page.goto("/events/trail-da-serra-ficticia-2026-sintra");
  await page.getByTestId("favourite").click();
  await page.getByTestId("agenda-count").click();
  await expect(page.getByTestId("agenda-note")).toHaveText("Guardadas apenas neste navegador.");
  await expect(page.getByTestId("agenda-trail-da-serra-ficticia-2026-sintra")).toBeVisible();
  await expect(page.getByTestId("agenda-ics")).toHaveAttribute("href", /ids=/);
  await page.getByTestId("remove-all").click();
  await page.getByTestId("cancel-remove").click();
  await expect(page.getByTestId("agenda-trail-da-serra-ficticia-2026-sintra")).toBeVisible();
  await page.getByTestId("remove-all").click();
  await page.getByTestId("confirm-remove").click();
  await expect(page.getByTestId("agenda-empty")).toBeVisible();
});
