import assert from "node:assert/strict";
import test from "node:test";
import { act } from "react";

import { render } from "./test/app.ts";
import { applyTheme, nextTheme, readTheme, saveTheme } from "./theme.ts";

/** A system setting that the test can change. */
function fakeView(dark: boolean) {
  const query = new window.EventTarget() as EventTarget & { matches: boolean };
  query.matches = dark;
  return {
    view: { document: window.document, matchMedia: () => query as unknown as MediaQueryList },
    set(next: boolean) {
      query.matches = next;
      query.dispatchEvent(new window.Event("change"));
    },
  };
}

const isDark = () => document.documentElement.classList.contains("dark");

test("the choice is stored, and anything unknown means the system", () => {
  saveTheme(window.localStorage, "dark");
  assert.equal(readTheme(window.localStorage), "dark");
  saveTheme(window.localStorage, "system");
  assert.equal(window.localStorage.getItem("tema.v1"), null);
  window.localStorage.setItem("tema.v1", "purple");
  assert.equal(readTheme(window.localStorage), "system");
  window.localStorage.clear();
  assert.deepEqual(
    [nextTheme("system"), nextTheme("light"), nextTheme("dark")],
    ["light", "dark", "system"],
  );
});

test("the system theme is followed until it is replaced", () => {
  const system = fakeView(true);
  const stop = applyTheme("system", system.view);
  assert.equal(isDark(), true);
  system.set(false);
  assert.equal(isDark(), false);
  stop();
  system.set(true);
  assert.equal(isDark(), false);
  applyTheme("light", system.view)();
  assert.equal(isDark(), false);
});

test("the header button goes through the three themes", async () => {
  const view = await render("/agenda");
  const button = view.host.querySelector<HTMLButtonElement>("[data-testid=theme-toggle]");
  const labels = [button?.getAttribute("aria-label")];
  for (let index = 0; index < 3; index += 1) {
    await act(async () => button?.click());
    labels.push(button?.getAttribute("aria-label"));
    assert.equal(isDark(), index === 1);
  }
  assert.deepEqual(labels, ["Tema: sistema", "Tema: claro", "Tema: escuro", "Tema: sistema"]);
  view.unmount();
});
