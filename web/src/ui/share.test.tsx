import assert from "node:assert/strict";
import test from "node:test";
import { act } from "react";

import { render } from "../test/app.ts";

function withClipboard(writeText: () => Promise<void>) {
  Object.defineProperty(navigator, "clipboard", { configurable: true, value: { writeText } });
}

async function share(host: HTMLElement): Promise<string | undefined | null> {
  const button = host.querySelector<HTMLButtonElement>("[data-testid=share-search]");
  await act(async () => button?.click());
  return button?.textContent;
}

test("the copied label goes back after two seconds", async (context) => {
  const view = await render("/submit");
  context.mock.timers.enable({ apis: ["setTimeout"] });
  withClipboard(async () => undefined);
  assert.equal(await share(view.host), "Ligação copiada");
  await act(async () => context.mock.timers.tick(2000));
  assert.equal(view.host.querySelector("[data-testid=share-search]")?.textContent, "Partilhar");
  context.mock.timers.reset();
  view.unmount();
  Reflect.deleteProperty(navigator, "clipboard");
});

test("a blocked clipboard does not claim a copy, and a closed sheet says nothing", async () => {
  const view = await render("/submit");
  withClipboard(() => Promise.reject(new Error("denied")));
  assert.equal(await share(view.host), "Copia o endereço");
  withClipboard(() => Promise.reject(Object.assign(new Error("closed"), { name: "AbortError" })));
  assert.equal(await share(view.host), "Partilhar");
  view.unmount();
  Reflect.deleteProperty(navigator, "clipboard");
});
