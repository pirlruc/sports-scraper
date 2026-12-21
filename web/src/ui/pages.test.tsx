import assert from "node:assert/strict";
import test from "node:test";
import { act } from "react";

import { CatalogBusyError, NotFoundError, type Api, type EnrollmentRow, type MergeSide } from "../api/client.ts";
import type { EventQuery } from "../filters.ts";
import { addFavorite, clearFavorites, readFavorites } from "../favorites.ts";
import { clearOperatorKey } from "../session.ts";
import { detail, event, fakeApi, fillControl, page, render } from "../test/app.ts";

type View = Awaited<ReturnType<typeof render>>;

const DAY = 86_400_000;

function text(view: View, testId: string): string {
  return view.host.querySelector(`[data-testid="${testId}"]`)?.textContent ?? "";
}

function has(view: View, testId: string): boolean {
  return view.host.querySelector(`[data-testid="${testId}"]`) !== null;
}

async function click(view: View, testId: string) {
  await act(async () => {
    view.host.querySelector<HTMLElement>(`[data-testid="${testId}"]`)?.click();
  });
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 20));
  });
}

/** Fails until it is told to work. */
function flaky<Result>(good: () => Promise<Result>) {
  const state = { broken: true };
  return { state, call: () => (state.broken ? Promise.reject(new Error("down")) : good()) };
}

function phase(id: string, opens: number, closes: number): EnrollmentRow {
  const at = (days: number) => new Date(Date.now() + days * DAY).toISOString();
  return { id, event_id: "1", name: `Prova ${id}`, event_type: "trail", slug: `prova-${id}`, start_date: "2027-03-14", municipality: "Sintra", distance_name: "10.5 km", phase_name: "Fase 1", opens_at: at(opens), closes_at: at(closes), price_eur: "12.50" };
}

test("deadlines follow the filters and link to the race", async () => {
  const seen: EventQuery[] = [];
  const view = await render("/prazos?region=madeira", {
    ...fakeApi(),
    enrollments: async (query = {}) => {
      seen.push(query);
      return [phase("a", -1, 3), phase("b", 4, 9), phase("c", -1, 30)];
    },
  });
  assert.equal(seen[0]?.region, "madeira");
  assert.match(text(view, "closing-week"), /Prova aTrail14\/03\/2027 · Sintra · 10,5 kmFase 112,50\s€Fecha a/);
  assert.match(text(view, "opening-soon"), /Prova b.*Abre a/);
  assert.match(text(view, "open-now"), /Prova c/);
  assert.equal(view.host.querySelector("[data-testid=deadline-a]")?.getAttribute("href"), "/events/prova-a");
  assert.equal(view.host.querySelector("[data-testid=calendar-subscribe]")?.getAttribute("href"), "webcal://127.0.0.1:8000/api/v1/calendar/enrollments.ics?region=madeira");
  await click(view, "active-region");
  assert.equal(seen.at(-1)?.region, undefined);
  await click(view, "tab-trail");
  assert.equal(seen.at(-1)?.event_type, "trail");
  assert.ok(view.host.querySelector("li.type-trail"));
  view.unmount();
});

test("deadlines say when a list is empty and when they cannot load", async () => {
  const { state, call } = flaky(async () => []);
  const view = await render("/prazos", { ...fakeApi(), enrollments: call });
  assert.ok(has(view, "deadlines-error"));
  state.broken = false;
  await click(view, "retry-button");
  assert.match(text(view, "closing-week-empty"), /Nenhuma inscrição fecha/);
  assert.ok(has(view, "opening-soon-empty"));
  view.unmount();
});

test("an empty list offers the races of the past", async () => {
  const seen: EventQuery[] = [];
  const view = await render("/", {
    ...fakeApi(),
    events: async (query) => {
      seen.push(query);
      return page(query.date_from ? [] : [event]);
    },
  });
  assert.ok(has(view, "empty"));
  await click(view, "show-past");
  assert.ok(has(view, "event-serra"));
  assert.ok(has(view, "active-past"));
  assert.match(seen[0]?.date_from ?? "", /^\d{4}-\d{2}-\d{2}$/);
  view.unmount();
});

test("a race that is gone and a race that fails read differently", async () => {
  const gone = await render("/events/x", { ...fakeApi(), event: () => Promise.reject(new NotFoundError("event")) });
  assert.match(text(gone, "detail-missing"), /Prova não encontrada/);
  gone.unmount();
  const { state, call } = flaky(async () => detail);
  const view = await render("/events/serra", { ...fakeApi(), event: call });
  assert.ok(has(view, "detail-error"));
  state.broken = false;
  await click(view, "retry-button");
  assert.ok(has(view, "detail"));
  assert.equal(document.title, `${event.name} · Calendário de corridas`);
  view.unmount();
});

