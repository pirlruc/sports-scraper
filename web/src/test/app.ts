/** An App in jsdom with one fictional race. */
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { MemoryRouter } from "react-router";

import type { Api, EventDetail, EventSummary } from "../api/client.ts";
import type { EditableEvent } from "../edit.ts";
import { App } from "../ui/App.tsx";

type ModelProfiles = Awaited<ReturnType<Api["models"]>>;

export const event: EventSummary = {
  id: "1",
  slug: "serra",
  name: "Trail da Serra Ficticia",
  event_type: "trail",
  sub_discipline: "trail",
  region: "mainland",
  district: "Lisboa",
  locality: "",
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

export const detail: EventDetail = {
  ...event,
  distances: [
    {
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
      is_youth: false,
    },
  ],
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
    start_place: "",
  },
  regulamento_url: "https://example.invalid/regulamento",
};

export const editable: EditableEvent = {
  id: "1",
  slug: "serra",
  locked_fields: ["place"],
  facts: {
    name: "Trail da Serra Ficticia",
    event_type: "trail",
    sub_discipline: "trail",
    region: "mainland",
    district: "Lisboa",
    locality: "",
    municipality: "Sintra",
    start_date: "2027-06-14",
    end_date: "2027-06-14",
    start_time: "09:30:00",
    status: "upcoming",
    organizer_name: "Clube",
    official_url: "",
    registration_url: "",
    regulamento_url: "https://example.invalid/regulamento",
    guia_do_atleta_url: "",
    news_url: "",
    results_url: "",
    edition_number: null,
    timing_provider: "",
    circuits: ["Circuito A"],
    has_chip_timing: null,
    has_pacers: null,
    is_youth: false,
    bib_pickup_info: "",
    mandatory_gear_summary: "",
    refund_transfer_policy: "",
    start_place: "",
    has_bag_drop: false,
    has_showers: false,
    has_shuttle: false,
    includes_post_race_meal: false,
    includes_tshirt: false,
    includes_medal: false,
  },
  distances: [
    {
      id: "d",
      is_locked: true,
      facts: {
        name: "Curto",
        distance_km: 18,
        sub_discipline: "trail",
        is_active: true,
        is_youth: false,
        min_age: null,
        start_datetime: null,
        elevation_gain_m: 700,
        elevation_loss_m: 700,
        cutoff_minutes: null,
        aid_stations_count: 4,
        itra_points: 1,
        max_participants: null,
        gpx_url: "",
      },
      phases: [
        {
          phase_name: "Fase 1",
          opens_at: "2027-01-10T00:00:00Z",
          closes_at: "2027-04-30T22:59:59Z",
          price_cents: 1250,
          federated_price_cents: null,
          insurance_cents: null,
        },
        {
          phase_name: "Fase 2",
          opens_at: "2027-05-01T00:00:00Z",
          closes_at: "2027-06-01T22:59:59Z",
          price_cents: 1500,
          federated_price_cents: null,
          insurance_cents: null,
        },
      ],
    },
  ],
};

/** The three uses: a stored key, one of the environment, and none. */
export const models: ModelProfiles = {
  can_store_keys: true,
  providers: [
    { code: "gemini", models: ["gemini-a", "gemini-b"] },
    { code: "anthropic", models: ["claude-a"] },
  ],
  profiles: [
    {
      use: "worker",
      provider: "gemini",
      model: "gemini-a",
      daily_budget: 100,
      calls_today: 7,
      ready: true,
      origin: "interface",
      key_origin: "interface",
      key_set_at: "2026-06-01T00:00:00Z",
      key_unreadable: false,
      custom_endpoint: false,
    },
    {
      use: "analysis",
      provider: "gemini",
      model: "gemini-b",
      daily_budget: 20,
      calls_today: 0,
      ready: true,
      origin: "environment",
      key_origin: "environment",
      key_set_at: null,
      key_unreadable: true,
      custom_endpoint: true,
    },
    {
      use: "prefill",
      provider: "gemini",
      model: "",
      daily_budget: 10,
      calls_today: 0,
      ready: false,
      origin: "none",
      key_origin: "none",
      key_set_at: null,
      key_unreadable: false,
      custom_endpoint: false,
    },
  ],
};

