import assert from "node:assert/strict";
import test, { beforeEach } from "node:test";
import { act } from "react";

import { ApiProblem, type Api } from "../../api/client.ts";
import type { EventEdit } from "../../edit.ts";
import { clearOperatorKey, refuseOperatorKey, setOperatorKey } from "../../session.ts";
import { editable, fakeApi, fillControl, render } from "../../test/app.ts";

type View = Awaited<ReturnType<typeof render>>;

const PATH = "/events/serra/editar";

beforeEach(() => setOperatorKey("chave"));

function find(view: View, testId: string): HTMLInputElement | null {
  return view.host.querySelector<HTMLInputElement>(`[data-testid="${testId}"]`);
}

function text(view: View, testId: string): string {
  return find(view, testId)?.textContent ?? "";
}

async function settle(change: () => void) {
  await act(async () => change());
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 20));
  });
}

async function click(view: View, testId: string) {
  await settle(() => find(view, testId)?.click());
}

async function type(
  view: View,
  testId: string,
  value: string,
  eventName: "input" | "change" = "input",
) {
  await settle(() => fillControl(view.host, `[data-testid="${testId}"]`, value, eventName));
}

/** An API that keeps what it was sent. */
function recorder(more: Partial<Api> = {}) {
  const sent: EventEdit[] = [];
  const api: Api = {
    ...fakeApi(),
    editEvent: async (_key, _id, body) => {
      sent.push(body);
      return {
        ...editable,
        facts: { ...editable.facts, name: body.facts?.name ?? editable.facts.name },
      };
    },
    ...more,
  };
  return { sent, api };
}

/** The first distance of the first edit that was sent. */
function firstRow(sent: readonly EventEdit[]): NonNullable<EventEdit["distances"]>[number] {
  const row = sent[0]?.distances?.[0];
  assert.ok(row, "no distance was sent");
  return row;
}

async function submit(view: View) {
  await settle(() => {
    find(view, "edit-form")?.dispatchEvent(
      new window.Event("submit", { bubbles: true, cancelable: true }),
    );
  });
}

test("the page asks for the key, and says when it is refused", async () => {
  clearOperatorKey();
  // The client forgets a key that the API answers with 401.
  const refused = async () => {
    refuseOperatorKey();
    return Promise.reject(new ApiProblem("unauthorized", 401));
  };
  const view = await render(PATH, { ...fakeApi(), editableEvent: refused });
  assert.equal(find(view, "edit-form"), null);
  await type(view, "ops-key-input", "errada");
  await click(view, "ops-unlock");
  assert.match(text(view, "edit-refused"), /não foi aceite/);
  view.unmount();
});

test("another failure can be tried again", async () => {
  let broken = true;
  const view = await render(PATH, {
    ...fakeApi(),
    editableEvent: async () => (broken ? Promise.reject(new ApiProblem("")) : editable),
  });
  assert.ok(find(view, "edit-error"));
  broken = false;
  await click(view, "retry-button");
  assert.ok(find(view, "edit-form"));
  view.unmount();
});

test("only the changed facts are saved, and the page says so", async () => {
  const { sent, api } = recorder();
  const view = await render(PATH, api);
  await submit(view);
  assert.equal(sent.length, 0);
  assert.equal(find(view, "edit-save")?.disabled, true);
  await type(view, "edit-name", "Outra");
  await type(view, "edit-edition_number", "7");
  await type(view, "edit-end_date", "");
  await type(view, "edit-event_type", "road", "change");
  await type(view, "edit-has_pacers", "yes", "change");
  await type(view, "edit-bib_pickup_info", "Na véspera.");
  await click(view, "edit-has_showers");
  assert.match(text(view, "edit-note"), /por guardar/);
  await submit(view);
  assert.deepEqual(sent[0]?.facts, {
    name: "Outra",
    edition_number: 7,
    end_date: null,
    event_type: "road",
    has_pacers: true,
    bib_pickup_info: "Na véspera.",
    has_showers: true,
  });
  assert.match(text(view, "edit-note"), /guardadas/);
  assert.equal(find(view, "edit-name")?.value, "Outra");
  view.unmount();
});

