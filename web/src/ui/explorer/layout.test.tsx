import assert from "node:assert/strict";
import test from "node:test";
import { act } from "react";

import type { Api, EventSummary } from "../../api/client.ts";
import { event, fakeApi, fillControl, page, render } from "../../test/app.ts";

type View = Awaited<ReturnType<typeof render>>;

const PLACES = [
  { name: "Lagoa", district: "Faro", latitude: 37.1, longitude: -8.4 },
  { name: "Lagos", district: "Faro", latitude: 37.1, longitude: -8.7 },
];

function get<Kind extends HTMLElement = HTMLElement>(view: View, testId: string): Kind | null {
  return view.host.querySelector<Kind>(`[data-testid="${testId}"]`);
}

async function wait(ms: number) {
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, ms));
  });
}

async function click(view: View, testId: string) {
  await act(async () => get(view, testId)?.click());
}

async function press(view: View, key: string) {
  await act(async () => {
    get(view, "municipality")?.dispatchEvent(new window.KeyboardEvent("keydown", { key, bubbles: true, cancelable: true }));
  });
}

async function type(view: View, text: string) {
  await act(async () => fillControl(view.host, "[data-testid=municipality]", text, "input"));
  // The first wait ends the delay. The second one receives the answer.
  await wait(260);
  await wait(20);
}

function spyApi(): { api: Api; places: string[]; queries: (string | null | undefined)[] } {
  const places: string[] = [];
  const queries: (string | null | undefined)[] = [];
  return {
    places,
    queries,
    api: {
      ...fakeApi(),
      events: async (query) => {
        queries.push(query.municipality);
        return page([event]);
      },
      municipalities: async (text) => {
        places.push(text);
        return text.startsWith("La") ? PLACES : [];
      },
    },
  };
}

test("the place list works with the keyboard and changes the filter once", async () => {
  const { api, places, queries } = spyApi();
  const view = await render("/", api);
  await press(view, "ArrowDown");
  await type(view, "La");
  assert.deepEqual(places, ["La"]);
  assert.equal(get(view, "municipality")?.getAttribute("aria-expanded"), "true");
  await press(view, "ArrowDown");
  assert.equal(get(view, "place-Lagos")?.getAttribute("aria-selected"), "true");
  await press(view, "ArrowUp");
  await press(view, "ArrowUp");
  await press(view, "Enter");
  await wait(30);
  assert.equal(get<HTMLInputElement>(view, "municipality")?.value, "Lagos");
  assert.equal(get(view, "municipality")?.getAttribute("aria-expanded"), "false");
  assert.deepEqual(queries.filter(Boolean), ["Lagos"]);
  await click(view, "municipality-clear");
  assert.equal(get<HTMLInputElement>(view, "municipality")?.value, "");
  assert.equal(get(view, "municipality-clear"), null);
  view.unmount();
});

test("text that is not a place never becomes a filter", async () => {
  const { api, queries } = spyApi();
  const view = await render("/?municipality=Sintra", api);
  await type(view, "Xyz");
  assert.ok(get(view, "municipality-none"));
  await press(view, "Escape");
  assert.equal(get<HTMLInputElement>(view, "municipality")?.value, "Sintra");
  await type(view, "La");
  await act(async () => {
    get(view, "municipality")?.dispatchEvent(new window.FocusEvent("focusout", { bubbles: true }));
  });
  assert.equal(get<HTMLInputElement>(view, "municipality")?.value, "Sintra");
  assert.equal(get(view, "municipality-list")?.hidden, true);
  assert.deepEqual([...new Set(queries)], ["Sintra"]);
  await type(view, "");
  assert.equal(queries.at(-1), undefined);
  view.unmount();
});

test("a press on the list keeps the focus in the field", async () => {
  const { api } = spyApi();
  const view = await render("/", api);
  await type(view, "La");
  const down = new window.MouseEvent("mousedown", { bubbles: true, cancelable: true });
  await act(async () => {
    get(view, "place-Lagoa")?.dispatchEvent(down);
  });
  assert.equal(down.defaultPrevented, true);
  view.unmount();
});

