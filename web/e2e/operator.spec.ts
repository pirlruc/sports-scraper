import type { Page } from "@playwright/test";
import { expect, expectAccessible, test } from "./fixtures.ts";

const SLUG = "trail-da-serra-ficticia-2026-sintra";
// The key of the throwaway stack that the gate starts.
const KEY = process.env.API_KEY ?? "test-api-key-0123456789ab";
const TABS = [
  ["", "ops-summary-waiting"],
  ["/rever", "ops-review"],
  ["/recolha", "ops-trigger-sync"],
  ["/modelos", "ops-models"],
] as const;

async function unlock(page: Page) {
  await page.getByTestId("ops-key-input").fill(KEY);
  await page.getByTestId("ops-unlock").click();
}

async function expectFits(page: Page, where: string) {
  const spill = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  expect(spill, `sideways scroll on ${where}`).toBeLessThanOrEqual(0);
}

test("each tab of the console opens by its address and passes WCAG 2.2 AA", async ({ page }) => {
  for (const [path, testId] of TABS) {
    // A reload forgets the key, so each address asks for it again.
    await page.goto(`/ops${path}`);
    await expect(page.getByTestId(testId)).toBeHidden();
    await unlock(page);
    await expect(page.getByTestId(testId)).toBeVisible();
    await expect(page).toHaveURL(new RegExp(`/ops${path}$`));
    await expectAccessible(page, `/ops${path} with a key`);
    await expectFits(page, `/ops${path}`);
  }
});

test("the padlock unlocks a filtered list, and an edit leads back to it", async ({ page }) => {
  await page.goto("/?past=true&q=Serra");
  const edit = page.getByTestId(`edit-${SLUG}`);
  await expect(page.getByTestId(`event-${SLUG}`)).toBeVisible();
  await expect(edit).toHaveCount(0);
  await page.getByTestId("operator-mode").click();
  await expectAccessible(page, "the panel of the padlock");
  await expectFits(page, "the panel of the padlock");
  await unlock(page);
  await expect(edit).toBeVisible();
  await expectAccessible(page, "a list with edit links");
  await expectFits(page, "a list with edit links");

  await edit.click();
  await expect(page.getByTestId("edit-form")).toBeVisible();
  // Unique, without a run of digits that the personal-data guard reads as a phone number.
  await page
    .getByTestId("edit-mandatory_gear_summary")
    .fill(`Copo e apito, versão ${Date.now().toString(36)}`);
  await page.getByTestId("edit-save").click();
  await expect(page.getByTestId("edit-note")).toHaveText("Alterações guardadas.");
  await page.getByTestId("edit-list").click();
  await expect(page).toHaveURL(/\/\?(?=.*past=true)(?=.*q=Serra)/);
  await expect(edit).toBeVisible();
  await page.reload();
  await expect(page.getByTestId(`event-${SLUG}`)).toBeVisible();
  await expect(edit, "a reload forgets the key").toHaveCount(0);
});
