import { expect, expectAccessible, test } from "./fixtures.ts";

const SLUG = "trail-da-serra-ficticia-2026-sintra";

test("a race page passes WCAG 2.2 AA", async ({ page }) => {
  await page.goto(`/events/${SLUG}`);
  await expect(page.getByTestId("detail")).toBeVisible();
  await expectAccessible(page, `/events/${SLUG}`);
});

test("an empty and a filled agenda pass WCAG 2.2 AA", async ({ page }) => {
  await page.goto("/agenda");
  await expect(page.getByTestId("agenda-empty")).toBeVisible();
  await expectAccessible(page, "the empty agenda");
  await page.goto(`/events/${SLUG}`);
  await page.getByTestId("favourite").click();
  await page.goto("/agenda");
  await expect(page.getByTestId(`agenda-${SLUG}`)).toBeVisible();
  await expectAccessible(page, "the agenda with a race");
});

test("the explorer with nothing found passes WCAG 2.2 AA", async ({ page }) => {
  await page.goto("/?q=nenhuma-prova-com-este-nome");
  await expect(page.getByTestId("empty")).toBeVisible();
  await expectAccessible(page, "the empty explorer");
});

test.describe("when the API fails", () => {
  // The failed answer is the point of the test, and the browser logs it.
  test.use({ expectedErrors: [/status of 503/] });

  test("the explorer error passes WCAG 2.2 AA", async ({ page }) => {
    await page.route(
      (url) => url.pathname === "/api/v1/events",
      (route) =>
        route.fulfill({
          status: 503,
          contentType: "application/json",
          body: '{"code":"unavailable"}',
        }),
    );
    await page.goto("/?past=true");
    await expect(page.getByTestId("error-state")).toBeVisible();
    await expectAccessible(page, "the explorer error");
  });
});

test("the map, once shown, passes WCAG 2.2 AA", async ({ page }) => {
  await page.goto("/?past=true&view=map");
  await page.getByTestId("show-map").click();
  await expect(page.locator(".leaflet-tile-loaded").first()).toBeVisible();
  await expectAccessible(page, "the shown map");
});
