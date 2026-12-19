import assert from "node:assert/strict";
import test from "node:test";
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { MemoryRouter } from "react-router";

import type { Api, EventDetail, EventPage, EventSummary } from "../api/client.ts";
import type { EventQuery } from "../filters.ts";
import { addFavorite, clearFavorites } from "../favorites.ts";
import { clearOperatorKey } from "../session.ts";
import { App } from "./App.tsx";

const event: EventSummary = {
  id: "1",
  slug: "serra",
  name: "Trail da Serra Ficticia",
  event_type: "trail",
  sub_discipline: "trail",
  region: "mainland",
  district: "Lisboa",
  municipality: "Sintra",
  latitude: 38.8,
  longitude: -9.4,
  start_date: "2026-06-14",
  status: "upcoming",
  enrollment_status: "closing_soon",
  certifications: ["ATRP"],
  coords_precision: "exact",
  series_key: "trail-serra-ficticia",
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
    distance_bucket: "short_trail",
    surface_type: "trail",
    course_map_url: "",
    is_active: true,
  }],
  enrollment_windows: [],
  logistics: {
    bib_pickup_info: "",
    mandatory_gear_summary: "Manta e apito.",
    has_bag_drop: false,
    has_showers: false,
    has_shuttle: false,
    includes_post_race_meal: false,
    includes_tshirt: false,
    includes_medal: false,
    refund_transfer_policy: "",
  },
  regulamento_url: "https://example.invalid/regulamento",
};

function page(events: EventSummary[], nextCursor: string | null = null, total = events.length) {
  return { items: events, nextCursor, total };
}

function fakeApi(events: EventSummary[] = [event]): Api {
  return {
    events: async () => page(events),
    event: async () => detail,
    enrollments: async () => [{
      id: "w",
      event_id: event.id,
      name: event.name,
      phase_name: "Regular",
      opens_at: new Date(Date.now() + 3 * 86_400_000).toISOString(),
      closes_at: new Date(Date.now() + 2 * 86_400_000).toISOString(),
      price_eur: "25.00",
    }],
    elevation: async () => [],
    municipalities: async () => [],
    facets: async () => ({
      total: 1,
      missing_coordinates: 0,
      region: [{ key: "mainland", count: 1 }],
      event_type: [{ key: "trail", count: 1 }],
      distance_bucket: [{ key: "short_trail", count: 1 }],
      district: [{ key: "Lisboa", count: 1 }],
    }),
    health: async () => ({
      database: "ok",
      adapters: { atrp: "2026-06-01T00:00:00Z" },
      events_total: 12,
      sources: { atrp: { last_success: "2026-06-01T00:00:00Z", events_seen: 12, events_new: 3, raw_cards_found: 14, pages_fetched: 1 } },
    }),
    adminJobs: async () => [{ id: "j1", kind: "full", source_id: "", status: "done", error: "", created_at: "2026-06-01T00:00:00Z" }],
    adminRuns: async () => [{ id: "r1", source_id: "atrp", started_at: "2026-06-01T00:00:00Z", status: "ok", error_summary: "", events_seen: 12, events_new: 3, raw_cards_found: 14, pages_fetched: 1, errors: [] }],
    triggerSync: async () => "job-42",
    adminSubmissions: async () => [{
      id: "s1",
      name: "Prova Comunitaria",
      start_date: "2026-09-20",
      event_type: "trail",
      sub_discipline: "",
      region: "mainland",
      status: "pending",
      district: "Lisboa",
      municipality: "Sintra",
      official_url: "",
      registration_url: "",
      regulamento_url: "",
      guia_do_atleta_url: "",
      organizer_name: "",
      notes: "",
      review_note: "",
      created_at: "2026-06-01T00:00:00Z",
    }],
    approveSubmission: async (_k, id) => ({
      id,
      name: "Prova Comunitaria",
      start_date: "2026-09-20",
      event_type: "trail",
      sub_discipline: "",
      region: "mainland",
      status: "approved",
      district: "Lisboa",
      municipality: "Sintra",
      official_url: "",
      registration_url: "",
      regulamento_url: "",
      guia_do_atleta_url: "",
      organizer_name: "",
      notes: "",
      review_note: "",
      created_at: "2026-06-01T00:00:00Z",
    }),
    rejectSubmission: async (_k, id) => ({
      id,
      name: "Prova Comunitaria",
      start_date: "2026-09-20",
      event_type: "trail",
      sub_discipline: "",
      region: "mainland",
      status: "rejected",
      district: "Lisboa",
      municipality: "Sintra",
      official_url: "",
      registration_url: "",
      regulamento_url: "",
      guia_do_atleta_url: "",
      organizer_name: "",
      notes: "",
      review_note: "",
      created_at: "2026-06-01T00:00:00Z",
    }),
    createSubmission: async (body) => ({
      ...body,
      id: "s-new",
      status: "pending",
      review_note: "",
      created_at: "2026-06-01T00:00:00Z",
    }),
  };
}

