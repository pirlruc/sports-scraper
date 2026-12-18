import { expect, test } from "@playwright/test";

test("prazos lists a registration that closes this week", async ({ page }) => {
  await page.goto("/calendar");
  await expect(page.getByRole("heading", { name: "A abrir em breve" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "A fechar esta semana" })).toBeVisible();
  await expect(page.getByTestId("closing-week")).toContainText("Trail da Serra Ficticia");
  await expect(page.getByTestId("calendar-ics")).toHaveAttribute("href", /events\.ics/);
});
