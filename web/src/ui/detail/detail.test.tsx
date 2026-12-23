import assert from "node:assert/strict";
import test from "node:test";
import { act } from "react";

import type { EventDetail } from "../../api/client.ts";
import { detail, fakeApi, render } from "../../test/app.ts";
import { currentPhase } from "./Distances.tsx";
import { mapsHref } from "./MeetingPlace.tsx";
import { attr, find, has, tap, text } from "../../test/dom.ts";
import { clearOperatorKey, setOperatorKey } from "../../session.ts";

const NOW = Date.parse("2027-03-01T12:00:00Z");
type Window = EventDetail["enrollment_windows"][number];

function phase(
  id: string,
  opens: string,
  closes: string,
  price: string,
  distance: string | null,
): Window {
  return {
    id,
    race_distance_id: distance,
    phase_name: id,
    opens_at: opens,
    closes_at: closes,
    price_eur: price,
  };
}

const PHASES = [
  phase("gone", "2026-11-01T00:00:00Z", "2027-01-31T23:00:00Z", "8.00", "a"),
  phase("now", "2027-02-01T00:00:00Z", "2027-04-30T23:00:00Z", "12.50", "a"),
  phase("later", "2027-05-01T00:00:00Z", "2027-06-01T23:00:00Z", "15.00", "a"),
  phase("all", "2027-04-01T00:00:00Z", "2027-05-31T23:00:00Z", "20.00", null),
];

test("the price shown is the phase that sells now, or else the next one", () => {
  assert.equal(currentPhase(PHASES, "a", NOW)?.id, "now");
  assert.equal(currentPhase(PHASES, "b", NOW)?.id, "all");
  assert.equal(currentPhase(PHASES, "a", Date.parse("2027-07-01T00:00:00Z")), undefined);
  assert.equal(currentPhase([], "a", NOW), undefined);
});

test("a map search joins the known parts", () => {
  assert.equal(
    mapsHref("Largo da Feira", "", "Portugal"),
    "https://www.google.com/maps/search/?api=1&query=Largo%20da%20Feira%2C%20Portugal",
  );
});

async function race(changes: Partial<EventDetail>) {
  return render("/events/serra", { ...fakeApi(), event: async () => ({ ...detail, ...changes }) });
}

test("the distances sit side by side, and a row picks the one shown", async () => {
  const view = await race({
    distances: [
      { ...detail.distances[0], id: "a", name: "Curto" },
      { ...detail.distances[0], id: "b", name: "Longo", distance_km: 42, elevation_gain_m: null },
    ],
    enrollment_windows: [phase("far", "2099-01-01T00:00:00Z", "2099-02-01T00:00:00Z", "9.00", "a")],
  });
  const rows = Array.from(view.host.querySelectorAll("[data-testid=distance-table] tbody tr")).map(
    (row) => row.textContent,
  );
  assert.match(rows[0] ?? "", /Curto.*18.*700 m.*9,00/);
  assert.match(rows[1] ?? "", /Longo.*42.*–.*–.*–/);
  assert.equal(text(view, "picked-distance"), "Curto");
  await act(async () => {
    tap(view, "distance-b");
  });
  assert.equal(text(view, "picked-distance"), "Longo");
  assert.equal(attr(view, "distance-b", "aria-pressed"), "true");
  view.unmount();
});

test("the meeting place of the regulamento opens in Maps", async () => {
  const view = await race({ logistics: { ...detail.logistics, start_place: "Largo da Feira" } });
  assert.equal(text(view, "start-place"), "Largo da Feira");
  assert.match(
    attr(view, "maps-link", "href"),
    /query=Largo%20da%20Feira%2C%20Sintra%2C%20Portugal$/,
  );
  assert.equal(view.host.querySelector("[data-testid=place-note]"), null);
  assert.equal(
    view.host.querySelectorAll("[data-testid=meeting-place] a").length,
    1,
    "the place shows once, in the link",
  );
  assert.match(text(view, "maps-link"), /^Largo da Feira · Sintra · Lisboa/);
  view.unmount();
  const nowhere = await race({
    municipality: "",
    district: "",
    logistics: { ...detail.logistics, start_place: "Largo da Feira" },
  });
  assert.match(attr(nowhere, "maps-link", "href"), /query=Largo%20da%20Feira%2C%20Portugal$/);
  assert.match(text(nowhere, "maps-link"), /^Largo da Feira\(/);
  nowhere.unmount();
});

test("an unknown place says so, without a map link", async () => {
  const view = await race({ municipality: "", district: "" });
  assert.equal(view.host.querySelector("[data-testid=maps-link]"), null);
  assert.equal(text(view, "detail-where"), "Local por confirmar");
  assert.ok(view.host.querySelector("[data-testid=place-note]"));
  view.unmount();
});

test("without a meeting place the map shows the town and the note sends to the regulamento", async () => {
  const view = await race({});
  assert.match(attr(view, "maps-link", "href"), /query=Sintra%2C%20Lisboa%2C%20Portugal$/);
  assert.match(text(view, "maps-link"), /^Sintra · Lisboa\(Abrir no Google Maps\)$/);
  assert.equal(view.host.querySelectorAll("header [data-testid=detail-where]").length, 1);
  const note = view.host.querySelector("[data-testid=place-note]");
  assert.match(note?.textContent ?? "", /regulamento/);
  assert.equal(
    note?.querySelector("a")?.getAttribute("href"),
    "https://example.invalid/regulamento",
  );
  view.unmount();
  const bare = await race({ regulamento_url: "" });
  assert.equal(bare.host.querySelector("[data-testid=place-note] a"), null);
  bare.unmount();
});

const SCRIPT = "javascript:alert(1)";

test("a link from the API that is not http or https never reaches an href", async () => {
  const view = await race({
    slug: "a/b",
    registration_url: SCRIPT,
    official_url: "data:text/html,hi",
    regulamento_url: SCRIPT,
    guia_do_atleta_url: SCRIPT,
    news_url: SCRIPT,
    results_url: SCRIPT,
    ics_url: SCRIPT,
    distances: [{ ...detail.distances[0], gpx_url: SCRIPT, course_map_url: SCRIPT }],
    series: [`2025|${SCRIPT}`],
  });
  const hrefs = Array.from(view.host.querySelectorAll("a[href]")).map(
    (link) => link.getAttribute("href") ?? "",
  );
  assert.deepEqual(
    hrefs.filter((href) => !/^(https?:|\/|#)/.test(href)),
    [],
  );
  assert.equal(attr(view, "event-ics", "href"), "http://127.0.0.1:8000/api/v1/events/a%2Fb.ics");
  assert.equal(attr(view, `edition-${SCRIPT}`, "href"), `/events/${encodeURIComponent(SCRIPT)}`);
  assert.equal(find(view, "place-note")?.querySelector("a"), null);
  view.unmount();
});

test("the edit link follows the operator key without a reload", async () => {
  clearOperatorKey();
  const view = await race({});
  assert.equal(has(view, "edit-race"), false);
  await act(async () => setOperatorKey("chave"));
  assert.equal(attr(view, "edit-race", "href"), "/events/serra/editar");
  await act(async () => clearOperatorKey());
  assert.equal(has(view, "edit-race"), false);
  view.unmount();
});