function fillControl(host: ParentNode, selector: string, value: string, eventName: "input" | "change") {
  const field = host.querySelector<HTMLInputElement | HTMLSelectElement>(selector);
  if (!field) {
    return;
  }
  const tracked = field as HTMLInputElement & { _valueTracker?: { setValue: (next: string) => void } };
  tracked._valueTracker?.setValue("");
  const setter = Object.getOwnPropertyDescriptor(Object.getPrototypeOf(field), "value")?.set;
  setter?.call(field, value);
  field.dispatchEvent(new window.Event(eventName, { bubbles: true }));
}

async function render(path: string, api: Api = fakeApi()) {
  const host = document.createElement("div");
  document.body.append(host);
  const root = createRoot(host);
  await act(async () => {
    root.render(createElement(MemoryRouter, { initialEntries: [path] }, createElement(App, { api, baseUrl: "http://127.0.0.1:8000" })));
  });
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 50));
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
  assert.equal(view.host.querySelector("[data-testid=result-count]")?.textContent, "1 prova encontrada");
  assert.equal(view.host.querySelector("[data-testid=type-walk]")?.textContent, "Caminhada");
  assert.equal(view.host.querySelector("[data-testid=load-more]"), null);
  await act(async () => {
    view.host.querySelector<HTMLButtonElement>("[data-testid=tab-road]")?.click();
  });
  await act(async () => {
    view.host.querySelector<HTMLButtonElement>("[data-testid=view-card]")?.click();
    view.host.querySelector<HTMLButtonElement>("[data-testid=bucket-10k]")?.click();
    view.host.querySelector<HTMLButtonElement>("[data-testid=region-madeira]")?.click();
    const slider = view.host.querySelector<HTMLInputElement>("[data-testid=slider-min-km]");
    if (slider) {
      slider.value = "12";
      slider.dispatchEvent(new window.Event("input", { bubbles: true }));
    }
    const district = view.host.querySelector<HTMLInputElement>("[data-testid=district]");
    if (district) {
      district.value = "Lisboa";
      district.dispatchEvent(new window.Event("input", { bubbles: true }));
    }
    const month = view.host.querySelector<HTMLInputElement>("[data-testid=month]");
    if (month) {
      month.value = "2026-06";
      month.dispatchEvent(new window.Event("input", { bubbles: true }));
    }
    for (const id of ["slider-max-km", "slider-min-elev", "max-km", "min-elev"] as const) {
      const field = view.host.querySelector<HTMLInputElement>(`[data-testid=${id}]`);
      if (field) {
        field.value = "8";
        field.dispatchEvent(new window.Event("input", { bubbles: true }));
      }
    }
    for (const id of ["enrollment", "certification"] as const) {
      view.host.querySelector<HTMLSelectElement>(`[data-testid=${id}]`)?.dispatchEvent(new window.Event("change", { bubbles: true }));
    }
    view.host.querySelector<HTMLButtonElement>("[data-testid=view-map]")?.click();
  });
  assert.ok(view.host.querySelector("[data-testid=map]"));
  assert.match(view.host.querySelector("[data-testid=ics-link]")?.getAttribute("href") ?? "", /events\.ics/);
  view.unmount();
  const empty = await render("/", fakeApi([]));
  assert.ok(empty.host.querySelector("[data-testid=empty]"));
  empty.unmount();
});

