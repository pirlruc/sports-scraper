import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

const SLUG = "trail-da-serra-ficticia-2026-sintra";
// The key of the throwaway stack that the gate starts.
const KEY = process.env.API_KEY ?? "test-api-key-0123456789";

test("the operator corrects a race, and the field is locked", async ({ page }) => {
  const { id } = (await (await page.request.get(`/api/v1/events/${SLUG}`)).json()) as { id: string };
  await page.goto(`/events/${id}/editar`);
  await expect(page.getByTestId("edit-form")).toBeHidden();
  await page.getByTestId("ops-key-input").fill("not-the-operator-key");
  await page.getByTestId("ops-unlock").click();
  await expect(page.getByTestId("edit-refused")).toBeVisible();
  await page.getByTestId("ops-key-input").fill(KEY);
  await page.getByTestId("ops-unlock").click();

  await expect(page.getByTestId("edit-form")).toBeVisible();
  await expect(page.getByTestId("analysis"), "no model is configured").toHaveCount(0);
  await expect(page.getByTestId("edit-save")).toBeDisabled();
  // Unique, without a run of digits that the personal-data guard reads as a phone number.
  await page.getByTestId("edit-bib_pickup_info").fill(`No pavilhão, versão ${Date.now().toString(36)}`);
  await page.getByTestId("edit-save").click();
  await expect(page.getByTestId("edit-note")).toHaveText("Alterações guardadas.");
  await expect(page.getByTestId("lock-bib_pickup_info")).toBeVisible();

  const { violations } = await new AxeBuilder({ page }).analyze();
  expect(violations.filter((item) => item.impact === "serious" || item.impact === "critical")).toEqual([]);
  const spill = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  expect(spill).toBeLessThanOrEqual(0);
});
