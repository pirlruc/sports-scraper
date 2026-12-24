import assert from "node:assert/strict";
import test from "node:test";
import { act } from "react";

import { event, fakeApi, page, render } from "../../test/app.ts";

function get(host: ParentNode, testId: string): HTMLElement {
  const found = host.querySelector<HTMLElement>(`[data-testid="${testId}"]`);
  assert.ok(found, testId);
  return found;
}

test("options without races look empty until one of their group is chosen", async () => {
  const view = await render("/");
  const isEmpty = (testId: string) => get(view.host, testId).className.includes("border-dashed");
  assert.deepEqual(
    ["tab-trail", "tab-road", "region-mainland", "region-azores", "bucket-10k"].map(isEmpty),
    [false, true, false, true, true],
  );
  assert.match(get(view.host, "district").textContent ?? "", /Lisboa \(1\)/);
  await act(async () => get(view.host, "tab-trail").click());
  assert.equal(isEmpty("tab-road"), false);
  view.unmount();
});

test("the button of the filter panel counts the races, closes it, and moves to them", async () => {
  const view = await render("/", { ...fakeApi(), events: async () => page([event], null, 7) });
  const toggle = get(view.host, "toggle-filters");
  await act(async () => toggle.click());
  assert.equal(toggle.getAttribute("aria-expanded"), "true");
  assert.equal(get(view.host, "see-races").textContent, "Ver 7 provas");
  await act(async () => get(view.host, "see-races").click());
  assert.equal(toggle.getAttribute("aria-expanded"), "false");
  assert.equal(document.activeElement?.tagName, "SECTION");
  view.unmount();
});

test("a race shows its type by colour, icon, and label", async () => {
  const view = await render("/");
  const card = get(view.host, "list").querySelector("li");
  assert.match(card?.className ?? "", /type-trail/);
  assert.ok(card?.querySelector("svg.type-trail"));
  assert.match(
    card?.textContent ?? "",
    /dom, 14\/06\/2026dom14jun 2026Trail da Serra Ficticia.*Trail.*A fechar/,
  );
  view.unmount();
});

test("the filters are in one panel, and only the search and the order are outside", async () => {
  const view = await render("/");
  const outside = get(view.host, "query-controls").querySelectorAll("input, select, button");
  assert.deepEqual(
    Array.from(outside, (field) => field.getAttribute("data-testid")),
    ["search", "sort"],
  );
  assert.deepEqual(
    Array.from(get(view.host, "chips").querySelectorAll("details"), (group) =>
      group.getAttribute("data-testid"),
    ),
    ["group-when", "group-place", "group-distance", "group-type", "group-price", "group-more"],
  );
  view.unmount();
});

test("a circuit is offered with its count, filters, and has a chip", async () => {
  const asked: unknown[] = [];
  const base = fakeApi();
  const view = await render("/?circuit=Circuito%20Antigo", {
    ...base,
    events: async (query) => {
      asked.push(query.circuit);
      return page([event]);
    },
    facets: async (query) => ({
      ...(await base.facets(query)),
      circuit: [{ key: "Best Trail Series", count: 3 }],
    }),
  });
  const list = get(view.host, "circuit") as HTMLSelectElement;
  assert.deepEqual(
    Array.from(list.options, (option) => option.textContent),
    ["Qualquer circuito", "Best Trail Series (3)", "Circuito Antigo"],
  );
  assert.equal(get(view.host, "active-circuit").textContent, "Circuito Antigo");
  await act(async () => {
    list.value = "Best Trail Series";
    list.dispatchEvent(new window.Event("change", { bubbles: true }));
  });
  assert.equal(asked.at(-1), "Best Trail Series");
  view.unmount();
});

test("the map and the month explain their colours next to them", async () => {
  const month = await render("/?view=calendar");
  assert.match(get(month.host, "type-legend").textContent ?? "", /Estrada.*Trail.*Caminhada/);
  month.unmount();
  const list = await render("/");
  assert.equal(list.host.querySelector("[data-testid=type-legend]"), null);
  list.unmount();
});