test("detail action links use the stored urls", async () => {
  const view = await render("/events/serra", {
    ...fakeApi(),
    event: async () => ({
      ...detail,
      start_time: "09:30",
      registration_url: "https://example.invalid/join",
      official_url: "https://example.invalid/site",
      guia_do_atleta_url: "https://example.invalid/guia.pdf",
      news_url: "https://example.invalid/news",
      results_url: "https://example.invalid/results",
      ics_url: "https://example.invalid/serra.ics",
      distances: [{
        ...detail.distances[0],
        max_altitude_m: 520,
        max_participants: 600,
        course_map_url: "https://example.invalid/map",
        start_datetime: "2026-06-14T09:30:00Z",
      }],
      enrollment_windows: [{
        id: "w1",
        phase_name: "Fase 1",
        opens_at: "2026-03-01T00:00:00Z",
        closes_at: "2026-05-01T00:00:00Z",
        price_eur: "20.00",
        federated_price_cents: 1800,
        insurance_cents: 250,
      }],
      series: ["2025|serra-2025", "2024", "|only-slug"],
      logistics: {
        ...detail.logistics,
        has_bag_drop: true,
        has_showers: true,
        has_shuttle: true,
        includes_post_race_meal: true,
        includes_tshirt: true,
        includes_medal: true,
        bib_pickup_info: "Sábado de manhã",
        refund_transfer_policy: "Sem reembolso",
      },
    }),
  });
  assert.equal(view.host.querySelector("[data-testid=detail-time]")?.textContent?.trim(), "09:30");
  assert.equal(view.host.querySelector("[data-testid=register-detail]")?.getAttribute("href"), "https://example.invalid/join");
  assert.equal(view.host.querySelector("[data-testid=official]")?.getAttribute("href"), "https://example.invalid/site");
  assert.equal(view.host.querySelector("[data-testid=results-link]")?.getAttribute("href"), "https://example.invalid/results");
  assert.equal(view.host.querySelector("[data-testid=guia-atleta]")?.getAttribute("href"), "https://example.invalid/guia.pdf");
  assert.equal(view.host.querySelector("[data-testid=news-link]")?.getAttribute("href"), "https://example.invalid/news");
  assert.equal(view.host.querySelector("[data-testid=course-map-link]")?.getAttribute("href"), "https://example.invalid/map");
  assert.match(view.host.querySelector("[data-testid=max-altitude]")?.textContent ?? "", /520/);
  assert.match(view.host.querySelector("[data-testid=max-participants]")?.textContent ?? "", /600/);
  assert.match(view.host.querySelector("[data-testid=timeline]")?.textContent ?? "", /Fase 1/);
  await act(async () => {
    view.host.querySelector<HTMLButtonElement>("[data-testid=share-event]")?.click();
    await new Promise((resolve) => setTimeout(resolve, 20));
  });
  assert.equal(view.host.querySelector("[data-testid=share-event]")?.textContent, "Ligação copiada");
  assert.equal(view.host.querySelector("[data-testid=event-ics]")?.getAttribute("href"), "https://example.invalid/serra.ics");
  assert.equal(view.host.querySelector("[data-testid=edition-serra-2025]")?.textContent, "2025");
  assert.equal(view.host.querySelector("[data-testid=edition-2024]")?.getAttribute("href"), "/events/2024");
  assert.equal(view.host.querySelector("[data-testid=edition-only-slug]")?.textContent, "|only-slug");
  assert.match(view.host.querySelector("[data-testid=logistics]")?.textContent ?? "", /Guarda-volumes/);
  assert.match(view.host.querySelector("[data-testid=logistics]")?.textContent ?? "", /Chuveiros/);
  assert.match(view.host.querySelector("[data-testid=logistics]")?.textContent ?? "", /Medalha/);
  assert.equal(view.host.querySelector("[data-testid=bib-pickup]")?.textContent, "Sábado de manhã");
  assert.equal(view.host.querySelector("[data-testid=refund]")?.textContent, "Sem reembolso");
  view.unmount();
});

