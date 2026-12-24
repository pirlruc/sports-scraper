import { expect, expectAccessible, test } from "./fixtures.ts";

const SLUG = "trail-da-serra-ficticia-2026-sintra";
// The key of the throwaway stack that the gate starts.
const KEY = process.env.API_KEY ?? "test-api-key-0123456789ab";

// The wrong key is answered with 401 on purpose, and the browser logs it.
test.use({ expectedErrors: [/status of 401/] });

test("the operator corrects a race, and the field is locked", async ({ page }) => {
  const { id } = (await (await page.request.get(`/api/v1/events/${SLUG}`)).json()) as {
    id: string;
  };
  await page.goto(`/events/${id}/editar`);
  await expect(page.getByTestId("edit-form")).toBeHidden();
  await page.getByTestId("ops-key-input").fill("not-the-operator-key");
  await page.getByTestId("ops-unlock").click();
  await expect(page.getByTestId("edit-refused")).toBeVisible();
  await expect(page.getByTestId("ops-key-input"), "a refused key is forgotten").toHaveValue("");
  await page.getByTestId("ops-key-input").fill(KEY);
  await page.getByTestId("ops-unlock").click();

  await expect(page.getByTestId("edit-form")).toBeVisible();
  await expect(page.getByTestId("analysis"), "no model is configured").toHaveCount(0);
  await expect(page.getByTestId("edit-save")).toBeDisabled();
  // Unique, without a run of digits that the personal-data guard reads as a phone number.
  await page
    .getByTestId("edit-bib_pickup_info")
    .fill(`No pavilhão, versão ${Date.now().toString(36)}`);
  await page.getByTestId("edit-save").click();
  await expect(page.getByTestId("edit-note")).toHaveText("Alterações guardadas.");
  await expect(page.getByTestId("lock-bib_pickup_info")).toBeVisible();

  const circuit = `Circuito ${Date.now().toString(36)}`;
  await page.getByTestId("edit-circuits").fill(`${circuit}\n`);
  await page.getByTestId("edit-save").click();
  await expect(page.getByTestId("lock-circuits")).toBeVisible();
  await expect(page.getByTestId("edit-circuits")).toHaveValue(circuit);
  const after = (await (await page.request.get(`/api/v1/events/${SLUG}`)).json()) as {
    circuits: string[];
  };
  expect(after.circuits).toEqual([circuit]);

  await expectAccessible(page, "the edit page");
  const spill = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  expect(spill).toBeLessThanOrEqual(0);
});
