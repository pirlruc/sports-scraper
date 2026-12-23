import assert from "node:assert/strict";
import test from "node:test";
import { act } from "react";

import type { Api } from "../../api/client.ts";
import type { EventQuery } from "../../filters.ts";
import { event, fakeApi, fillControl, page, render } from "../../test/app.ts";
import { text } from "../../test/dom.ts";

function recording(answer?: Api["events"]): { api: Api; seen: EventQuery[] } {
  const seen: EventQuery[] = [];
  return {
    seen,
    api: {
      ...fakeApi(),
      events: async (query) => {
        seen.push(query);
        return answer ? answer(query) : page([event]);
      },
    },
  };
}

async function wait(ms: number): Promise<void> {
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, ms));
  });
}

function control(host: ParentNode, id: string): HTMLInputElement {
  const field = host.querySelector<HTMLInputElement>(`[data-testid=${id}]`);
  assert.ok(field, id);
  return field;
}

test("an unset largest distance rests at the far end and a drag sends one request", async () => {
  const { api, seen } = recording();
  const view = await render("/", api);
  const slider = control(view.host, "slider-max-km");
  assert.equal(slider.value, "200");
  assert.equal(slider.getAttribute("aria-valuetext"), "Sem limite");
  assert.equal(control(view.host, "max-km").placeholder, "200 km");
  for (const value of ["120", "80", "42"]) {
    await act(async () => fillControl(view.host, "[data-testid=slider-max-km]", value, "input"));
  }
  assert.equal(seen.length, 1);
  await wait(300);
  assert.equal(seen.length, 2);
  assert.equal(seen.at(-1)?.max_distance_km, 42);
  await act(async () => fillControl(view.host, "[data-testid=slider-max-km]", "200", "input"));
  await wait(300);
  assert.equal(seen.at(-1)?.max_distance_km, undefined);
  view.unmount();
});

test("a filter that settles after a race was opened does not bring the list back", async () => {
  const { api, seen } = recording();
  const view = await render("/", api);
  const before = window.location.pathname;
  await act(async () => fillControl(view.host, "[data-testid=slider-max-km]", "42", "input"));
  window.history.pushState(null, "", "/events/outra-prova");
  await wait(300);
  assert.equal(seen.length, 1);
  window.history.replaceState(null, "", before);
  view.unmount();
});

test("a typed limit that crosses the other one settles when the field is left", async () => {
  const { api, seen } = recording();
  const view = await render("/?min_distance_km=10", api);
  await act(async () => fillControl(view.host, "[data-testid=max-km]", "5", "input"));
  await wait(300);
  assert.equal(seen.length, 1);
  assert.equal(control(view.host, "max-km").value, "5");
  await act(async () =>
    control(view.host, "max-km").dispatchEvent(
      new window.FocusEvent("focusout", { bubbles: true }),
    ),
  );
  await wait(50);
  assert.equal(control(view.host, "max-km").value, "10");
  assert.equal(seen.at(-1)?.max_distance_km, 10);
  await act(async () =>
    control(view.host, "max-km").dispatchEvent(
      new window.FocusEvent("focusout", { bubbles: true }),
    ),
  );
  assert.equal(seen.length, 2);
  await act(async () => fillControl(view.host, "[data-testid=price-max]", "-4", "input"));
  await wait(300);
  assert.equal(seen.at(-1)?.price_max_eur, undefined);
  view.unmount();
});

test("the month clears with the filters, and a modality drops a distance group it lacks", async () => {
  const { api, seen } = recording();
  const view = await render(
    "/?date_from=2026-06-01&date_to=2026-06-30&distance_bucket=ultra_trail",
    api,
  );
  assert.equal(control(view.host, "period-year").value, "2026");
  assert.equal(control(view.host, "period-month").value, "06");
  await act(async () =>
    view.host.querySelector<HTMLButtonElement>("[data-testid=tab-road]")?.click(),
  );
  assert.equal(seen.at(-1)?.distance_bucket, undefined);
  await act(async () =>
    view.host.querySelector<HTMLButtonElement>("[data-testid=clear-filters]")?.click(),
  );
  assert.equal(control(view.host, "period-year").value, "");
  assert.ok(control(view.host, "period-month").disabled);
  view.unmount();
});