test("detail and calendar", async () => {
  const detailView = await render("/events/serra");
  assert.match(detailView.host.querySelector("[data-testid=distance]")?.textContent ?? "", /18/);
  assert.equal(detailView.host.querySelector("[data-testid=enrollment-badge]")?.textContent, "A fechar");
  assert.equal(detailView.host.querySelector("[data-testid=modality]")?.textContent, "Trail");
  assert.match(detailView.host.querySelector("[data-testid=event-ics]")?.getAttribute("href") ?? "", /\/api\/v1\/events\/serra\.ics$/);
  assert.equal(detailView.host.querySelector("[data-testid=disclaimer]")?.textContent, "Confirma os dados junto do organizador.");
  assert.equal(detailView.host.querySelector("[data-testid=favourite]")?.getAttribute("aria-pressed"), "false");
  await act(async () => {
    detailView.host.querySelector<HTMLButtonElement>("[data-testid=favourite]")?.click();
  });
  assert.equal(detailView.host.querySelector("[data-testid=favourite]")?.getAttribute("aria-pressed"), "true");
  await act(async () => {
    detailView.host.querySelector<HTMLButtonElement>("[data-testid=favourite]")?.click();
  });
  assert.equal(detailView.host.querySelector("[data-testid=favourite]")?.getAttribute("aria-pressed"), "false");
  detailView.unmount();
  const sparse = await render("/events/serra", {
    ...fakeApi(),
    event: async () => ({
      ...detail,
      distances: [{ ...detail.distances[0], elevation_gain_m: null }],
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
});

test("server elevation draws the preview", async () => {
  const original = globalThis.fetch;
  globalThis.fetch = async () => {
    throw new Error("browser fetch");
  };
  const view = await render("/events/serra", {
    ...fakeApi(),
    event: async () => ({
      ...detail,
      distances: [{ ...detail.distances[0], gpx_url: "https://example.invalid/serra.gpx" }],
    }),
    elevation: async () => [[0, 10], [2, 40]],
  });
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 50));
  });
  assert.ok(view.host.querySelector("[data-testid=elevation-preview]"));
  assert.equal(view.host.querySelector("[data-testid=gpx-link]")?.getAttribute("href"), "https://example.invalid/serra.gpx");
  view.unmount();
  globalThis.fetch = original;
});

