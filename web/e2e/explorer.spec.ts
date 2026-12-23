import { expect, test } from "./fixtures.ts";

test("filter to detail and subscribe", async ({ page }) => {
  await page.goto("/?past=true");
  await page.getByTestId("tab-trail").click();
  const toggle = page.getByTestId("toggle-filters");
  if (await toggle.isVisible()) {
    await toggle.click();
  }
  await page.getByTestId("district").selectOption("Lisboa");
  await page.getByTestId("slider-min-elev").fill("100");
  await page.getByTestId("view-map").click();
  await page.getByTestId("show-map").click();
  await expect(page.getByTestId("map")).toBeVisible();
  await page.getByTestId("view-list").click();
  await page.getByTestId("event-trail-da-serra-ficticia-2026-sintra").click();
  await expect(page.getByTestId("detail")).toBeVisible();
  await expect(page.getByTestId("gpx-link")).toBeVisible();
  await page.getByTestId("nav-calendar").click();
  await expect(page.getByRole("heading", { name: "A abrir em breve" })).toBeVisible();
  await expect(page.getByTestId("closing-week")).toBeVisible();
  await expect(page.getByTestId("calendar-ics")).toHaveAttribute("href", /enrollments\.ics/);
});