export function page(
  events: EventSummary[],
  nextCursor: string | null = null,
  total = events.length,
) {
  return { items: events, nextCursor, total };
}

export function fakeApi(events: EventSummary[] = [event]): Api {
  return {
    events: async () => page(events),
    event: async () => detail,
    enrollments: async () => [
      {
        id: "w",
        event_id: event.id,
        name: event.name,
        event_type: event.event_type,
        slug: event.slug,
        start_date: event.start_date,
        municipality: event.municipality,
        distance_name: "18 km",
        phase_name: "Regular",
        opens_at: new Date(Date.now() + 3 * 86_400_000).toISOString(),
        closes_at: new Date(Date.now() + 2 * 86_400_000).toISOString(),
        price_eur: "25.00",
      },
    ],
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
      sources: {
        atrp: {
          last_success: "2026-06-01T00:00:00Z",
          events_seen: 12,
          events_new: 3,
          raw_cards_found: 14,
          pages_fetched: 1,
        },
      },
    }),
    adminJobs: async () => [
      {
        id: "j1",
        kind: "full",
        source_id: "",
        status: "done",
        error: "",
        created_at: "2026-06-01T00:00:00Z",
      },
    ],
    adminRuns: async () => [
      {
        id: "r1",
        source_id: "atrp",
        started_at: "2026-06-01T00:00:00Z",
        status: "success",
        error_summary: "",
        events_seen: 12,
        events_new: 3,
        raw_cards_found: 14,
        pages_fetched: 1,
        errors: [],
      },
    ],
    discoveryRuns: async () => [],
    triggerSync: async () => "job-42",
    adminSubmissions: async () => [
      {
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
      },
    ],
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
    capabilities: async () => ({ analysis: false }),
    models: async () => models,
    chooseModel: async () => models,
    resetModel: async () => models,
    testModel: async () => ({ model: "gemini-a", milliseconds: 812 }),
    editableEvent: async () => editable,
    editEvent: async () => editable,
    analyseEvent: async () => ({
      model: "m",
      truncated: false,
      proposal: {},
      evidence: {},
      distance_evidence: [],
    }),
    mergeSuggestions: async () => [],
    reviewList: async () => ({ items: [], total: 0 }),
    mergeEvents: async () => undefined,
    dismissSuggestion: async () => undefined,
    prefillSubmission: async (url) => ({
      name: "Trail da Serra",
      start_date: "2027-03-14",
      end_date: null,
      event_type: "trail",
      sub_discipline: "",
      region: "madeira",
      district: "Ilha da Madeira",
      municipality: "Funchal",
      official_url: url,
      registration_url: "",
      regulamento_url: "",
      guia_do_atleta_url: "",
      read_by: "rules",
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

export function fillControl(
  host: ParentNode,
  selector: string,
  value: string,
  eventName: "input" | "change",
) {
  const field = host.querySelector<HTMLInputElement | HTMLSelectElement>(selector);
  if (!field) {
    return;
  }
  const tracked = field as HTMLInputElement & {
    _valueTracker?: { setValue: (next: string) => void };
  };
  tracked._valueTracker?.setValue(`not ${value}`);
  const setter = Object.getOwnPropertyDescriptor(Object.getPrototypeOf(field), "value")?.set;
  setter?.call(field, value);
  field.dispatchEvent(new window.Event(eventName, { bubbles: true }));
}

export async function render(path: string, api: Api = fakeApi()) {
  const host = document.createElement("div");
  document.body.append(host);
  const root = createRoot(host);
  await act(async () => {
    root.render(
      createElement(
        MemoryRouter,
        { initialEntries: [path] },
        createElement(App, { api, baseUrl: "http://127.0.0.1:8000" }),
      ),
    );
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