test("sparse distance fields and an empty calendar still render", async () => {
  const view = await render("/events/serra", {
    ...fakeApi(),
    event: async () => ({
      ...detail,
      distances: [
        {
          ...detail.distances[0],
          id: "a",
          elevation_loss_m: null,
          cutoff_minutes: 90,
          aid_stations_count: null,
          itra_points: null,
          gpx_url: "https://example.invalid/empty.gpx",
        },
        { ...detail.distances[0], id: "b", name: "Longo" },
      ],
    }),
  });
  const original = globalThis.fetch;
  globalThis.fetch = async () => new Response("no elevation");
  await act(async () => {
    const select = view.host.querySelector<HTMLSelectElement>("[data-testid=distance-select]");
    if (select) {
      select.value = "b";
      select.dispatchEvent(new window.Event("change", { bubbles: true }));
    }
    await new Promise((resolve) => setTimeout(resolve, 30));
  });
  assert.match(view.host.querySelector("[data-testid=distance]")?.textContent ?? "", /Longo|18/);
  view.unmount();
  globalThis.fetch = original;
  const calendar = await render("/calendar", { ...fakeApi(), enrollments: async () => [] });
  assert.equal(calendar.host.querySelectorAll("[data-testid=opening-soon] li").length, 0);
  calendar.unmount();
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

test("explorer sends the new filters and loads the next page", async () => {
  const second: EventSummary = { ...event, id: "2", slug: "outra", name: "Outra Prova" };
  const seen: EventQuery[] = [];
  const api: Api = {
    ...fakeApi(),
    events: async (query: EventQuery): Promise<EventPage> => {
      seen.push(query);
      if (query.cursor) {
        return { items: [second], nextCursor: null, total: 2 };
      }
      return { items: [event], nextCursor: "page-2", total: 2 };
    },
  };
  const view = await render("/", api);
  assert.equal(view.host.querySelector("[data-testid=result-count]")?.textContent, "2 provas encontradas");
  assert.equal(view.host.querySelector("[data-testid=result-window]")?.textContent, "A mostrar 1 de 2");
  await act(async () => {
    view.host.querySelector<HTMLButtonElement>("[data-testid=tab-road]")?.click();
  });
  assert.equal(view.host.querySelector("[data-testid=tab-road]")?.getAttribute("aria-pressed"), "true");
  assert.ok(view.host.querySelector("[data-testid=bucket-10k]"));
  for (const id of ["weekend", "youth", "has-results"] as const) {
    await act(async () => {
      view.host.querySelector<HTMLButtonElement>(`[data-testid=${id}]`)?.click();
    });
  }
  await act(async () => {
    fillControl(view.host, "[data-testid=search]", "serra", "input");
    fillControl(view.host, "[data-testid=price-max]", "15", "input");
  });
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 140));
  });
  await act(async () => {
    fillControl(view.host, "[data-testid=sort]", "name", "change");
  });
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 50));
  });
  const last = seen.at(-1);
  assert.equal(view.host.querySelector<HTMLInputElement>("[data-testid=price-max]")?.value, "15");
  assert.equal(last?.q, "serra");
  assert.equal(last?.event_type, "road");
  assert.equal(last?.weekend, true);
  assert.equal(last?.youth, true);
  assert.equal(last?.has_results_link, true);
  assert.equal(last?.price_max_eur, 15);
  assert.equal(last?.sort, "name");
  assert.equal(view.host.querySelector("[data-testid=weekend]")?.getAttribute("aria-pressed"), "true");
  await act(async () => {
    view.host.querySelector<HTMLButtonElement>("[data-testid=type-walk]")?.click();
    await new Promise((resolve) => setTimeout(resolve, 50));
  });
  assert.deepEqual(seen.at(-1)?.event_type, ["road", "walk"]);
  await act(async () => {
    view.host.querySelector<HTMLButtonElement>("[data-testid=tab-all]")?.click();
  });
  await act(async () => {
    view.host.querySelector<HTMLButtonElement>("[data-testid=weekend]")?.click();
  });
  assert.equal(view.host.querySelector("[data-testid=weekend]")?.getAttribute("aria-pressed"), "false");
  assert.equal(view.host.querySelector("[data-testid=tab-road]")?.getAttribute("aria-pressed"), "false");
  view.unmount();
});

test("ver mais provas appends the next page", async () => {
  const second: EventSummary = { ...event, id: "2", slug: "outra", name: "Outra Prova" };
  const api: Api = {
    ...fakeApi(),
    events: async (query) => query.cursor
      ? { items: [second], nextCursor: null, total: 2 }
      : { items: [event], nextCursor: "page-2", total: 2 },
  };
  const view = await render("/", api);
  assert.equal(view.host.querySelector("[data-testid=load-more]")?.textContent, "Ver mais provas");
  assert.equal(view.host.querySelector("[data-testid=result-window]")?.textContent, "A mostrar 1 de 2");
  await act(async () => {
    view.host.querySelector<HTMLButtonElement>("[data-testid=load-more]")?.click();
    await new Promise((resolve) => setTimeout(resolve, 50));
  });
  assert.ok(view.host.querySelector("[data-testid=event-outra]"));
  assert.equal(view.host.querySelector("[data-testid=result-window]")?.textContent, "A mostrar 2 de 2");
  assert.equal(view.host.querySelector("[data-testid=load-more]"), null);
  view.unmount();
});

