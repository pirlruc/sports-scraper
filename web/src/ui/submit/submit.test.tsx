import assert from "node:assert/strict";
import test from "node:test";
import { act } from "react";

import { ApiProblem, type Api, type SubmissionIn } from "../../api/client.ts";
import { fakeApi, fillControl, render } from "../../test/app.ts";
import { prefillMessage, withPrefill } from "./prefill.ts";

type View = Awaited<ReturnType<typeof render>>;

function value(view: View, testId: string): string {
  return view.host.querySelector<HTMLInputElement>(`[data-testid="${testId}"]`)?.value ?? "";
}

async function send(view: View) {
  await act(async () => {
    view.host.querySelector<HTMLFormElement>("form")?.dispatchEvent(new window.Event("submit", { bubbles: true, cancelable: true }));
    await new Promise((resolve) => setTimeout(resolve, 30));
  });
}

async function prefill(view: View, url: string) {
  await act(async () => {
    fillControl(view.host, "[data-testid=prefill-url]", url, "input");
  });
  await act(async () => {
    view.host.querySelector<HTMLButtonElement>("[data-testid=prefill-read]")?.click();
    await new Promise((resolve) => setTimeout(resolve, 30));
  });
}

test("submit page marks the required fields and posts the date as year, month and day", async () => {
  const sent: SubmissionIn[] = [];
  let fail = false;
  const api: Api = {
    ...fakeApi(),
    municipalities: async () => [{ name: "Santa Cruz", district: "Ilha da Madeira", latitude: 32.7, longitude: -16.8 }],
    createSubmission: async (body) => {
      if (fail) {
        throw new Error("bad");
      }
      sent.push(body);
      return fakeApi().createSubmission(body);
    },
  };
  const view = await render("/submit", api);
  const marked = Array.from(view.host.querySelectorAll("label, legend")).filter((node) => node.textContent?.includes("*")).length;
  assert.equal(marked, 4);
  assert.equal(view.host.querySelector<HTMLSelectElement>("[data-testid=sub-date-month]")?.disabled, true);
  assert.equal(view.host.querySelector("[data-testid=sub-date]")?.querySelectorAll("select")[0]?.getAttribute("data-testid"), "sub-date-year");
  const year = view.host.querySelector<HTMLSelectElement>("[data-testid=sub-date-year]")?.options[1]?.value ?? "";
  await act(async () => {
    fillControl(view.host, "[data-testid=sub-name]", "Trail Novo", "input");
    fillControl(view.host, "[data-testid=sub-date-year]", year, "change");
  });
  await act(async () => {
    fillControl(view.host, "[data-testid=sub-date-month]", "02", "change");
  });
  await act(async () => {
    fillControl(view.host, "[data-testid=sub-date-day]", "10", "change");
    fillControl(view.host, "[data-testid=sub-type]", "road", "change");
    fillControl(view.host, "[data-testid=sub-district]", "Açores", "change");
  });
  assert.equal(value(view, "sub-region"), "azores");
  await act(async () => {
    fillControl(view.host, "[data-testid=sub-district]", "", "change");
    fillControl(view.host, "[data-testid=sub-municipality]", "Sa", "input");
    await new Promise((resolve) => setTimeout(resolve, 260));
  });
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 30));
  });
  await act(async () => {
    view.host.querySelector<HTMLElement>('[data-testid="place-Santa Cruz"]')?.click();
  });
  assert.equal(value(view, "sub-district"), "Madeira");
  assert.equal(value(view, "sub-region"), "madeira");
  await act(async () => {
    fillControl(view.host, "[data-testid=sub-official]", "https://example.invalid", "input");
    fillControl(view.host, "[data-testid=sub-organizer]", "Clube", "input");
  });
  await send(view);
  assert.ok(view.host.querySelector("[data-testid=sub-ok]"));
  assert.deepEqual(
    [sent[0]?.start_date, sent[0]?.district, sent[0]?.municipality, sent[0]?.region, sent[0]?.event_type],
    [`${year}-02-10`, "Madeira", "Santa Cruz", "madeira", "road"],
  );
  fail = true;
  await send(view);
  assert.ok(view.host.querySelector("[data-testid=sub-error]"));
  view.unmount();
});

test("an address fills the form, and a refusal says why", async () => {
  const codes = ["no_race", "rate_limited", "bad_url", "", "teapot"];
  let model = false;
  const api: Api = {
    ...fakeApi(),
    prefillSubmission: async (url) => {
      if (url.includes("falha")) {
        throw codes[0] === "teapot" ? new Error("x") : new ApiProblem(codes[0] ?? "");
      }
      const found = await fakeApi().prefillSubmission(url);
      return model ? { ...found, read_by: "model", start_date: "2031-05-02" } : found;
    },
  };
  const view = await render("/submit", api);
  assert.equal(view.host.querySelector<HTMLButtonElement>("[data-testid=prefill-read]")?.disabled, true);
  await prefill(view, "https://example.invalid/prova");
  assert.equal(value(view, "sub-name"), "Trail da Serra");
  assert.deepEqual(
    ["sub-date-year", "sub-date-month", "sub-date-day", "sub-district", "sub-region", "sub-municipality", "sub-official"].map((id) => value(view, id)),
    ["2027", "03", "14", "Madeira", "madeira", "Funchal", "https://example.invalid/prova"],
  );
  assert.match(view.host.querySelector("[data-testid=prefill-outcome]")?.textContent ?? "", /Confirma os dados/);
  model = true;
  await prefill(view, "https://example.invalid/outra");
  assert.equal(value(view, "sub-date-year"), "2031");
  assert.match(view.host.querySelector("[data-testid=prefill-outcome]")?.textContent ?? "", /modelo/);
  const shown: string[] = [];
  for (const code of ["no_race", "rate_limited", "bad_url", "teapot"]) {
    codes[0] = code;
    await prefill(view, `https://example.invalid/falha-${code}`);
    shown.push(view.host.querySelector("[data-testid=prefill-outcome][role=alert]")?.textContent ?? "");
  }
  assert.match(shown[0] ?? "", /prova futura/);
  assert.match(shown[1] ?? "", /Demasiados/);
  assert.match(shown[2] ?? "", /https/);
  assert.match(shown[3] ?? "", /abrir/);
  assert.equal(value(view, "sub-name"), "Trail da Serra");
  view.unmount();
});

test("a pre-fill keeps what the page left blank", () => {
  const form: SubmissionIn = {
    name: "Minha", start_date: "", event_type: "road", sub_discipline: "", region: "azores", district: "Açores",
    municipality: "Horta", official_url: "", registration_url: "r", regulamento_url: "", guia_do_atleta_url: "",
    organizer_name: "Clube", notes: "",
  };
  const blank = {
    name: "", start_date: "", end_date: null, event_type: "", sub_discipline: "", region: "", district: "",
    municipality: "", official_url: "", registration_url: "", regulamento_url: "", guia_do_atleta_url: "", read_by: "rules",
  };
  assert.deepEqual(withPrefill(form, blank), form);
  assert.equal(withPrefill(form, { ...blank, region: "mainland" }).region, "mainland");
  assert.deepEqual(withPrefill(form, { ...blank, district: "Porto" }).district, "Porto");
  assert.equal(prefillMessage("page_unavailable"), "prefillUnavailable");
});
