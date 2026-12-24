import assert from "node:assert/strict";
import test from "node:test";
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { MemoryRouter } from "react-router";

import type { Api, EventDetail, EventPage, EventSummary } from "../api/client.ts";
import { detail, event, fakeApi, fillControl, page, render } from "../test/app.ts";
import type { EventQuery } from "../filters.ts";
import { addFavorite, clearFavorites } from "../favorites.ts";
import { clearOperatorKey } from "../session.ts";
import { App } from "./App.tsx";
import { attr, tap, text, value } from "../test/dom.ts";

test("every filter control can change, and the map opens on a click", async () => {
  const view = await render("/");
  assert.equal(text(view, "event-serra"), event.name);
  assert.equal(text(view, "result-count"), "1 prova encontrada");
  assert.equal(text(view, "type-walk"), "Caminhada");
  assert.equal(view.host.querySelector("[data-testid=load-more]"), null);
  await act(async () => {
    tap(view, "tab-road");
  });
  await act(async () => {
    tap(view, "view-card");
    tap(view, "bucket-10k");
    tap(view, "region-madeira");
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
      view.host
        .querySelector<HTMLSelectElement>(`[data-testid=${id}]`)
        ?.dispatchEvent(new window.Event("change", { bubbles: true }));
    }
    tap(view, "view-map");
  });
  await act(async () => {
    tap(view, "show-map");
  });
  assert.ok(view.host.querySelector("[data-testid=map]"));
  assert.match(attr(view, "ics-link", "href"), /events\.ics/);
  view.unmount();
});

test("an empty catalog says so", async () => {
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
      edition_number: 12,
      competitions: ["atrp_national_trail"],
      timing_provider: "lap2go",
      has_chip_timing: true,
      has_pacers: false,
      registration_url: "https://example.invalid/join",
      official_url: "https://example.invalid/site",
      guia_do_atleta_url: "https://example.invalid/guia.pdf",
      news_url: "https://example.invalid/news",
      results_url: "https://example.invalid/results",
      ics_url: "https://example.invalid/serra.ics",
      distances: [
        {
          ...detail.distances[0],
          is_youth: true,
          min_age: 10,
          max_altitude_m: 520,
          max_participants: 600,
          course_map_url: "https://example.invalid/map",
          start_datetime: "2026-06-14T09:30:00Z",
        },
      ],
      enrollment_windows: [
        {
          id: "w1",
          phase_name: "Fase 1",
          opens_at: "2026-03-01T00:00:00Z",
          closes_at: "2026-05-01T00:00:00Z",
          price_eur: "20.00",
          federated_price_cents: 1800,
          insurance_cents: 250,
        },
      ],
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
  assert.equal(
    view.host.querySelector("[data-testid=race-facts] dl")?.textContent,
    "Edição:12.ªConta para:Circuito Nacional de TrailCertificação:ATRPCronometragem:Lap2GoTempo por chip:SimMarcadores de ritmo:Não",
  );
  assert.equal(text(view, "min-age"), "Idade mínima:10 anos");
  assert.ok(view.host.querySelector("[data-testid=youth]"));
  assert.equal(text(view, "detail-time").trim(), "09:30");
  assert.equal(attr(view, "register-detail", "href"), "https://example.invalid/join");
  assert.equal(attr(view, "official", "href"), "https://example.invalid/site");
  assert.equal(attr(view, "results-link", "href"), "https://example.invalid/results");
  assert.equal(attr(view, "guia-atleta", "href"), "https://example.invalid/guia.pdf");
  assert.equal(attr(view, "news-link", "href"), "https://example.invalid/news");
  assert.equal(attr(view, "course-map-link", "href"), "https://example.invalid/map");
  assert.match(text(view, "max-altitude"), /520/);
  assert.match(text(view, "max-participants"), /600/);
  assert.match(text(view, "timeline"), /Fase 1.*01\/03\/2026 até 01\/05\/2026/);
  assert.match(text(view, "distance-start"), /14\/06\/2026.*10:30/);
  await act(async () => {
    tap(view, "share-event");
    await new Promise((resolve) => setTimeout(resolve, 20));
  });
  assert.equal(text(view, "share-event"), "Copia o endereço");
  assert.equal(attr(view, "event-ics", "href"), "https://example.invalid/serra.ics");
  assert.equal(text(view, "edition-serra-2025"), "2025");
  assert.equal(attr(view, "edition-2024", "href"), "/events/2024");
  assert.equal(text(view, "edition-only-slug"), "|only-slug");
  assert.match(text(view, "logistics"), /Guarda-volumes/);
  assert.match(text(view, "logistics"), /Chuveiros/);
  assert.match(text(view, "logistics"), /Medalha/);
  assert.equal(text(view, "bib-pickup"), "Sábado de manhã");
  assert.equal(text(view, "refund"), "Sem reembolso");
  view.unmount();
});