test("a race with few facts has no empty boxes", async () => {
  const view = await render("/events/serra", {
    ...fakeApi(),
    event: async () => ({ ...detail, distances: [], certifications: [], logistics: { ...detail.logistics, mandatory_gear_summary: "" } }),
  });
  for (const testId of ["logistics", "timeline", "race-facts", "editions", "distance-choice"]) {
    assert.equal(has(view, testId), false, testId);
  }
  view.unmount();
});

test("an unknown address says so", async () => {
  const view = await render("/nada/aqui");
  assert.match(text(view, "not-found"), /Página não encontrada/);
  view.unmount();
});

test("the agenda can retry", async () => {
  addFavorite(window.localStorage, "1");
  const { state, call } = flaky(async () => page([event]));
  const view = await render("/agenda", { ...fakeApi(), events: call });
  assert.ok(has(view, "agenda-error"));
  state.broken = false;
  await click(view, "retry-button");
  assert.ok(has(view, "agenda-serra"));
  view.unmount();
  clearFavorites(window.localStorage);
});

test("the operator sees the counters, the failures, and a refused key", async () => {
  clearOperatorKey();
  const base = fakeApi();
  const { state, call } = flaky(base.health);
  let refused = true;
  const api: Api = {
    ...base,
    health: call,
    adminJobs: async () => {
      if (refused) {
        throw new Error("401");
      }
      return [{ id: "j", kind: "source", source_id: "werun", status: "error", error: "source is not enabled", created_at: "2026-06-01T00:00:00Z" }];
    },
    adminRuns: async () => [{ id: "r", source_id: "adac", started_at: "2026-06-01T00:00:00Z", status: "warning", error_summary: "no race read", events_seen: 0, events_new: 0, raw_cards_found: 9, pages_fetched: 2, errors: ["HTTP 500"] }],
    discoveryRuns: async () => [{ id: "d", started_at: "2026-06-01T00:00:00Z", status: "success", error_summary: "", queries_used: 4, candidates: 6, pages_fetched: 5, events_seen: 2, events_new: 1, errors: [], rejected: [{ reason: "past", pages: 3 }, { reason: "no_date", pages: 1 }] }],
    triggerSync: () => Promise.reject(new Error("down")),
  };
  const view = await render("/ops", api);
  assert.ok(has(view, "health-error"));
  state.broken = false;
  await click(view, "retry-button");
  assert.match(text(view, "source-atrp"), /ATRP.*114123$/);
  await act(async () => fillControl(view.host, "[data-testid=ops-key-input]", "nope", "input"));
  await click(view, "ops-unlock");
  assert.match(text(view, "ops-denied"), /não foi aceite/);
  assert.equal(has(view, "ops-trigger-sync"), false);
  refused = false;
  await act(async () => fillControl(view.host, "[data-testid=ops-key-input]", "good", "input"));
  await click(view, "ops-unlock");
  assert.match(text(view, "ops-jobs"), /ErroUma fonteWeRun.*source is not enabled/);
  assert.match(text(view, "run-r"), /Páginas 2 · Lidas 9 · Vistas 0 · Novas 0no race readErros \(1\)HTTP 500/);
  assert.match(text(view, "discovery-d"), /Pesquisas 4 · Candidatas 6 · Páginas 5 · Vistas 2 · Novas 1Páginas rejeitadas: prova passada \(3\), sem data \(1\)$/);
  await click(view, "ops-trigger-sync");
  assert.match(text(view, "ops-notice"), /Não foi possível/);
  clearOperatorKey();
  view.unmount();
});

test("a service that never read a source says so", async () => {
  const view = await render("/ops", {
    ...fakeApi(),
    health: async () => ({ database: "offline", adapters: {}, events_total: 0, sources: {} }),
  });
  assert.match(text(view, "ops-health"), /offline.*Ainda nenhuma fonte/);
  view.unmount();
});

test("a followed link opens its page at the top, and a filter does not scroll", async () => {
  const calls: unknown[][] = [];
  const original = window.scrollTo;
  window.scrollTo = (...args: unknown[]) => { calls.push(args); };
  const view = await render("/");
  await click(view, "tab-trail");
  assert.equal(calls.length, 0);
  await click(view, "event-serra");
  assert.ok(has(view, "detail"));
  assert.deepEqual(calls, [[0, 0]]);
  assert.equal(document.activeElement?.id, "content");
  window.scrollTo = original;
  view.unmount();
});

test("the skip link moves the focus and keeps the filters", async () => {
  const view = await render("/prazos?region=madeira");
  await click(view, "skip-link");
  assert.equal(document.activeElement?.id, "content");
  assert.ok(has(view, "active-region"));
  view.unmount();
});

