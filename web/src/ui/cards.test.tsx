import assert from "node:assert/strict";
import { test } from "node:test";
import { act } from "react";

import type { EventSummary } from "../api/client.ts";
import { detail, event, fakeApi, render } from "../test/app.ts";
import { text } from "../test/dom.ts";

test("a card shows the days, the deadline, the circuits, and the photo of the town", async () => {
  const lengths = [50, 42, 31, 21, 15, 10, 5].map((km) => ({
    ...detail.distances[0],
    id: `km-${km}`,
    name: `${km} km`,
    distance_km: km,
  }));
  const full: EventSummary = {
    ...event,
    slug: "cheia",
    locality: "Terrugem",
    end_date: "2026-06-15",
    enrollment_closes_at: "2026-06-10T22:59:59Z",
    circuits: ["Circuito A", "Circuito B", "Circuito C", "Circuito D"],
    distances: lengths,
  };
  const bare: EventSummary = { ...event, id: "9", slug: "vazia", municipality: "", district: "" };
  const view = await render("/", fakeApi([full, bare]));
  const [first, second] = Array.from(view.host.querySelectorAll("[data-testid=list] article"));
  assert.match(first.textContent, /14–15/);
  assert.match(first.textContent, /Terrugem, Sintra · Lisboa/);
  assert.equal(text(view, "deadline-cheia"), "Inscrições até 10/06/2026");
  assert.equal(text(view, "circuits-cheia"), "CircuitosCircuito ACircuito BCircuito C+1");
  assert.equal(first.querySelectorAll("[data-testid^=distance-]").length, 6);
  assert.equal(first.querySelector("img")?.getAttribute("src"), "/places/sintra.webp");
  assert.equal(second.querySelector("img"), null);
  assert.notEqual(second.querySelector("[data-testid=place-drawing]"), null);
  assert.equal(view.host.querySelector("[data-testid=deadline-vazia]"), null);
  assert.equal(view.host.querySelector("[data-testid=circuits-vazia]"), null);
  view.unmount();
});

test("a race without a known town keeps its village", async () => {
  const lost: EventSummary = { ...event, locality: "Igreja Nova", municipality: "", district: "" };
  const view = await render("/", fakeApi([lost]));
  assert.match(text(view, "list"), /Igreja Nova/);
  view.unmount();
});

test("the credits name the author and the licence of every photo", async () => {
  const view = await render("/creditos", fakeApi([]));
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 50));
  });
  assert.match(text(view, "credits"), /Sintra/);
  assert.match(text(view, "credits"), /CC BY/);
  view.unmount();
});

test("the page of a race shows its last day, the deadline, and who took the photo", async () => {
  const race = { ...detail, end_date: "2026-06-15", enrollment_closes_at: "2026-06-10T22:59:59Z" };
  const view = await render("/events/serra", { ...fakeApi(), event: async () => race });
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 50));
  });
  assert.match(text(view, "detail-when"), /14\/06\/2026 – seg, 15\/06\/2026/);
  assert.equal(text(view, "detail-deadline"), "Inscrições até 10/06/2026");
  assert.match(text(view, "photo-credit"), /^Foto: .+, .+\. Créditos das fotografias$/);
  view.unmount();
});