test("cards show time, price, distance, and registration", async () => {
  const ranged: EventSummary = {
    ...event,
    id: "2",
    slug: "rica",
    name: "Prova Rica",
    start_time: "09:30",
    price_min_eur: "15.00",
    price_max_eur: "32.00",
    registration_url: "https://example.invalid/join",
    distances: [{ ...detail.distances[0], id: "d1", name: "Curto" }],
  };
  const flat: EventSummary = { ...event, id: "3", slug: "plana", name: "Prova Plana", price_min_eur: "10.00", price_max_eur: "10.00" };
  const open: EventSummary = { ...event, id: "4", slug: "aberta", name: "Prova Aberta", price_min_eur: "8.00" };
  const view = await render("/", fakeApi([ranged, flat, open]));
  assert.equal(view.host.querySelector("[data-testid=time-rica]")?.textContent, "09:30");
  assert.match(view.host.querySelector("[data-testid=price-rica]")?.textContent ?? "", /15/);
  assert.match(view.host.querySelector("[data-testid=price-rica]")?.textContent ?? "", /32/);
  assert.equal(view.host.querySelector("[data-testid=distance-d1]")?.textContent, "Curto");
  assert.equal(view.host.querySelector("[data-testid=register-rica]")?.textContent, "Inscrever");
  assert.equal(view.host.querySelector("[data-testid=register-rica]")?.getAttribute("href"), "https://example.invalid/join");
  assert.equal(view.host.querySelector("[data-testid=time-plana]"), null);
  assert.doesNotMatch(view.host.querySelector("[data-testid=price-plana]")?.textContent ?? "", /–/);
  assert.doesNotMatch(view.host.querySelector("[data-testid=price-aberta]")?.textContent ?? "", /–/);
  view.unmount();
});

test("agenda lists saved events and removes them after a confirm", async () => {
  clearFavorites(window.localStorage);
  const empty = await render("/agenda");
  assert.ok(empty.host.querySelector("[data-testid=agenda-empty]"));
  assert.match(empty.host.querySelector("[data-testid=agenda-note]")?.textContent ?? "", /neste navegador/);
  empty.unmount();
  addFavorite(window.localStorage, "1");
  addFavorite(window.localStorage, "2");
  addFavorite(window.localStorage, "missing");
  const july: EventSummary = { ...event, id: "2", slug: "julho", name: "Prova de Julho", start_date: "2026-07-02" };
  const view = await render("/agenda", {
    ...fakeApi(),
    events: async (query) => {
      const requested = (query.ids ?? "").split(",").filter(Boolean);
      const items = [event, july].filter((row) => requested.includes(row.id));
      return { items, nextCursor: null, total: items.length };
    },
  });
  assert.equal(view.host.querySelector("[data-testid=month-2026-06]")?.textContent, "junho de 2026");
  assert.equal(view.host.querySelector("[data-testid=month-2026-07]")?.textContent, "julho de 2026");
  assert.match(view.host.querySelector("[data-testid=agenda-ics]")?.getAttribute("href") ?? "", /ids=1,2/);
  await act(async () => {
    view.host.querySelector<HTMLButtonElement>("[data-testid=remove-2]")?.click();
    await new Promise((resolve) => setTimeout(resolve, 30));
  });
  assert.equal(view.host.querySelector("[data-testid=agenda-julho]"), null);
  await act(async () => {
    view.host.querySelector<HTMLButtonElement>("[data-testid=remove-all]")?.click();
  });
  await act(async () => {
    view.host.querySelector<HTMLButtonElement>("[data-testid=cancel-remove]")?.click();
  });
  assert.ok(view.host.querySelector("[data-testid=agenda-serra]"));
  await act(async () => {
    view.host.querySelector<HTMLButtonElement>("[data-testid=remove-all]")?.click();
  });
  await act(async () => {
    view.host.querySelector<HTMLButtonElement>("[data-testid=confirm-remove]")?.click();
    await new Promise((resolve) => setTimeout(resolve, 30));
  });
  assert.ok(view.host.querySelector("[data-testid=agenda-empty]"));
  view.unmount();
  clearFavorites(window.localStorage);
});

