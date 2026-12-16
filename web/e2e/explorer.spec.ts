import { expect, test } from "@playwright/test";

test("filter to detail, subscribe, and add a tracked athlete", async ({ page }) => {
  await page.goto("/");
  await page.getByTestId("tab-trail").click();
  await page.getByTestId("district").fill("Lisboa");
  await page.getByTestId("slider-min-elev").fill("100");
  await page.getByTestId("view-map").click();
  await expect(page.getByTestId("map")).toBeVisible();
  await page.getByTestId("view-list").click();
  await page.getByTestId("event-trail-da-serra-ficticia-2026-sintra").click();
  await expect(page.getByTestId("detail")).toBeVisible();
  await expect(page.getByTestId("gpx-link")).toBeVisible();
  await page.getByTestId("tab-results").click();
  await expect(page.getByTestId("results-panel")).toBeVisible();
  await page.getByTestId("nav-calendar").click();
  await expect(page.getByRole("heading", { name: "A abrir em breve" })).toBeVisible();
  await expect(page.getByTestId("closing-week")).toBeVisible();
  await expect(page.getByTestId("calendar-ics")).toHaveAttribute("href", /events\.ics/);
  await page.getByTestId("nav-tracked").click();
  await page.getByTestId("api-key").fill("test-api-key-0123456789");
  await page.getByTestId("save-athlete").click();
  await expect(page.getByTestId("tracked-id")).not.toBeEmpty();
  const trackedId = await page.getByTestId("tracked-id").innerText();
  await page.goto(`/tracked/${trackedId}`);
  await expect(page.getByTestId("tracked-dashboard")).toBeVisible();
});
