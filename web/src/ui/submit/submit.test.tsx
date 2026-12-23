import assert from "node:assert/strict";
import test from "node:test";
import { act } from "react";

import { ApiProblem, type Api, type SubmissionIn } from "../../api/client.ts";
import { fakeApi, render } from "../../test/app.ts";
import { prefillMessage, withPrefill } from "./prefill.ts";
import { click, fill, find, text, value, wait } from "../../test/dom.ts";

type View = Awaited<ReturnType<typeof render>>;

async function send(view: View) {
  await act(async () => {
    view.host
      .querySelector<HTMLFormElement>("form")
      ?.dispatchEvent(new window.Event("submit", { bubbles: true, cancelable: true }));
    await new Promise((resolve) => setTimeout(resolve, 30));
  });
}

async function prefill(view: View, url: string) {
  await fill(view, "prefill-url", url);
  await click(view, "prefill-read", 30);
}

/** An API that keeps what it was sent, and fails while `state.fail` holds. */
function recording() {
  const sent: SubmissionIn[] = [];
  const state = { fail: false };
  const api: Api = {
    ...fakeApi(),
    municipalities: async () => [
      { name: "Santa Cruz", district: "Ilha da Madeira", latitude: 32.7, longitude: -16.8 },
    ],
    createSubmission: async (body) => {
      if (state.fail) {
        throw new Error("bad");
      }
      sent.push(body);
      return fakeApi().createSubmission(body);
    },
  };
  return { sent, state, api };
}

/** The first year the form offers. */
function firstYear(view: View): string {
  return find<HTMLSelectElement>(view, "sub-date-year")?.options[1]?.value ?? "";
}

async function pickDate(view: View, year: string) {
  await fill(view, "sub-date-year", year, "change");
  await fill(view, "sub-date-month", "02", "change");
  await fill(view, "sub-date-day", "10", "change");
}

async function pickTown(view: View) {
  await fill(view, "sub-district", "", "change");
  await fill(view, "sub-municipality", "Sa");
  // The first wait ends the delay. The second one receives the answer.
  await wait(260);
  await wait(30);
  await click(view, "place-Santa Cruz");
}

test("the submit form marks the required fields and asks for the year first", async () => {
  const view = await render("/submit", recording().api);
  const marked = Array.from(view.host.querySelectorAll("label, legend")).filter((node) =>
    node.textContent?.includes("*"),
  ).length;
  assert.equal(marked, 4);
  assert.equal(find<HTMLSelectElement>(view, "sub-date-month")?.disabled, true);
  assert.equal(
    find(view, "sub-date")?.querySelectorAll("select")[0]?.getAttribute("data-testid"),
    "sub-date-year",
  );
  view.unmount();
});

test("a district sets the region, and a town from the list sets both", async () => {
  const view = await render("/submit", recording().api);
  await fill(view, "sub-district", "Açores", "change");
  assert.equal(value(view, "sub-region"), "azores");
  await pickTown(view);
  assert.equal(value(view, "sub-district"), "Madeira");
  assert.equal(value(view, "sub-region"), "madeira");
  view.unmount();
});

test("the form posts the date as year, month and day", async () => {
  const { sent, api } = recording();
  const view = await render("/submit", api);
  const year = firstYear(view);
  await fill(view, "sub-name", "Trail Novo");
  await pickDate(view, year);
  await fill(view, "sub-type", "road", "change");
  await pickTown(view);
  await fill(view, "sub-official", "https://example.invalid");
  await fill(view, "sub-organizer", "Clube");
  await send(view);
  assert.ok(find(view, "sub-ok"));
  const [first] = sent;
  assert.ok(first);
  assert.deepEqual(
    [first.start_date, first.district, first.municipality, first.region, first.event_type],
    [`${year}-02-10`, "Madeira", "Santa Cruz", "madeira", "road"],
  );
  view.unmount();
});

