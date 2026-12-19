import { expect, test } from "@playwright/test";

test("prazos lists a registration that closes this week", async ({ page }) => {
  await page.goto("/prazos?past=true");
  await expect(page.getByRole("heading", { name: "A abrir em breve" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "A fechar esta semana" })).toBeVisible();
  await expect(page.getByTestId("closing-week")).toContainText("Trail da Serra Ficticia");
  await expect(page.getByTestId("calendar-ics")).toHaveAttribute("href", /enrollments\.ics/);
  await page.getByRole("link", { name: "Trail da Serra Ficticia" }).first().click();
  await expect(page.getByTestId("detail")).toBeVisible();
});
