import assert from "node:assert/strict";
import test from "node:test";

import { regionBounds } from "./bounds.ts";
import { groupByMunicipality } from "./groups.ts";
import { createRaceMap } from "./leaflet.ts";

const { groups } = groupByMunicipality(
  Array.from({ length: 10 }, (_, index) => ({
    id: String(index),
    slug: `prova ${index}`,
    name: `Prova ${index}`,
    event_type: index < 7 ? ("trail" as const) : ("road" as const),
    region: "mainland",
    municipality: "Sintra",
    start_date: "2026-06-14",
    latitude: 38.8,
    longitude: -9.4,
  })),
);

test("a popup lists the first races and opens them without a page load", async () => {
  const host = document.createElement("div");
  document.body.append(host);
  const opened: string[] = [];
  const map = createRaceMap(host, (path) => opened.push(path));
  map.fit(regionBounds("mainland"));
  map.show(groups);
  const slices = Array.from(host.querySelectorAll(".race-ring .slice"));
  assert.deepEqual(
    slices.map((slice) => slice.getAttribute("class")),
    ["slice type-road", "slice type-trail"],
  );
  assert.equal(host.querySelector(".race-ring text")?.textContent, "10");
  map.focus("nowhere");
  assert.equal(host.querySelector(".leaflet-popup"), null);
  map.focus("Sintra|mainland");
  const links = Array.from(host.querySelectorAll<HTMLAnchorElement>(".leaflet-popup li a"));
  assert.equal(links.length, 8);
  assert.match(
    host.querySelector(".leaflet-popup")?.textContent ?? "",
    /Sintra \(10\).*Trail · 14\/06\/2026.*\+ 2 mais/,
  );
  const plain = new window.MouseEvent("click", { bubbles: true, cancelable: true });
  links[0]?.dispatchEvent(plain);
  assert.ok(plain.defaultPrevented);
  const newTab = new window.MouseEvent("click", { bubbles: true, cancelable: true, ctrlKey: true });
  links[1]?.addEventListener("click", (event: Event) => setTimeout(() => event.preventDefault()));
  links[1]?.dispatchEvent(newTab);
  assert.deepEqual(opened, ["/events/prova%200"]);
  map.show([]);
  map.remove();
  host.remove();
});