test("a locked value can be released, and the release undone", async () => {
  const { sent, api } = recorder();
  const view = await render(PATH, api);
  assert.equal(find(view, "lock-name"), null);
  await click(view, "lock-district");
  await click(view, "lock-district");
  assert.equal(find(view, "edit-save")?.disabled, true);
  await click(view, "lock-municipality");
  await click(view, "distance-d-lock");
  await submit(view);
  assert.deepEqual(sent[0]?.unlock, ["place"]);
  assert.equal(sent[0]?.distances?.[0]?.unlock, true);
  view.unmount();
});

test("a distance is corrected with its phases", async () => {
  const { sent, api } = recorder();
  const view = await render(PATH, api);
  await type(view, "distance-d-distance_km", "19.5");
  await type(view, "distance-d-start", "2027-06-14T09:00");
  await click(view, "distance-d-phase-0-remove");
  // The phase that moved up shows its own price, not the one of the removed phase.
  assert.equal(find(view, "distance-d-phase-0-price_cents")?.value, "15");
  await type(view, "distance-d-phase-0-price_cents", "17,5");
  await type(view, "distance-d-phase-0-insurance_cents", "2");
  await type(view, "distance-d-phase-0-closes_at", "2027-06-02T23:59:59");
  await type(view, "distance-d-phase-0-closes_at", "");
  await submit(view);
  const row = firstRow(sent);
  assert.deepEqual(row.facts, { distance_km: 19.5, start_datetime: "2027-06-14T08:00:00.000Z" });
  assert.deepEqual(row.phases, [
    {
      phase_name: "Fase 2",
      opens_at: "2027-05-01T00:00:00Z",
      closes_at: "2027-06-02T22:59:59.000Z",
      price_cents: 1750,
      federated_price_cents: null,
      insurance_cents: 200,
    },
  ]);
  view.unmount();
});

test("a distance and a phase can be added, and a new one taken away", async () => {
  const { sent, api } = recorder();
  const view = await render(PATH, api);
  const fresh = () =>
    Array.from(view.host.querySelectorAll<HTMLElement>("details")).at(-1)?.dataset["testid"] ?? "";
  await click(view, "add-distance");
  await click(view, `${fresh()}-remove`);
  assert.equal(view.host.querySelectorAll("details").length, 1);
  await click(view, "add-distance");
  await type(view, `${fresh()}-name`, "Caminhada");
  await click(view, `${fresh()}-add-phase`);
  await type(view, `${fresh()}-phase-0-name`, "Única");
  await submit(view);
  const row = firstRow(sent);
  assert.equal(row.id, null);
  assert.deepEqual([row.facts?.name, row.phases?.[0]?.phase_name], ["Caminhada", "Única"]);
  view.unmount();
});

test("a refused edit says why and keeps what was typed", async () => {
  const { api } = recorder({ editEvent: async () => Promise.reject(new ApiProblem("event_busy")) });
  const view = await render(PATH, api);
  await type(view, "edit-name", "Outra");
  await submit(view);
  assert.match(text(view, "edit-problem"), /sincronização/);
  assert.equal(find(view, "edit-name")?.value, "Outra");
  view.unmount();
});

test("a closed distance opens when one of its values is refused", async () => {
  const view = await render(PATH, fakeApi());
  const field = find(view, "distance-d-name");
  await settle(() => field?.dispatchEvent(new window.Event("invalid", { cancelable: true })));
  assert.ok(field?.closest("details")?.hasAttribute("open"));
  view.unmount();
});

test("circuits are typed one per line", async () => {
  const { sent, api } = recorder();
  const view = await render(PATH, api);
  assert.equal(find(view, "edit-circuits")?.value, "Circuito A");
  await type(view, "edit-circuits", "Circuito A\n");
  assert.equal(find(view, "edit-circuits")?.value, "Circuito A\n", "a new line can be begun");
  assert.equal(find(view, "edit-save")?.disabled, true);
  await type(view, "edit-circuits", "Circuito A\nLiga B");
  await submit(view);
  assert.deepEqual(sent[0]?.facts, { circuits: ["Circuito A", "Liga B"] });
  view.unmount();
});

