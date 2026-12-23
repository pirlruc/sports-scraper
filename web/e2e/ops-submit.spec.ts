import { expect, expectAccessible, test } from "./fixtures.ts";

test("ops status page renders live health and passes WCAG 2.2 AA", async ({ page }) => {
  await page.goto("/ops");
  await expect(page.getByTestId("health-db")).toHaveText("Operacional");
  await expect(page.getByTestId("health-total")).toHaveText("12");
  await expectAccessible(page, "/ops");
});

test("submit form creates a moderated race submission and passes WCAG 2.2 AA", async ({ page }) => {
  await page.goto("/submit");
  await expectAccessible(page, "/submit");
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

test("detail, agenda, and prazos pages pass WCAG 2.2 AA", async ({ page }) => {
  for (const route of ["/events/trail-da-serra-ficticia-2026-sintra", "/agenda", "/prazos"]) {
    await page.goto(route);
    await page.waitForLoadState("networkidle");
    await expectAccessible(page, route);
  }
});

// The key of the throwaway stack that the gate starts.
const KEY = process.env.API_KEY ?? "test-api-key-0123456789ab";

test.describe("the operator key", () => {
  // The wrong key is answered with 401 on purpose, and the browser logs it.
  test.use({ expectedErrors: [/status of 401/] });

  test("a wrong key is forgotten, and Sair ends a session", async ({ page }) => {
    await page.goto("/ops");
    await page.getByTestId("ops-key-input").fill("not-the-operator-key");
    await page.getByTestId("ops-unlock").click();
    await expect(page.getByTestId("ops-denied")).toBeVisible();
    await expect(page.getByTestId("ops-key-input")).toHaveValue("");
    await page.getByTestId("ops-key-input").fill(KEY);
    await page.getByTestId("ops-unlock").click();
    await expect(page.getByTestId("ops-trigger-sync")).toBeVisible();
    await expect(page.getByTestId("ops-denied")).toBeHidden();
    await expectAccessible(page, "/ops with a key");
    await page.getByTestId("sign-out").click();
    await expect(page.getByTestId("ops-trigger-sync")).toBeHidden();
    await expect(page.getByTestId("ops-key-input")).toBeVisible();
    expect(
      await page.evaluate(() => window.localStorage.length + window.sessionStorage.length),
    ).toBe(0);
  });
});
