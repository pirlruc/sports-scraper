import assert from "node:assert/strict";
import test from "node:test";
import { act } from "react";

import { ApiProblem } from "../api/client.ts";
import { clearOperatorKey, refuseOperatorKey } from "../session.ts";
import { fakeApi, render } from "../test/app.ts";
import { attr, click, find, has, text, unlock } from "../test/dom.ts";

test("the padlock takes the key on a filtered list, and every card can then be edited", async () => {
  clearOperatorKey();
  const view = await render("/?region=mainland&view=card");
  assert.equal(has(view, "edit-serra"), false);
  await click(view, "operator-mode");
  assert.equal(attr(view, "operator-mode", "aria-expanded"), "true");
  await unlock(view);
  assert.equal(attr(view, "operator-mode", "aria-expanded"), "false");
  assert.equal(attr(view, "operator-mode", "aria-label"), "Modo operador: ligado");
  assert.equal(document.activeElement, find(view, "operator-mode"));
  assert.equal(attr(view, "view-card", "aria-pressed"), "true");
  assert.ok(has(view, "active-region"));

  await click(view, "edit-serra");
  assert.ok(has(view, "edit-form"));
  await click(view, "edit-list");
  assert.ok(has(view, "active-region"));
  assert.equal(attr(view, "view-card", "aria-pressed"), "true");
  clearOperatorKey();
  view.unmount();
});

test("an open padlock leads to the console and out", async () => {
  clearOperatorKey();
  const view = await render("/");
  await click(view, "operator-mode");
  await unlock(view);
  await click(view, "operator-mode");
  assert.equal(attr(view, "operator-mode", "aria-expanded"), "true", "it does not close by itself");
  assert.equal(attr(view, "open-console", "href"), "/ops");
  await click(view, "sign-out");
  assert.equal(has(view, "edit-serra"), false);
  assert.equal(attr(view, "operator-mode", "aria-label"), "Modo operador");
  clearOperatorKey();
  view.unmount();
});

test("a wrong key says so in the panel, and Escape closes it", async () => {
  clearOperatorKey();
  const view = await render("/", {
    ...fakeApi(),
    capabilities: async () => {
      refuseOperatorKey();
      throw new ApiProblem("unauthorized", 401);
    },
  });
  await click(view, "operator-mode");
  await unlock(view, "wrong");
  assert.match(text(view, "mode-refused"), /não foi aceite/);
  assert.equal(has(view, "edit-serra"), false);
  await act(async () => {
    find(view, "ops-key-input")?.dispatchEvent(
      new window.KeyboardEvent("keydown", { key: "Escape", bubbles: true }),
    );
  });
  assert.equal(attr(view, "operator-mode", "aria-expanded"), "false");
  assert.equal(document.activeElement, find(view, "operator-mode"));
  clearOperatorKey();
  view.unmount();
});

test("an edit page opened by its address has no list to go back to", async () => {
  clearOperatorKey();
  const view = await render("/events/serra/editar");
  await unlock(view);
  assert.ok(has(view, "edit-back"));
  assert.equal(has(view, "edit-list"), false);
  clearOperatorKey();
  view.unmount();
});