test("a submission that fails says so", async () => {
  const { state, api } = recording();
  state.fail = true;
  const view = await render("/submit", api);
  await fill(view, "sub-name", "Trail Novo");
  await pickDate(view, firstYear(view));
  await fill(view, "sub-district", "Lisboa", "change");
  await fill(view, "sub-official", "https://example.invalid");
  await send(view);
  assert.ok(find(view, "sub-error"));
  view.unmount();
});

/** A pre-fill that refuses an address with "falha" in it with `codes[0]`. */
function prefillApi(codes: string[], model = false): Api {
  return {
    ...fakeApi(),
    prefillSubmission: async (url) => {
      if (url.includes("falha")) {
        throw codes[0] === "teapot" ? new Error("x") : new ApiProblem(codes[0] ?? "");
      }
      const found = await fakeApi().prefillSubmission(url);
      return model ? { ...found, read_by: "model", start_date: "2031-05-02" } : found;
    },
  };
}

test("an address fills the form", async () => {
  const view = await render("/submit", prefillApi([]));
  assert.equal(find<HTMLButtonElement>(view, "prefill-read")?.disabled, true);
  await prefill(view, "https://example.invalid/prova");
  assert.equal(value(view, "sub-name"), "Trail da Serra");
  assert.deepEqual(
    [
      "sub-date-year",
      "sub-date-month",
      "sub-date-day",
      "sub-district",
      "sub-region",
      "sub-municipality",
      "sub-official",
    ].map((id) => value(view, id)),
    ["2027", "03", "14", "Madeira", "madeira", "Funchal", "https://example.invalid/prova"],
  );
  assert.match(text(view, "prefill-outcome"), /Confirma os dados/);
  view.unmount();
});

test("a pre-fill the model helped with says so", async () => {
  const view = await render("/submit", prefillApi([], true));
  await prefill(view, "https://example.invalid/outra");
  assert.equal(value(view, "sub-date-year"), "2031");
  assert.match(text(view, "prefill-outcome"), /modelo/);
  view.unmount();
});

const REFUSALS = [
  ["no_race", /prova futura/],
  ["rate_limited", /Demasiados/],
  ["bad_url", /https/],
  ["teapot", /abrir/],
] as const;

test("a refused pre-fill says why and keeps the form", async () => {
  const codes = [""];
  const view = await render("/submit", prefillApi(codes));
  await prefill(view, "https://example.invalid/prova");
  for (const [code, said] of REFUSALS) {
    codes[0] = code;
    await prefill(view, `https://example.invalid/falha-${code}`);
    assert.match(
      view.host.querySelector("[data-testid=prefill-outcome][role=alert]")?.textContent ?? "",
      said,
    );
  }
  assert.equal(value(view, "sub-name"), "Trail da Serra");
  view.unmount();
});

test("a pre-fill keeps what the page left blank", () => {
  const form: SubmissionIn = {
    name: "Minha",
    start_date: "",
    event_type: "road",
    sub_discipline: "",
    region: "azores",
    district: "Açores",
    municipality: "Horta",
    official_url: "",
    registration_url: "r",
    regulamento_url: "",
    guia_do_atleta_url: "",
    organizer_name: "Clube",
    notes: "",
  };
  const blank = {
    name: "",
    start_date: "",
    end_date: null,
    event_type: "",
    sub_discipline: "",
    region: "",
    district: "",
    municipality: "",
    official_url: "",
    registration_url: "",
    regulamento_url: "",
    guia_do_atleta_url: "",
    read_by: "rules",
  };
  assert.deepEqual(withPrefill(form, blank), form);
  assert.equal(withPrefill(form, { ...blank, region: "mainland" }).region, "mainland");
  assert.deepEqual(withPrefill(form, { ...blank, district: "Porto" }).district, "Porto");
  assert.equal(prefillMessage("page_unavailable"), "prefillUnavailable");
});
