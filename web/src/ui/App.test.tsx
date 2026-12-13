import assert from "node:assert/strict";
import test from "node:test";
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { MemoryRouter } from "react-router";

import type { Api, EventDetail, EventSummary } from "../api/client.ts";
import { App } from "./App.tsx";

const event: EventSummary = {
  id: "1",
  slug: "serra",
  name: "Trail da Serra Ficticia",
  event_type: "trail_running",
  region: "mainland",
  district: "Lisboa",
  municipality: "Sintra",
  latitude: 38.8,
  longitude: -9.4,
  start_date: "2026-06-14",
  enrollment_status: "closing_soon",
  certifications: ["ATRP"],
};

const detail: EventDetail = {
  ...event,
  distances: [{
    id: "d",
    name: "Curto",
    distance_km: 18,
    elevation_gain_m: 700,
    elevation_loss_m: 700,
    cutoff_minutes: null,
    aid_stations_count: 4,
    itra_points: 1,
    utmb_index_category: "",
    gpx_url: "",
  }],
  enrollment_windows: [],
  logistics: { mandatory_gear_summary: "Manta e apito." },
  regulamento_url: "https://example.invalid/regulamento",
  historical_stats: [{ finisher_count: 3 }],
};

function fakeApi(events: EventSummary[] = [event]): Api {
  return {
    events: async () => events,
    event: async () => detail,
    enrollments: async () => [{ name: event.name, phase_name: "Regular", closes_at: "2026-06-10" }],
    createTracked: async () => ({ id: "tracked-1" }),
  };
}

async function render(path: string, api: Api = fakeApi()) {
  const host = document.createElement("div");
  document.body.append(host);
  const root = createRoot(host);
  await act(async () => {
    root.render(createElement(MemoryRouter, { initialEntries: [path] }, createElement(App, { api, baseUrl: "http://127.0.0.1:8000" })));
  });
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 20));
  });
  return {
    host,
    unmount() {
      root.unmount();
      host.remove();
    },
  };
}

test("explorer filters, map, and calendar subscribe link", async () => {
  const view = await render("/");
  assert.equal(view.host.querySelector("[data-testid=event-serra]")?.textContent, event.name);
  await act(async () => {
    view.host.querySelector<HTMLButtonElement>("[data-testid=tab-road]")?.click();
  });
  await act(async () => {
    view.host.querySelector<HTMLButtonElement>("[data-testid=view-card]")?.click();
    view.host.querySelector<HTMLButtonElement>("[data-testid=bucket-10k]")?.click();
    view.host.querySelector<HTMLButtonElement>("[data-testid=region-madeira]")?.click();
    view.host.querySelector<HTMLInputElement>("[data-testid=min-km]")?.dispatchEvent(new window.Event("input", { bubbles: true }));
    view.host.querySelector<HTMLButtonElement>("[data-testid=view-map]")?.click();
  });
  assert.ok(view.host.querySelector("[data-testid=map]"));
  assert.match(view.host.querySelector("[data-testid=ics-link]")?.getAttribute("href") ?? "", /events\.ics/);
  view.unmount();
  const empty = await render("/", fakeApi([]));
  assert.ok(empty.host.querySelector("[data-testid=empty]"));
  empty.unmount();
});

test("detail, calendar, and tracked athlete", async () => {
  const detailView = await render("/events/serra");
  assert.match(detailView.host.querySelector("[data-testid=distance]")?.textContent ?? "", /18/);
  detailView.unmount();
  const sparse = await render("/events/serra", {
    ...fakeApi(),
    event: async () => ({
      ...detail,
      distances: [{ ...detail.distances[0], elevation_gain_m: null }],
      historical_stats: [],
    }),
  });
  assert.match(sparse.host.querySelector("[data-testid=distance]")?.textContent ?? "", /0/);
  sparse.unmount();
  const bare = await render("/events/serra", {
    ...fakeApi(),
    event: async () => ({ ...detail, distances: [] }),
  });
  assert.equal(bare.host.querySelector("[data-testid=distance]"), null);
  bare.unmount();
  const calendar = await render("/calendar");
  assert.match(calendar.host.querySelector("[data-testid=calendar-ics]")?.getAttribute("href") ?? "", /events\.ics/);
  calendar.unmount();
  const tracked = await render("/tracked");
  const key = tracked.host.querySelector<HTMLInputElement>("[data-testid=api-key]");
  assert.ok(key);
  await act(async () => {
    key.value = "test-api-key-0123456789";
    key.dispatchEvent(new window.Event("input", { bubbles: true }));
    tracked.host.querySelector("form")?.dispatchEvent(new window.Event("submit", { bubbles: true, cancelable: true }));
    await new Promise((resolve) => setTimeout(resolve, 20));
  });
  assert.equal(tracked.host.querySelector("[data-testid=tracked-id]")?.textContent, "tracked-1");
  tracked.unmount();
});

test("detail waits while the event is missing", async () => {
  const host = document.createElement("div");
  document.body.append(host);
  const root = createRoot(host);
  let finish: (event: EventDetail) => void = () => undefined;
  const pending: Api = {
    ...fakeApi(),
    event: () => new Promise((resolve) => {
      finish = resolve;
    }),
  };
  await act(async () => {
    root.render(createElement(MemoryRouter, { initialEntries: ["/events/serra"] }, createElement(App, { api: pending, baseUrl: "http://127.0.0.1:8000" })));
  });
  assert.ok(host.querySelector("[data-testid=detail-empty]"));
  await act(async () => {
    finish(detail);
  });
  root.unmount();
  host.remove();
});
