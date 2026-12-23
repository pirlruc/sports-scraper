/** Read and drive a rendered page by its test ids, so a test holds no branch of its own. */
import { act } from "react";

import { fillControl } from "./app.ts";

interface View {
  host: HTMLElement;
}

export function find<Kind extends Element = HTMLElement>(view: View, testId: string): Kind | null {
  return view.host.querySelector<Kind>(`[data-testid="${testId}"]`);
}

export function has(view: View, testId: string): boolean {
  return find(view, testId) !== null;
}

/** The text of an element, or "" when it is not there. */
export function text(view: View, testId: string): string {
  return find(view, testId)?.textContent ?? "";
}

/** An attribute, or "" when the element or the attribute is not there. */
export function attr(view: View, testId: string, name: string): string {
  return find(view, testId)?.getAttribute(name) ?? "";
}

export function value(view: View, testId: string): string {
  return find<HTMLInputElement>(view, testId)?.value ?? "";
}

export async function wait(ms: number): Promise<void> {
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, ms));
  });
}

/** Click, then let the queries answer. */
export async function click(view: View, testId: string, ms = 20): Promise<void> {
  await act(async () => {
    find(view, testId)?.click();
  });
  await wait(ms);
}

/** Type into a field or pick in a list, as React sees it. */
export async function fill(
  view: View,
  testId: string,
  next: string,
  eventName: "input" | "change" = "input",
): Promise<void> {
  await act(async () => {
    fillControl(view.host, `[data-testid="${testId}"]`, next, eventName);
  });
}

/** Unlock the operator pages with a key. */
export async function unlock(view: View, key = "good"): Promise<void> {
  await fill(view, "ops-key-input", key);
  await click(view, "ops-unlock");
  // The console asks for its lists once the jobs have answered.
  await wait(20);
}

/** Click without waiting, inside an `act` the test already holds. */
export function tap(view: View, testId: string): void {
  find(view, testId)?.click();
}