test("a race shows its distance, badges, feed, and favourite", async () => {
  const detailView = await render("/events/serra");
  assert.match(text(detailView, "distance"), /18/);
  assert.equal(text(detailView, "enrollment-badge"), "A fechar");
  assert.equal(text(detailView, "modality"), "Trail");
  assert.match(attr(detailView, "event-ics", "href"), /\/api\/v1\/events\/serra\.ics$/);
  assert.equal(text(detailView, "disclaimer"), "Confirma os dados junto do organizador.");
  assert.equal(attr(detailView, "favourite", "aria-pressed"), "false");
  await act(async () => {
    tap(detailView, "favourite");
  });
  assert.equal(attr(detailView, "favourite", "aria-pressed"), "true");
  await act(async () => {
    tap(detailView, "favourite");
  });
  assert.equal(attr(detailView, "favourite", "aria-pressed"), "false");
  detailView.unmount();
});

test("a distance without a climb still shows the descent", async () => {
  const sparse = await render("/events/serra", {
    ...fakeApi(),
    event: async () => ({
      ...detail,
      distances: [{ ...detail.distances[0], elevation_gain_m: null }],
    }),
  });
  assert.equal(sparse.host.querySelector("[data-testid=climb]"), null);
  assert.match(text(sparse, "descent"), /700 m/);
  sparse.unmount();
});

test("a race without distances shows no distance", async () => {
  const bare = await render("/events/serra", {
    ...fakeApi(),
    event: async () => ({ ...detail, distances: [] }),
  });
  assert.equal(bare.host.querySelector("[data-testid=distance]"), null);
  bare.unmount();
});

test("the deadlines page links its calendar feed", async () => {
  const calendar = await render("/calendar");
  assert.match(attr(calendar, "calendar-ics", "href"), /enrollments\.ics/);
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
    elevation: async () => [
      [0, 10],
      [2, 40],
    ],
  });
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 50));
  });
  assert.ok(view.host.querySelector("[data-testid=elevation-preview]"));
  assert.equal(attr(view, "gpx-link", "href"), "https://example.invalid/serra.gpx");
  view.unmount();
  globalThis.fetch = original;
});

test("sparse distance fields still render", async () => {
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
    tap(view, "distance-b");
    await new Promise((resolve) => setTimeout(resolve, 30));
  });
  assert.match(text(view, "distance"), /Longo|18/);
  view.unmount();
  globalThis.fetch = original;
});

test("an empty deadline list renders", async () => {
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
    event: () =>
      new Promise((resolve) => {
        finish = resolve;
      }),
  };
  await act(async () => {
    root.render(
      createElement(
        MemoryRouter,
        { initialEntries: ["/events/serra"] },
        createElement(App, { api: pending, baseUrl: "http://127.0.0.1:8000" }),
      ),
    );
  });
  assert.ok(host.querySelector("[data-testid=detail-loading]"));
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
  assert.equal(text(view, "result-count"), "2 provas encontradas");
  assert.equal(text(view, "result-window"), "A mostrar 1 de 2");
  await act(async () => {
    tap(view, "tab-road");
  });
  assert.equal(attr(view, "tab-road", "aria-pressed"), "true");
  assert.ok(view.host.querySelector("[data-testid=bucket-10k]"));
  for (const id of ["weekend", "youth", "has-results"] as const) {
    await act(async () => {
      tap(view, id);
    });
  }
  await act(async () => {
    fillControl(view.host, "[data-testid=search]", "serra", "input");
    fillControl(view.host, "[data-testid=price-max]", "15", "input");
  });
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 300));
  });
  await act(async () => {
    fillControl(view.host, "[data-testid=sort]", "name", "change");
  });
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 50));
  });
  const last = seen.at(-1);
  assert.ok(last);
  assert.equal(value(view, "price-max"), "15");
  assert.deepEqual(
    [
      last.q,
      last.event_type,
      last.weekend,
      last.youth,
      last.has_results_link,
      last.price_max_eur,
      last.sort,
    ],
    ["serra", "road", true, true, true, 15, "name"],
  );
  assert.equal(attr(view, "weekend", "aria-pressed"), "true");
  await act(async () => {
    tap(view, "type-walk");
    await new Promise((resolve) => setTimeout(resolve, 50));
  });
  assert.deepEqual(seen.at(-1)?.event_type, ["road", "walk"]);
  await act(async () => {
    tap(view, "tab-all");
  });
  await act(async () => {
    tap(view, "weekend");
  });
  assert.equal(attr(view, "weekend", "aria-pressed"), "false");
  assert.equal(attr(view, "tab-road", "aria-pressed"), "false");
  view.unmount();
});

