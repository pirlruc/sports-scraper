import { expect, test } from "@playwright/test";

test("an operator saves a fictional athlete", async ({ page }) => {
  await page.goto("/tracked");
  await page.getByTestId("api-key").fill("test-api-key-0123456789");
  await page.getByTestId("athlete-name").fill("Atleta Ficticia");
  await page.getByTestId("save-athlete").click();
  await expect(page.getByTestId("tracked-id")).not.toBeEmpty();
  const trackedId = await page.getByTestId("tracked-id").innerText();
  await page.goto(`/tracked/${trackedId}`);
  await expect(page.getByTestId("tracked-dashboard")).toBeVisible();
});