test("a refused location says so, and a radius without a place explains itself", async () => {
  const view = await render("/?radius_km=50");
  assert.ok(get(view, "radius-hint"));
  Object.defineProperty(navigator, "geolocation", {
    configurable: true,
    value: { getCurrentPosition: (_ok: unknown, refuse: () => void) => refuse() },
  });
  await click(view, "near-me");
  assert.match(get(view, "near-error")?.textContent ?? "", /localização/);
  Object.defineProperty(navigator, "geolocation", {
    configurable: true,
    value: {
      getCurrentPosition: (ok: (at: object) => void) => ok({ coords: { latitude: 38.804321, longitude: -9.401234 } }),
    },
  });
  await click(view, "near-me");
  assert.equal(get(view, "near-error"), null);
  assert.equal(get(view, "radius-hint"), null);
  assert.equal(get(view, "active-place")?.textContent, "Perto de mim (50 km)");
  Reflect.deleteProperty(navigator, "geolocation");
  view.unmount();
});

test("my location adds the distances and keeps every race", async () => {
  const view = await render("/", fakeApi([{ ...event, distance_from_km: 183.7 }]));
  Object.defineProperty(navigator, "geolocation", {
    configurable: true,
    value: {
      getCurrentPosition: (ok: (at: object) => void) => ok({ coords: { latitude: 38.804321, longitude: -9.401234 } }),
    },
  });
  await click(view, "near-me");
  assert.equal(get(view, "active-place")?.textContent, "Perto de mim");
  assert.equal(get(view, `away-${event.slug}`)?.textContent, "a 183,7 km");
  Reflect.deleteProperty(navigator, "geolocation");
  view.unmount();
});

test("each chip removes its filter and the button counts them", async () => {
  const view = await render("/?event_type=road&region=madeira&certification=ATRP&view=card");
  assert.match(get(view, "toggle-filters")?.textContent ?? "", /\(3\)/);
  assert.equal(get<HTMLDetailsElement>(view, "group-more")?.open, true);
  await click(view, "active-region");
  assert.equal(get(view, "active-region"), null);
  await click(view, "clear-filters");
  assert.equal(get(view, "active-filters"), null);
  assert.equal(get(view, "view-card")?.getAttribute("aria-pressed"), "true");
  assert.equal(get<HTMLDetailsElement>(view, "group-more")?.open, true);
  view.unmount();
});

test("a day narrows the calendar list without a new request", async () => {
  const other: EventSummary = { ...event, id: "2", slug: "outra", name: "Outra", start_date: "2026-06-20", region: "azores", municipality: "", district: "" };
  let requests = 0;
  const view = await render("/?view=calendar&date_from=2026-06-01&date_to=2026-06-30", {
    ...fakeApi(),
    events: async () => {
      requests += 1;
      return page([event, other]);
    },
  });
  assert.match(get(view, "calendar-list-heading")?.textContent ?? "", /junho de 2026: 2 provas/);
  assert.equal(get<HTMLButtonElement>(view, "day-2026-06-15")?.disabled, true);
  assert.deepEqual(Array.from(get(view, "day-2026-06-20")?.querySelectorAll("[data-type]") ?? []).map((dot) => dot.getAttribute("data-type")), ["trail"]);
  await click(view, "day-2026-06-20");
  assert.equal(get(view, "calendar-list-heading")?.textContent, "sáb, 20/06/2026: 1 prova");
  assert.equal(get(view, "event-serra"), null);
  assert.match(get(view, "list")?.textContent ?? "", /Açores/);
  await click(view, "day-2026-06-20");
  assert.ok(get(view, "event-serra"));
  await click(view, "day-2026-06-20");
  await click(view, "whole-month");
  assert.ok(get(view, "event-serra"));
  assert.equal(requests, 1);
  view.unmount();
});
