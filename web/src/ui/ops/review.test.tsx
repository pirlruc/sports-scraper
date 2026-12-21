import assert from "node:assert/strict";
import test from "node:test";
import { act } from "react";

import type { Api } from "../../api/client.ts";
import { clearOperatorKey } from "../../session.ts";
import { fakeApi, fillControl, render } from "../../test/app.ts";

async function unlocked(api: Api) {
  clearOperatorKey();
  const view = await render("/ops", api);
  await act(async () => fillControl(view.host, "[data-testid=ops-key-input]", "good", "input"));
  await act(async () => {
    view.host.querySelector<HTMLButtonElement>("[data-testid=ops-unlock]")?.click();
  });
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 20));
  });
  return view;
}

test("the races to review say what they lack and link to the edit form", async () => {
  const row = { id: "1", slug: "serra", name: "Trail da Serra", start_date: "2027-06-14", municipality: "Sintra", model: "" };
  const view = await unlocked({
    ...fakeApi(),
    reviewList: async () => ({
      items: [
        { ...row, missing: ["prices", "start_place", "something new"] },
        { ...row, id: "2", slug: "lida", name: "Lida", municipality: "", missing: [], model: "gemini-test" },
      ],
      total: 2,
    }),
  });
  const panel = view.host.querySelector("[data-testid=ops-review]");
  assert.match(panel?.querySelector("h2")?.textContent ?? "", /Rever \(2\)/);
  assert.match(panel?.querySelector("[data-testid=review-serra]")?.textContent ?? "", /Trail da Serra.*Sintra.*Sem preços.*Sem local de encontro.*Abrir.*Corrigir/);
  assert.doesNotMatch(panel?.textContent ?? "", /something new/);
  assert.equal(panel?.querySelector("[data-testid=review-model-lida]")?.textContent, "Lido por gemini-test");
  assert.equal(panel?.querySelector("[data-testid=review-fix-lida]")?.getAttribute("href"), "/events/lida/editar");
  clearOperatorKey();
  view.unmount();
});

test("an empty or failed list says so", async () => {
  const empty = await unlocked(fakeApi());
  assert.match(empty.host.querySelector("[data-testid=ops-review]")?.textContent ?? "", /Nada por rever/);
  empty.unmount();
  const failed = await unlocked({ ...fakeApi(), reviewList: () => Promise.reject(new Error("down")) });
  assert.match(failed.host.querySelector("[data-testid=ops-review] [role=alert]")?.textContent ?? "", /Não foi possível/);
  clearOperatorKey();
  failed.unmount();
});
