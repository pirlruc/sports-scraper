import { expect, test } from "@playwright/test";

test("filter to detail, subscribe, and add a tracked athlete", async ({ page }) => {
  await page.goto("/");
  await page.getByTestId("tab-trail").click();
  await page.getByTestId("event-trail-da-serra-ficticia-2026-sintra").click();
  await expect(page.getByTestId("detail")).toBeVisible();
  await page.getByTestId("nav-calendar").click();
  await expect(page.getByTestId("calendar-ics")).toHaveAttribute("href", /events\.ics/);
  await page.getByTestId("nav-tracked").click();
  await page.getByTestId("api-key").fill("test-api-key-0123456789");
  await page.getByTestId("save-athlete").click();
  await expect(page.getByTestId("tracked-id")).not.toBeEmpty();
});