test("month grid, concelho panel, and a location search", async () => {
  const placed = { ...event, start_date: "2026-01-15", distance_from_km: 3.2 };
  const missing = {
    ...event,
    id: "2",
    slug: "angra",
    name: "Angra",
    municipality: "Angra",
    latitude: null,
    longitude: null,
    start_date: "2026-01-02",
  };
  const unnamed = {
    ...event,
    id: "3",
    slug: "sem",
    name: "Sem nome",
    municipality: "",
    latitude: 38.7,
    longitude: -9.2,
    start_date: "2026-01-03",
  };
  const api = {
    ...fakeApi([placed, missing, unnamed]),
    municipalities: async () => [{ name: "Sintra", district: "Lisboa", latitude: 38.8, longitude: -9.4 }],
  };
  const view = await render("/?view=calendar&date_from=2026-01-01", api);
  assert.equal(view.host.querySelector("[data-testid=day-2026-01-15]")?.getAttribute("data-count"), "1");
  assert.match(view.host.querySelector("[data-testid=away-serra]")?.textContent ?? "", /3\.2/);
  await act(async () => {
    view.host.querySelector<HTMLButtonElement>("[data-testid=prev-month]")?.click();
    view.host.querySelector<HTMLButtonElement>("[data-testid=next-month]")?.click();
    view.host.querySelector<HTMLButtonElement>("[data-testid=day-2026-01-15]")?.click();
  });
  await act(async () => {
    view.host.querySelector<HTMLButtonElement>("[data-testid=view-map]")?.click();
  });
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 50));
  });
  assert.match(view.host.querySelector("[data-testid=map-missing-list]")?.textContent ?? "", /Angra/);
  await act(async () => {
    view.host.querySelector<HTMLButtonElement>("[data-testid=concelho-Sintra]")?.click();
  });
  assert.match(view.host.querySelector("[data-testid=concelho-panel]")?.textContent ?? "", /Serra/);
  await act(async () => {
    view.host.querySelector<HTMLButtonElement>("[data-testid=whole-region]")?.click();
    view.host.querySelector<HTMLButtonElement>("[data-testid=radius-50]")?.click();
  });
  await act(async () => {
    fillControl(view.host, "[data-testid=municipality]", "Si", "input");
    await new Promise((resolve) => setTimeout(resolve, 30));
  });
  await act(async () => {
    view.host.querySelector<HTMLButtonElement>("[data-testid=place-Sintra]")?.click();
  });
  Object.defineProperty(navigator, "geolocation", {
    configurable: true,
    value: {
      getCurrentPosition(success: (pos: { coords: { latitude: number; longitude: number } }) => void) {
        success({ coords: { latitude: 38.8, longitude: -9.4 } });
      },
    },
  });
  await act(async () => {
    view.host.querySelector<HTMLButtonElement>("[data-testid=near-me]")?.click();
  });
  view.unmount();
  Reflect.deleteProperty(navigator, "geolocation");
  const bare = await render("/");
  await act(async () => {
    bare.host.querySelector<HTMLButtonElement>("[data-testid=near-me]")?.click();
  });
  bare.unmount();
});

test("explorer toggles chips off, clears filters, toggles mobile drawer, and handles errors", async () => {
  const view = await render("/?region=mainland&distance_bucket=short_trail&radius_km=50");
  assert.ok(view.host.querySelector("[data-testid=clear-filters]"));
  await act(async () => {
    view.host.querySelector<HTMLButtonElement>("[data-testid=toggle-filters]")?.click();
    view.host.querySelector<HTMLButtonElement>("[data-testid=region-mainland]")?.click();
    view.host.querySelector<HTMLButtonElement>("[data-testid=bucket-short_trail]")?.click();
    view.host.querySelector<HTMLButtonElement>("[data-testid=radius-50]")?.click();
  });
  await act(async () => {
    view.host.querySelector<HTMLButtonElement>("[data-testid=region-madeira]")?.click();
  });
  await act(async () => {
    view.host.querySelector<HTMLButtonElement>("[data-testid=clear-filters]")?.click();
  });
  Object.defineProperty(navigator, "clipboard", {
    configurable: true,
    value: { writeText: async () => undefined },
  });
  await act(async () => {
    view.host.querySelector<HTMLButtonElement>("[data-testid=share-search]")?.click();
    await new Promise((resolve) => setTimeout(resolve, 20));
  });
  assert.equal(view.host.querySelector("[data-testid=share-search]")?.textContent, "Ligação copiada");
  Reflect.deleteProperty(navigator, "clipboard");
  view.unmount();

  let fail = true;
  const errApi: Api = {
    ...fakeApi(),
    events: async () => {
      if (fail) {
        throw new Error("boom");
      }
      return page([event]);
    },
  };
  const broken = await render("/", errApi);
  assert.ok(broken.host.querySelector("[data-testid=error-state]"));
  fail = false;
  await act(async () => {
    broken.host.querySelector<HTMLButtonElement>("[data-testid=retry-button]")?.click();
  });
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 30));
  });
  assert.equal(broken.host.querySelector("[data-testid=error-state]"), null);
  broken.unmount();
});

