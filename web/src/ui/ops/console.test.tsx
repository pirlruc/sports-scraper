import assert from "node:assert/strict";
import test from "node:test";

import { ApiProblem, type Api } from "../../api/client.ts";
import { clearOperatorKey } from "../../session.ts";
import { fakeApi, models, render } from "../../test/app.ts";
import { attr, click, fill, find, has, text, unlock, value } from "../../test/dom.ts";

async function unlocked(path: string, api: Api = fakeApi()) {
  clearOperatorKey();
  const view = await render(path, api);
  await unlock(view);
  return {
    ...view,
    end() {
      clearOperatorKey();
      view.unmount();
    },
  };
}

test("without a key, every tab shows only the key form and the public state", async () => {
  clearOperatorKey();
  for (const path of ["/ops", "/ops/rever", "/ops/recolha", "/ops/modelos"]) {
    const view = await render(path);
    assert.ok(has(view, "ops-key-input"), path);
    assert.ok(has(view, "ops-health"), path);
    assert.equal(has(view, "ops-tab-rever"), false, path);
    view.unmount();
  }
});

test("a tab that does not exist is a page that does not exist", async () => {
  const view = await render("/ops/outra");
  assert.equal(has(view, "ops-page"), false);
  view.unmount();
});

test("the summary counts what waits and links to it", async () => {
  const view = await unlocked("/ops", {
    ...fakeApi(),
    reviewList: async () => ({ items: [], total: 4 }),
  });
  assert.equal(attr(view, "ops-tab-resumo", "aria-current"), "page");
  assert.equal(text(view, "ops-waiting"), "5");
  assert.match(text(view, "ops-summary-waiting"), /1Submissões4Provas a rever/);
  assert.match(text(view, "ops-summary-failures"), /Sem falhas recentes/);
  assert.ok(has(view, "ops-health"));
  await click(view, "ops-tab-rever");
  assert.ok(has(view, "ops-submissions"));
  assert.ok(has(view, "ops-duplicates"));
  assert.ok(has(view, "ops-review"));
  view.end();
});

test("nothing waiting is said, and the last failures are listed", async () => {
  const [job] = await fakeApi().adminJobs("");
  const [run] = await fakeApi().adminRuns("");
  assert.ok(job && run);
  const view = await unlocked("/ops", {
    ...fakeApi(),
    adminSubmissions: async () => [],
    adminJobs: async () => [{ ...job, status: "error", error: "worker stopped" }],
    adminRuns: async () => [{ ...run, status: "failed", error_summary: "HTTP 503" }, run],
  });
  assert.match(text(view, "ops-summary-waiting"), /Nada à espera/);
  assert.equal(has(view, "ops-waiting"), false);
  assert.match(text(view, "ops-summary-failures"), /worker stopped.*HTTP 503/);
  await click(view, "ops-tab-rever");
  assert.match(text(view, "ops-page"), /Nenhuma submissão/);
  view.end();
});

test("the models tab says where each model and key come from", async () => {
  const view = await unlocked("/ops/modelos");
  assert.match(text(view, "state-worker"), /^ProntoHoje: 7\/100Escolhido aquiChave de API: /);
  assert.match(text(view, "state-analysis"), /^ProntoHoje: 0\/20Do ficheiro \.env$/);
  assert.match(text(view, "state-prefill"), /^Sem chaveHoje: 0\/10$/);
  assert.match(text(view, "model-analysis"), /não pode ser lida.*endereço próprio/);
  assert.match(attr(view, "key-worker", "placeholder"), /Guardada/);
  assert.match(attr(view, "key-analysis", "placeholder"), /\.env/);
  assert.match(attr(view, "key-prefill", "placeholder"), /Obrigatória/);
  assert.equal(find<HTMLButtonElement>(view, "test-prefill")?.disabled, true);
  assert.equal(has(view, "reset-prefill"), false);
  view.end();
});

test("a new provider takes its own model and key, and the key field is empty after", async () => {
  const sent: unknown[] = [];
  const view = await unlocked("/ops/modelos", {
    ...fakeApi(),
    chooseModel: async (_key, use, body) => {
      sent.push([use, body]);
      return models;
    },
  });
  await fill(view, "key-worker", "typed-for-gemini");
  await fill(view, "provider-worker", "anthropic", "change");
  assert.equal(value(view, "model-name-worker"), "claude-a");
  assert.equal(value(view, "key-worker"), "", "a key never moves to another provider");
  assert.match(attr(view, "key-worker", "placeholder"), /Obrigatória/);
  await fill(view, "key-worker", " fictional-key ");
  await fill(view, "budget-worker", "50");
  await click(view, "save-worker");
  assert.deepEqual(sent, [
    [
      "worker",
      { provider: "anthropic", model: "claude-a", daily_budget: 50, api_key: "fictional-key" },
    ],
  ]);
  assert.equal(value(view, "key-worker"), "");
  assert.equal(text(view, "note-worker"), "Guardado.");
  await fill(view, "model-name-worker", "gemini-b");
  await click(view, "save-worker");
  assert.deepEqual(sent[1], [
    "worker",
    { provider: "gemini", model: "gemini-b", daily_budget: 100 },
  ]);
  view.end();
});

test("a test says how long the model took, and why it failed", async () => {
  let broken = false;
  const view = await unlocked("/ops/modelos", {
    ...fakeApi(),
    testModel: () =>
      broken
        ? Promise.reject(new ApiProblem("llm_budget", 429))
        : Promise.resolve({ model: "gemini-a", milliseconds: 812 }),
  });
  await click(view, "test-worker");
  assert.equal(text(view, "note-worker"), "gemini-a: respondeu em 812 ms.");
  broken = true;
  await click(view, "test-worker");
  assert.match(text(view, "problem-worker"), /limite diário/);
  assert.equal(text(view, "note-worker"), "");
  view.end();
});

test("a reset asks twice before it deletes the key", async () => {
  const uses: string[] = [];
  const view = await unlocked("/ops/modelos", {
    ...fakeApi(),
    resetModel: async (_key, use) => {
      uses.push(use);
      return models;
    },
  });
  await click(view, "reset-worker");
  assert.deepEqual(uses, []);
  assert.match(text(view, "reset-worker"), /Apagar a escolha/);
  await click(view, "reset-worker");
  assert.deepEqual(uses, ["worker"]);
  view.end();
});

test("a server that cannot store keys says so and has no key field", async () => {
  const view = await unlocked("/ops/modelos", {
    ...fakeApi(),
    models: async () => ({ ...models, can_store_keys: false }),
  });
  assert.ok(has(view, "models-no-vault"));
  assert.equal(has(view, "key-worker"), false);
  view.end();
});

test("models that cannot be read can be asked again", async () => {
  let broken = true;
  const view = await unlocked("/ops/modelos", {
    ...fakeApi(),
    models: () => (broken ? Promise.reject(new Error("down")) : Promise.resolve(models)),
  });
  assert.ok(has(view, "models-error"));
  broken = false;
  await click(view, "retry-button");
  assert.ok(has(view, "model-worker"));
  view.end();
});
