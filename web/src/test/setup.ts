import { JSDOM } from "jsdom";

const view = new JSDOM("<!doctype html><html><body></body></html>", { url: "http://127.0.0.1/" }).window;

function install(name: string, value: unknown): void {
  Object.defineProperty(globalThis, name, { value, configurable: true, writable: true });
}

install("window", view);
install("document", view.document);
install("navigator", view.navigator);
install("sessionStorage", view.sessionStorage);
install("HTMLElement", view.HTMLElement);
install("HTMLInputElement", view.HTMLInputElement);
install("HTMLFormElement", view.HTMLFormElement);
install("HTMLButtonElement", view.HTMLButtonElement);
install("Event", view.Event);
install("Node", view.Node);
install("IS_REACT_ACT_ENVIRONMENT", true);