test("ops page shows health, unlocks in memory, triggers sync, and moderates submissions", async () => {
  clearOperatorKey();
  let approved = "";
  let rejected = "";
  const api: Api = {
    ...fakeApi(),
    approveSubmission: async (_k, id) => {
      approved = id;
      return (await fakeApi().approveSubmission(_k, id));
    },
    rejectSubmission: async (_k, id) => {
      rejected = id;
      return (await fakeApi().rejectSubmission(_k, id));
    },
  };
  const view = await render("/ops", api);
  assert.equal(view.host.querySelector("[data-testid=health-db]")?.textContent, "ok");
  assert.ok(view.host.querySelector("[data-testid=source-atrp]"));
  await act(async () => {
    fillControl(view.host, "[data-testid=ops-key-input]", "op-secret", "input");
  });
  await act(async () => {
    view.host.querySelector<HTMLButtonElement>("[data-testid=ops-unlock]")?.click();
    await new Promise((resolve) => setTimeout(resolve, 40));
  });
  assert.equal(window.sessionStorage.length, 0);
  assert.match(view.host.querySelector("[data-testid=ops-jobs]")?.textContent ?? "", /full/);
  assert.match(view.host.querySelector("[data-testid=ops-runs]")?.textContent ?? "", /atrp/);
  await act(async () => {
    fillControl(view.host, "[data-testid=ops-source-input]", "atrp", "input");
    view.host.querySelector<HTMLButtonElement>("[data-testid=ops-trigger-sync]")?.click();
    await new Promise((resolve) => setTimeout(resolve, 30));
  });
  assert.match(view.host.querySelector("[data-testid=ops-notice]")?.textContent ?? "", /job-42/);
  await act(async () => {
    view.host.querySelector<HTMLButtonElement>("[data-testid=approve-s1]")?.click();
    view.host.querySelector<HTMLButtonElement>("[data-testid=reject-s1]")?.click();
    await new Promise((resolve) => setTimeout(resolve, 30));
  });
  assert.equal(approved, "s1");
  assert.equal(rejected, "s1");
  clearOperatorKey();
  view.unmount();
});

test("submit page posts a race submission and handles errors", async () => {
  let fail = false;
  const api: Api = {
    ...fakeApi(),
    createSubmission: async (body) => {
      if (fail) {
        throw new Error("bad");
      }
      return fakeApi().createSubmission(body);
    },
  };
  const view = await render("/submit", api);
  await act(async () => {
    fillControl(view.host, "[data-testid=sub-name]", "Trail Novo", "input");
    fillControl(view.host, "[data-testid=sub-date]", "2026-10-10", "input");
    fillControl(view.host, "[data-testid=sub-type]", "road", "change");
    fillControl(view.host, "[data-testid=sub-region]", "madeira", "change");
    fillControl(view.host, "[data-testid=sub-district]", "Funchal", "input");
    fillControl(view.host, "[data-testid=sub-municipality]", "Funchal", "input");
    fillControl(view.host, "[data-testid=sub-official]", "https://example.invalid", "input");
    fillControl(view.host, "[data-testid=sub-registration]", "https://example.invalid/reg", "input");
    fillControl(view.host, "[data-testid=sub-regulamento]", "https://example.invalid/reg.pdf", "input");
    fillControl(view.host, "[data-testid=sub-organizer]", "Clube", "input");
  });
  await act(async () => {
    view.host.querySelector<HTMLFormElement>("form")?.dispatchEvent(new window.Event("submit", { bubbles: true, cancelable: true }));
    await new Promise((resolve) => setTimeout(resolve, 30));
  });
  assert.ok(view.host.querySelector("[data-testid=sub-ok]"));
  fail = true;
  await act(async () => {
    view.host.querySelector<HTMLFormElement>("form")?.dispatchEvent(new window.Event("submit", { bubbles: true, cancelable: true }));
    await new Promise((resolve) => setTimeout(resolve, 30));
  });
  assert.ok(view.host.querySelector("[data-testid=sub-error]"));
  view.unmount();
});
