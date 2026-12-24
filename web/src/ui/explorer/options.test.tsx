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
