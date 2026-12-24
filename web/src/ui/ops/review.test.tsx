import assert from "node:assert/strict";
import test from "node:test";

import type { Api } from "../../api/client.ts";
import { clearOperatorKey } from "../../session.ts";
import { fakeApi, render } from "../../test/app.ts";
import { attr, find, text, unlock } from "../../test/dom.ts";

async function unlocked(api: Api) {
  clearOperatorKey();
  const view = await render("/ops/rever", api);
  await unlock(view);
  return view;
}

const ROW = {
  id: "1",
  slug: "serra",
  name: "Trail da Serra",
  start_date: "2027-06-14",
  municipality: "Sintra",
  model: "",
};

function reviewApi(): Api {
  return {
    ...fakeApi(),
    reviewList: async () => ({
      items: [
        { ...ROW, missing: ["prices", "start_place", "something new"] },
        {
          ...ROW,
          id: "2",
          slug: "lida",
          name: "Lida",
          municipality: "",
          missing: [],
          model: "gemini-test",
        },
      ],
      total: 2,
    }),
  };
}

test("the races to review are counted and say what they lack", async () => {
  const view = await unlocked(reviewApi());
  assert.match(
    find(view, "ops-review")?.querySelector("h2")?.textContent ?? "",
    /Provas a rever \(2\)/,
  );
  assert.match(
    text(view, "review-serra"),
    /Trail da Serra.*Sintra.*Sem preços.*Sem local de encontro.*Abrir.*Corrigir/,
  );
  assert.doesNotMatch(text(view, "ops-review"), /something new/);
  clearOperatorKey();
  view.unmount();
});

test("a race a model read says which model, and links to the edit form", async () => {
  const view = await unlocked(reviewApi());
  assert.equal(text(view, "review-model-lida"), "Lido por gemini-test");
  assert.equal(attr(view, "review-fix-lida", "href"), "/events/lida/editar");
  clearOperatorKey();
  view.unmount();
});

test("an empty list says so", async () => {
  const view = await unlocked(fakeApi());
  assert.match(text(view, "ops-review"), /Nada por rever/);
  clearOperatorKey();
  view.unmount();
});

test("a failed list says so", async () => {
  const view = await unlocked({
    ...fakeApi(),
    reviewList: () => Promise.reject(new Error("down")),
  });
  assert.match(
    find(view, "ops-review")?.querySelector("[role=alert]")?.textContent ?? "",
    /Não foi possível/,
  );
  clearOperatorKey();
  view.unmount();
});
