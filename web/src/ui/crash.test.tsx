import assert from "node:assert/strict";
import test from "node:test";
import { act } from "react";
import { createRoot } from "react-dom/client";

import { CrashPanel } from "./CrashPanel.tsx";

function Broken(): never {
  throw new Error("broken page");
}

test("a page that throws shows a message and reloads on request", async () => {
  const host = document.createElement("div");
  document.body.append(host);
  const root = createRoot(host, { onCaughtError: () => undefined });
  let reloads = 0;
  await act(async () => {
    root.render(
      <CrashPanel reload={() => (reloads += 1)}>
        <Broken />
      </CrashPanel>,
    );
  });
  assert.match(host.querySelector("[data-testid=crash]")?.textContent ?? "", /falhou/);
  await act(async () => {
    host.querySelector<HTMLButtonElement>("[data-testid=retry-button]")?.click();
  });
  assert.equal(reloads, 1);
  await act(async () => root.unmount());
  host.remove();
});

test("a working page is shown as it is", async () => {
  const host = document.createElement("div");
  const root = createRoot(host);
  await act(async () => {
    root.render(<CrashPanel>ok</CrashPanel>);
  });
  assert.equal(host.textContent, "ok");
  await act(async () => root.unmount());
});