test("the calendar and the map keep their frame while the races load", async () => {
  const waiting: Api = { ...fakeApi(), events: () => new Promise(() => undefined) };
  const calendar = await render("/?view=calendar", waiting);
  assert.ok(has(calendar, "month-grid") && has(calendar, "month-loading"));
  assert.equal(has(calendar, "loading-skeletons"), false);
  assert.match(text(calendar, "result-count"), /A carregar/);
  assert.doesNotMatch(text(calendar, "calendar-list-heading"), /prova/);
  calendar.unmount();
  const failing = await render("/?view=calendar", { ...fakeApi(), events: () => Promise.reject(new Error("down")) });
  assert.equal(text(failing, "result-count"), "Sem resposta");
  assert.equal(has(failing, "month-grid"), false);
  failing.unmount();
});

test("the next step of a race without a registration link is its official page", async () => {
  const view = await render("/events/serra", { ...fakeApi(), event: async () => ({ ...detail, registration_url: "", official_url: "https://example.invalid/serra" }) });
  assert.equal(has(view, "register-detail"), false);
  assert.equal(view.host.querySelectorAll("[data-testid=official]").length, 1);
  assert.equal(view.host.querySelector("[data-testid=detail-actions]")?.firstElementChild?.getAttribute("data-testid"), "official");
  view.unmount();
});

test("a decision that fails is reported", async () => {
  clearOperatorKey();
  const { state, call } = flaky(() => fakeApi().approveSubmission("k", "s1"));
  const view = await render("/ops", { ...fakeApi(), approveSubmission: call });
  await act(async () => fillControl(view.host, "[data-testid=ops-key-input]", "good", "input"));
  await click(view, "ops-unlock");
  await click(view, "approve-s1");
  assert.match(text(view, "ops-moderated"), /Não foi possível guardar/);
  state.broken = false;
  await click(view, "approve-s1");
  assert.equal(has(view, "ops-moderated"), false);
  clearOperatorKey();
  view.unmount();
});

function side(id: string, more: Partial<MergeSide> = {}): MergeSide {
  return { id, slug: id, name: `Prova ${id}`, start_date: "2027-03-14", municipality: "", event_type: "road", organizer_name: "", sources: ["atrp"], ...more };
}

test("a pair is merged after a second click, or told apart", async () => {
  clearOperatorKey();
  let items = [
    { keep: side("a", { municipality: "Sintra", organizer_name: "Clube" }), duplicate: side("b"), score: 100, strong: true },
    { keep: side("c"), duplicate: side("d"), score: 84, strong: false },
  ];
  const done: string[] = [];
  let failure: Error | null = new CatalogBusyError("busy");
  const view = await render("/ops", {
    ...fakeApi(),
    mergeSuggestions: async () => items,
    mergeEvents: async (_k, keep, gone) => {
      if (failure) {
        throw failure;
      }
      done.push(`${keep}<${gone}`);
      items = items.slice(1);
    },
    dismissSuggestion: async (_k, first, second) => {
      done.push(`${first}|${second}`);
      items = [];
    },
  });
  await act(async () => fillControl(view.host, "[data-testid=ops-key-input]", "good", "input"));
  await click(view, "ops-unlock");
  assert.match(text(view, "ops-duplicates"), /Possíveis duplicados \(2\).*Quase certo · 100%.*Clube.*Por confirmar · 84%/);
  await click(view, "keep-b-a");
  assert.equal(text(view, "keep-b-a"), "Confirmar junção");
  await click(view, "keep-b-a");
  assert.match(text(view, "ops-merge-problem"), /sincronização/);
  failure = new Error("down");
  await click(view, "keep-b-a");
  await click(view, "keep-b-a");
  assert.match(text(view, "ops-merge-problem"), /Não foi possível guardar/);
  failure = null;
  await click(view, "keep-b-a");
  await click(view, "keep-b-a");
  assert.equal(has(view, "ops-merge-problem"), false);
  await click(view, "dismiss-c-d");
  assert.deepEqual(done, ["b<a", "c|d"]);
  assert.match(text(view, "ops-duplicates"), /Nenhum par por decidir/);
  view.unmount();
  const failing = await render("/ops", { ...fakeApi(), mergeSuggestions: () => Promise.reject(new Error("down")) });
  assert.match(text(failing, "ops-duplicates"), /Não foi possível carregar os pares/);
  clearOperatorKey();
  failing.unmount();
});

test("a favourite follows a merged race, and stays when the service fails", async () => {
  clearFavorites(window.localStorage);
  for (const id of ["1", "merged", "down", "gone"]) {
    addFavorite(window.localStorage, id);
  }
  const view = await render("/agenda", {
    ...fakeApi(),
    event: async (id) => {
      if (id === "merged") {
        return detail;
      }
      throw id === "gone" ? new NotFoundError("event") : new Error("down");
    },
  });
  assert.deepEqual(readFavorites(window.localStorage), ["1", "down"]);
  clearFavorites(window.localStorage);
  view.unmount();
});
