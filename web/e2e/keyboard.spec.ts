import { expect, tabTo, test } from "./fixtures.ts";

const SLUG = "trail-da-serra-ficticia-2026-sintra";

// WCAG 2.1.1: the reader filters, opens a race, and comes back with Tab and Enter alone.
test("a reader filters, opens a race, and goes back with the keyboard only", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 900 });
  await page.goto("/?past=true");
  await expect(page.getByTestId("result-count")).toBeVisible();

  await tabTo(page, "[data-testid=tab-trail]");
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/event_type=trail/);
  await expect(page.getByTestId("tab-trail")).toHaveAttribute("aria-pressed", "true");

  await tabTo(page, `[data-testid=event-${SLUG}]`);
  await page.keyboard.press("Enter");
  await expect(page.getByTestId("detail")).toBeVisible();
  await expect(page).toHaveURL(new RegExp(`/events/${SLUG}$`));

  await page.keyboard.press("Shift+Tab");
  await tabTo(page, "[data-testid=nav-explorer]");
  await page.keyboard.press("Enter");
  await expect(page.getByTestId("result-count")).toBeVisible();
  await expect(page).toHaveURL(/\/(\?.*)?$/);
});