test("ver mais provas appends the next page", async () => {
  const second: EventSummary = { ...event, id: "2", slug: "outra", name: "Outra Prova" };
  const api: Api = {
    ...fakeApi(),
    events: async (query) =>
      query.cursor
        ? { items: [second], nextCursor: null, total: 2 }
        : { items: [event], nextCursor: "page-2", total: 2 },
  };
  const view = await render("/", api);
  assert.equal(text(view, "load-more"), "Ver mais provas");
  assert.equal(text(view, "result-window"), "A mostrar 1 de 2");
  await act(async () => {
    tap(view, "load-more");
    await new Promise((resolve) => setTimeout(resolve, 50));
  });
  assert.ok(view.host.querySelector("[data-testid=event-outra]"));
  assert.equal(view.host.querySelector("[data-testid=result-window]"), null);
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
  const flat: EventSummary = {
    ...event,
    id: "3",
    slug: "plana",
    name: "Prova Plana",
    price_min_eur: "10.00",
    price_max_eur: "10.00",
  };
  const open: EventSummary = {
    ...event,
    id: "4",
    slug: "aberta",
    name: "Prova Aberta",
    price_min_eur: "8.00",
  };
  const view = await render("/", fakeApi([ranged, flat, open]));
  assert.equal(text(view, "time-rica"), "09:30");
  assert.match(text(view, "price-rica"), /15/);
  assert.match(text(view, "price-rica"), /32/);
  assert.match(text(view, "distance-d1"), /18 km.*Curto.*700/);
  assert.equal(text(view, "register-rica"), "Inscrever");
  assert.equal(attr(view, "register-rica", "href"), "https://example.invalid/join");
  assert.equal(view.host.querySelector("[data-testid=time-plana]"), null);
  assert.doesNotMatch(text(view, "price-plana"), /–/);
  assert.doesNotMatch(text(view, "price-aberta"), /–/);
  view.unmount();
});

test("an empty agenda says that it lives in this browser", async () => {
  clearFavorites(window.localStorage);
  const empty = await render("/agenda");
  assert.ok(empty.host.querySelector("[data-testid=agenda-empty]"));
  assert.match(text(empty, "agenda-note"), /neste navegador/);
  empty.unmount();
});

