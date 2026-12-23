import { expect, test } from "./fixtures.ts";

test("the map counts races that have no coordinates", async ({ page }) => {
  await page.goto("/?past=true");
  await page.getByTestId("view-map").click();
  await page.getByTestId("show-map").click();
  await expect(page.getByTestId("map")).toBeVisible();
  await expect(page.getByTestId("map-missing")).toHaveText("Provas sem coordenadas: 1");
  await expect(page.getByTestId("concelho-Sintra")).toHaveText("Sintra 1");
});

test("a shared map link asks no tile before the reader asks for the map", async ({
  page,
  tiles,
}) => {
  await page.goto("/?past=true&view=map");
  await expect(page.getByTestId("map-gate")).toBeVisible();
  await expect(page.getByTestId("concelho-Sintra")).toBeVisible();
  await page.waitForLoadState("networkidle");
  expect(tiles, "no tile before the click").toEqual([]);
  await page.getByTestId("show-map").click();
  await expect(page.locator(".leaflet-tile-loaded").first()).toBeVisible();
  expect(tiles.length).toBeGreaterThan(0);
  expect(tiles.every((url) => url.startsWith("https://tile.openstreetmap.org/"))).toBe(true);
});

test("the choice to see the map lasts until the page reloads, and no longer", async ({ page }) => {
  await page.goto("/?past=true&view=map");
  await page.getByTestId("show-map").click();
  await page.getByTestId("view-list").click();
  await page.getByTestId("view-map").click();
  await expect(page.getByTestId("map")).toBeVisible();
  await page.reload();
  await expect(page.getByTestId("map-gate")).toBeVisible();
});