test("a year alone covers the whole year, and a month narrows it", async () => {
  const { api, seen } = recording();
  const view = await render("/", api);
  await act(async () => fillControl(view.host, "[data-testid=period-year]", "2027", "change"));
  assert.deepEqual([seen.at(-1)?.date_from, seen.at(-1)?.date_to], ["2027-01-01", "2027-12-31"]);
  assert.match(text(view, "active-filters"), /2027/);
  await act(async () => fillControl(view.host, "[data-testid=period-month]", "02", "change"));
  assert.deepEqual([seen.at(-1)?.date_from, seen.at(-1)?.date_to], ["2027-02-01", "2027-02-28"]);
  await act(async () => fillControl(view.host, "[data-testid=period-year]", "", "change"));
  assert.equal(seen.at(-1)?.date_to, undefined);
  view.unmount();
});

test("a shared map link loads no tile before the reader asks for the map", async () => {
  const view = await render("/?view=map");
  assert.ok(view.host.querySelector("[data-testid=map-gate]"));
  assert.equal(view.host.querySelector("[data-testid=map]"), null);
  assert.equal(view.host.querySelector(".leaflet-map-pane"), null);
  assert.equal(view.host.querySelector("[data-testid=whole-region]"), null);
  assert.equal(text(view, "concelho-Sintra"), "Sintra 1");
  await act(async () =>
    view.host.querySelector<HTMLButtonElement>("[data-testid=show-map]")?.click(),
  );
  assert.ok(view.host.querySelector(".leaflet-map-pane"));
  view.unmount();
});

test("the map is not asked for again in the same session", async () => {
  const view = await render("/?view=map");
  assert.equal(view.host.querySelector("[data-testid=map-gate]"), null);
  assert.ok(view.host.querySelector(".leaflet-map-pane"));
  view.unmount();
});

test("the map reads every page and keeps its element when the races change", async () => {
  const { api, seen } = recording(async (query) =>
    query.cursor
      ? page(
          [
            {
              ...event,
              id: "2",
              slug: "lagoa",
              municipality: "Lagoa",
              region: "azores",
              latitude: 37.7,
              longitude: -25.5,
            },
          ],
          null,
          3,
        )
      : page(
          [
            event,
            {
              ...event,
              id: "3",
              slug: "algarve",
              municipality: "Lagoa",
              latitude: 37.1,
              longitude: -8.4,
            },
          ],
          "next",
          3,
        ),
  );
  const view = await render("/?view=map", api);
  await wait(50);
  assert.equal(seen[0]?.limit, 200);
  assert.equal(seen[1]?.cursor, "next");
  assert.equal(view.host.querySelector("[data-testid=load-more]"), null);
  const pane = view.host.querySelector(".leaflet-map-pane");
  assert.ok(pane);
  await act(async () =>
    view.host.querySelector<HTMLButtonElement>('[data-testid="concelho-Lagoa (Açores)"]')?.click(),
  );
  assert.match(view.host.querySelector(".leaflet-popup")?.textContent ?? "", /Lagoa \(1\)/);
  await act(async () =>
    view.host.querySelector<HTMLButtonElement>("[data-testid=tab-trail]")?.click(),
  );
  await wait(50);
  assert.equal(view.host.querySelector(".leaflet-map-pane"), pane);
  await act(async () =>
    view.host.querySelector<HTMLButtonElement>("[data-testid=concelho-Sintra]")?.click(),
  );
  await act(async () => view.host.querySelector<HTMLAnchorElement>(".leaflet-popup a")?.click());
  await wait(50);
  assert.ok(view.host.querySelector("[data-testid=detail]"));
  view.unmount();
});