test("agenda lists saved events and removes them after a confirm", async () => {
  clearFavorites(window.localStorage);
  addFavorite(window.localStorage, "1");
  addFavorite(window.localStorage, "2");
  addFavorite(window.localStorage, "missing");
  const july: EventSummary = {
    ...event,
    id: "2",
    slug: "julho",
    name: "Prova de Julho",
    start_date: "2026-07-02",
  };
  const view = await render("/agenda", {
    ...fakeApi(),
    events: async (query) => {
      const requested = (query.ids ?? "").split(",").filter(Boolean);
      const items = [event, july].filter((row) => requested.includes(row.id));
      return { items, nextCursor: null, total: items.length };
    },
  });
  assert.equal(text(view, "month-2026-06"), "junho de 2026");
  assert.equal(text(view, "month-2026-07"), "julho de 2026");
  assert.match(attr(view, "agenda-ics", "href"), /ids=1,2/);
  await act(async () => {
    tap(view, "remove-2");
    await new Promise((resolve) => setTimeout(resolve, 30));
  });
  assert.equal(view.host.querySelector("[data-testid=agenda-julho]"), null);
  await act(async () => {
    tap(view, "remove-all");
  });
  await act(async () => {
    tap(view, "cancel-remove");
  });
  assert.ok(view.host.querySelector("[data-testid=agenda-serra]"));
  await act(async () => {
    tap(view, "remove-all");
  });
  await act(async () => {
    tap(view, "confirm-remove");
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
    municipalities: async () => [
      { name: "Sintra", district: "Lisboa", latitude: 38.8, longitude: -9.4 },
    ],
  };
  const view = await render("/?view=calendar&date_from=2026-01-01", api);
  assert.equal(attr(view, "day-2026-01-15", "data-count"), "1");
  assert.match(text(view, "away-serra"), /3,2 km/);
  await act(async () => {
    tap(view, "prev-month");
    tap(view, "next-month");
    tap(view, "day-2026-01-15");
  });
  await act(async () => {
    tap(view, "view-map");
  });
  await act(async () => {
    tap(view, "show-map");
    await new Promise((resolve) => setTimeout(resolve, 50));
  });
  assert.match(text(view, "map-missing-list"), /Angra/);
  await act(async () => {
    tap(view, "concelho-Sintra");
  });
  assert.match(text(view, "concelho-panel"), /Serra/);
  await act(async () => {
    tap(view, "whole-region");
    tap(view, "radius-50");
  });
  await act(async () => {
    fillControl(view.host, "[data-testid=municipality]", "Si", "input");
    await new Promise((resolve) => setTimeout(resolve, 260));
  });
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 20));
  });
  await act(async () => {
    tap(view, "place-Sintra");
  });
  Object.defineProperty(navigator, "geolocation", {
    configurable: true,
    value: {
      getCurrentPosition(
        success: (pos: { coords: { latitude: number; longitude: number } }) => void,
      ) {
        success({ coords: { latitude: 38.8, longitude: -9.4 } });
      },
    },
  });
  await act(async () => {
    tap(view, "near-me");
  });
  view.unmount();
  Reflect.deleteProperty(navigator, "geolocation");
});

test("my location without a browser location does nothing", async () => {
  const bare = await render("/");
  await act(async () => {
    tap(bare, "near-me");
  });
  bare.unmount();
});

test("explorer toggles chips off, clears filters, and shares the search", async () => {
  const view = await render("/?region=mainland&distance_bucket=short_trail&radius_km=50");
  assert.ok(view.host.querySelector("[data-testid=clear-filters]"));
  await act(async () => {
    tap(view, "toggle-filters");
    tap(view, "region-mainland");
    tap(view, "bucket-short_trail");
    tap(view, "radius-50");
  });
  await act(async () => {
    tap(view, "region-madeira");
  });
  await act(async () => {
    tap(view, "clear-filters");
  });
  Object.defineProperty(navigator, "clipboard", {
    configurable: true,
    value: { writeText: async () => undefined },
  });
  await act(async () => {
    tap(view, "share-search");
    await new Promise((resolve) => setTimeout(resolve, 20));
  });
  assert.equal(text(view, "share-search"), "Ligação copiada");
  Reflect.deleteProperty(navigator, "clipboard");
  view.unmount();
});

test("a failed list can be tried again", async () => {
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
    tap(broken, "retry-button");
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
      return await fakeApi().approveSubmission(_k, id);
    },
    rejectSubmission: async (_k, id) => {
      rejected = id;
      return await fakeApi().rejectSubmission(_k, id);
    },
  };
  const view = await render("/ops/recolha", api);
  assert.equal(text(view, "health-db"), "Operacional");
  assert.ok(view.host.querySelector("[data-testid=source-atrp]"));
  await act(async () => {
    fillControl(view.host, "[data-testid=ops-key-input]", "op-secret", "input");
  });
  await act(async () => {
    tap(view, "ops-unlock");
    await new Promise((resolve) => setTimeout(resolve, 40));
  });
  assert.equal(window.sessionStorage.length, 0);
  assert.match(text(view, "ops-jobs"), /ConcluídaSincronização completa/);
  assert.match(text(view, "ops-runs"), /SucessoATRP/);
  await act(async () => {
    fillControl(view.host, "[data-testid=ops-source-input]", "atrp", "change");
    tap(view, "ops-trigger-sync");
    await new Promise((resolve) => setTimeout(resolve, 30));
  });
  assert.match(text(view, "ops-notice"), /job-42/);
  await act(async () => {
    tap(view, "ops-tab-rever");
    await new Promise((resolve) => setTimeout(resolve, 30));
  });
  await act(async () => {
    tap(view, "approve-s1");
    tap(view, "reject-s1");
    await new Promise((resolve) => setTimeout(resolve, 30));
  });
  assert.equal(approved, "s1");
  assert.equal(rejected, "s1");
  clearOperatorKey();
  view.unmount();
});