test("without a model there is no analysis", async () => {
  const view = await render(PATH, fakeApi());
  assert.ok(find(view, "edit-form"));
  assert.equal(find(view, "analysis"), null);
  view.unmount();
});

const PROPOSAL: EventEdit = {
  facts: { event_type: "road", has_chip_timing: true, edition_number: 7, circuits: ["A", "B"] },
  distances: [
    { id: "d", facts: { cutoff_minutes: 240 } },
    {
      facts: { name: "Caminhada", distance_km: 5 },
      phases: [{ phase_name: "Única", closes_at: "2027-05-01T22:59:59Z", price_cents: 500 }],
    },
  ],
};

test("ticked proposals go to the form, and only saving stores them", async () => {
  const asked: (File | null)[] = [];
  const { sent, api } = recorder({
    capabilities: async () => ({ analysis: true }),
    analyseEvent: async (_key, _id, file) => {
      asked.push(file);
      return {
        model: "m",
        truncated: true,
        proposal: PROPOSAL,
        evidence: { event_type: "corrida de estrada" },
        distance_evidence: ["", "Caminhada de 5 km"],
      };
    },
  });
  const view = await render(PATH, api);
  await click(view, "analysis-read-link");
  assert.deepEqual(asked, [null]);
  assert.ok(find(view, "analysis-truncated"));
  assert.match(text(view, "analysis"), /Trail → Estrada/);
  assert.match(text(view, "analysis"), /Nova distância: Caminhada/);
  assert.match(text(view, "analysis"), /Circuito A → A, B/);
  assert.equal(find(view, "quote-event_type")?.textContent, "corrida de estrada");
  assert.equal(find(view, "quote-distance-1")?.textContent, "Caminhada de 5 km");
  assert.equal(find(view, "quote-distance-0"), null);
  await click(view, "accept-edition_number");
  await click(view, "accept-edition_number");
  await click(view, "accept-event_type");
  await click(view, "accept-distance-1");
  await click(view, "analysis-accept");
  assert.equal(sent.length, 0);
  assert.equal(find(view, "edit-event_type")?.value, "road");
  await submit(view);
  assert.deepEqual(sent[0]?.facts, { event_type: "road" });
  assert.equal(sent[0]?.distances?.length, 1);
  view.unmount();
});

test("an uploaded file is read, and an empty answer is said", async () => {
  const asked: (File | null)[] = [];
  const view = await render(PATH, {
    ...fakeApi(),
    capabilities: async () => ({ analysis: true }),
    analyseEvent: async (_key, _id, file) => {
      asked.push(file);
      return { model: "m", truncated: false, proposal: {}, evidence: {}, distance_evidence: [] };
    },
  });
  const input = find(view, "analysis-file");
  const file = new File(["%PDF"], "r.pdf", { type: "application/pdf" });
  Object.defineProperty(input, "files", { value: [file] });
  await settle(() => input?.dispatchEvent(new window.Event("change", { bubbles: true })));
  await click(view, "analysis-read-file");
  assert.deepEqual(asked, [file]);
  assert.match(text(view, "analysis-status"), /não acrescenta/);
  view.unmount();
});

test("a failed analysis says why", async () => {
  const codes = ["no_text", "something_new"];
  const view = await render(PATH, {
    ...fakeApi(),
    capabilities: async () => ({ analysis: true }),
    analyseEvent: async () => Promise.reject(new ApiProblem(codes.shift() ?? "")),
  });
  await click(view, "analysis-read-link");
  assert.match(text(view, "analysis-problem"), /digitalização/);
  await click(view, "analysis-read-link");
  assert.match(text(view, "analysis-problem"), /Confirma os valores/);
  view.unmount();
});

test("the race page leads an operator to the form", async () => {
  const view = await render("/events/serra", fakeApi());
  assert.equal(find(view, "edit-race")?.getAttribute("href"), "/events/serra/editar");
  view.unmount();
  clearOperatorKey();
  const visitor = await render("/events/serra", fakeApi());
  assert.equal(find(visitor, "edit-race"), null);
  visitor.unmount();
});
