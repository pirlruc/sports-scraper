import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

const SLUG = "trail-da-serra-ficticia-2026-sintra";
const ROUTES = ["/?past=true", "/?past=true&view=calendar", "/?past=true&view=map", `/events/${SLUG}`, "/prazos", "/submit", "/ops"];

/** Delay the answers of the API, so a page shows what it does while it waits. */
async function slowApi(page: Page) {
  await page.route("**/api/v1/**", async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 300));
    await route.continue();
  });
}

async function layoutShift(page: Page): Promise<number> {
  return page.evaluate(
    () =>
      new Promise<number>((resolve) => {
        let total = 0;
        new PerformanceObserver((list) => {
          for (const entry of list.getEntries()) {
            total += (entry as PerformanceEntry & { value: number }).value;
          }
        }).observe({ type: "layout-shift", buffered: true });
        requestAnimationFrame(() => requestAnimationFrame(() => resolve(total)));
      }),
  );
}

test("every page passes the accessibility rules in dark mode", async ({ page }) => {
  await page.emulateMedia({ colorScheme: "dark", reducedMotion: "reduce" });
  for (const route of ROUTES) {
    await page.goto(route);
    await page.waitForLoadState("networkidle");
    const { violations } = await new AxeBuilder({ page }).options({ rules: { "label-content-name-mismatch": { enabled: true } } }).analyze();
    const blocking = violations.filter((item) => item.impact === "serious" || item.impact === "critical");
    expect(blocking, `a11y violations on ${route}`).toEqual([]);
  }
});

test("pages keep their layout when the races arrive", async ({ page }) => {
  await slowApi(page);
  for (const route of ROUTES) {
    await page.goto(route);
    await page.waitForLoadState("networkidle");
    expect(await layoutShift(page), `layout shift on ${route}`).toBeLessThan(0.1);
  }
});

test("a race opens at the top, and going back keeps the place", async ({ page }) => {
  await page.goto("/?past=true");
  const last = page.locator("[data-testid=list] h2 a").last();
  await last.scrollIntoViewIfNeeded();
  const before = await page.evaluate(() => window.scrollY);
  expect(before).toBeGreaterThan(300);
  await last.click();
  await expect(page.getByTestId("detail")).toBeVisible();
  expect(await page.evaluate(() => window.scrollY)).toBe(0);
  await page.goBack();
  await expect(page.getByTestId("list")).toBeVisible();
  await expect.poll(() => page.evaluate(() => window.scrollY)).toBeGreaterThan(300);
});

test("the first stop of the keyboard skips the filters", async ({ page }) => {
  await page.goto("/?past=true");
  await page.keyboard.press("Tab");
  await expect(page.getByTestId("skip-link")).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.locator("#content")).toBeFocused();
  await expect(page).toHaveURL(/past=true$/);
});
