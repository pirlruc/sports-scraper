import type { Page } from "@playwright/test";
import { expect, expectAccessible, test } from "./fixtures.ts";

const JUNE = "/?view=calendar&date_from=2026-06-01&date_to=2026-06-30";
const ROUTES = ["/?past=true", "/?past=true&view=card", "/?past=true&view=map", JUNE, "/prazos"];
// 320 px is the narrowest width WCAG 1.4.10 asks a page to reflow to without sideways scroll.
const WIDTHS = { wide: 1440, tablet: 900, phone: 390, narrow: 320 };

/** The left and top edges of an element. */
async function corner(page: Page, testId: string): Promise<{ x: number; y: number }> {
  const box = await page.getByTestId(testId).boundingBox();
  expect(box, testId).not.toBeNull();
  return box as { x: number; y: number };
}

for (const [name, width] of Object.entries(WIDTHS)) {
  for (const colorScheme of ["light", "dark"] as const) {
    test(`every view is accessible and fits: ${name}, ${colorScheme}`, async ({ page }) => {
      await page.setViewportSize({ width, height: 900 });
      await page.emulateMedia({ colorScheme, reducedMotion: "reduce" });
      for (const route of ROUTES) {
        await page.goto(route);
        await page.waitForLoadState("networkidle");
        await expectAccessible(page, route);
        const spill = await page.evaluate(
          () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
        );
        expect(spill, `sideways scroll on ${route}`).toBeLessThanOrEqual(0);
      }
    });
  }
}

test("the month is right of the list on wide screens and above it on others", async ({ page }) => {
  await page.setViewportSize({ width: WIDTHS.wide, height: 900 });
  await page.goto(JUNE);
  await expect(page.getByTestId("day-2026-06-14").locator("[data-type]").first()).toBeVisible();
  expect((await corner(page, "month-grid")).x).toBeGreaterThan(
    (await corner(page, "calendar-list-heading")).x,
  );
  await page.setViewportSize({ width: WIDTHS.phone, height: 900 });
  expect((await corner(page, "month-grid")).y).toBeLessThan(
    (await corner(page, "calendar-list-heading")).y,
  );
});

test("the deadlines can be filtered by type", async ({ page }) => {
  await page.goto("/prazos");
  const closing = page.getByTestId("closing-week");
  await expect(closing).toContainText("Trail da Madeira Ficticia");
  await expect(closing).toContainText("Estrada do Funchal Ficticia");
  await page.getByTestId("tab-trail").click();
  await expect(page).toHaveURL(/event_type=trail/);
  await expect(closing).not.toContainText("Estrada do Funchal Ficticia");
  await expect(closing).toContainText("Trail da Madeira Ficticia");
});

test("on a phone the filter panel closes on the results", async ({ page }) => {
  await page.setViewportSize({ width: WIDTHS.phone, height: 800 });
  await page.goto("/?past=true");
  const header = await page.locator("header").boundingBox();
  expect(header?.height, "the header takes two rows").toBeLessThan(120);
  await page.getByTestId("toggle-filters").click();
  await page.getByTestId("region-madeira").click();
  await expect(page.getByTestId("see-races")).toHaveText("Ver 2 provas");
  await expectAccessible(page, "the open filter panel");
  const spill = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  expect(spill, "sideways scroll with the filters open").toBeLessThanOrEqual(0);
  await page.getByTestId("see-races").click();
  await expect(page.getByTestId("see-races")).toBeHidden();
  await expect(page.getByTestId("result-count")).toBeInViewport();
});
