import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

test("ops status page renders live health and has no serious a11y violations", async ({ page }) => {
  await page.goto("/ops");
  await expect(page.getByTestId("health-db")).toHaveText("Operacional");
  await expect(page.getByTestId("health-total")).toHaveText("12");
  const results = await new AxeBuilder({ page }).analyze();
  const blocking = results.violations.filter((item) => item.impact === "serious" || item.impact === "critical");
  expect(blocking).toEqual([]);
});

test("submit form creates a moderated race submission and has no serious a11y violations", async ({ page }) => {
  await page.goto("/submit");
  const results = await new AxeBuilder({ page }).analyze();
  const blocking = results.violations.filter((item) => item.impact === "serious" || item.impact === "critical");
  expect(blocking).toEqual([]);
  await page.getByTestId("sub-name").fill("Trail E2E Teste");
  await page.getByTestId("sub-date-year").selectOption(String(new Date().getFullYear() + 1));
  await page.getByTestId("sub-date-month").selectOption("11");
  await page.getByTestId("sub-date-day").selectOption("15");
  await page.getByTestId("sub-municipality").fill("Valongo");
  await page.getByTestId("place-Valongo").click();
  await expect(page.getByTestId("sub-district")).toHaveValue("Porto");
  await page.getByTestId("sub-submit").click();
  await expect(page.getByTestId("sub-ok")).toBeVisible();
});

test("detail, agenda, and prazos pages have no serious a11y violations", async ({ page }) => {
  for (const route of ["/events/trail-da-serra-ficticia-2026-sintra", "/agenda", "/prazos"]) {
    await page.goto(route);
    await page.waitForLoadState("networkidle");
    const results = await new AxeBuilder({ page }).analyze();
    const blocking = results.violations.filter((item) => item.impact === "serious" || item.impact === "critical");
    expect(blocking, `a11y violations on ${route}`).toEqual([]);
  }
});
