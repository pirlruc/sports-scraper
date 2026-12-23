import { expect, test } from "./fixtures.ts";

const SLUG = "trail-da-serra-ficticia-2026-sintra";

test("detail keeps the GPX fetch on the server and stores a favourite", async ({ page }) => {
  const leaked: string[] = [];
  page.on("request", (request) => {
    if (request.url().includes("example.invalid")) {
      leaked.push(request.url());
    }
  });
  const elevation = page.waitForResponse((response) => response.url().includes("/elevation"));
  await page.goto(`/events/${SLUG}`);
  await elevation;
  await expect(page.getByTestId("gpx-link")).toBeVisible();
  await expect(page.getByTestId("disclaimer")).toHaveText(
    "Confirma os dados junto do organizador.",
  );
  await expect(page.getByTestId("favourite")).toHaveAttribute("aria-pressed", "false");
  await page.getByTestId("favourite").click();
  await expect(page.getByTestId("favourite")).toHaveAttribute("aria-pressed", "true");
  expect(leaked).toEqual([]);
});
