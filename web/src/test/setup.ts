import { registerHooks } from "node:module";
import { JSDOM } from "jsdom";

const MAP = /(\/\/# sourceMappingURL=data:application\/json;base64,)([\w+/=]+)/;

/**
 * Map the start of a compiled module to line 1 of its source. The compiler puts the JSX runtime
 * first and maps it to the first JSX line, so coverage counted every line above it as not run.
 * An all-zero segment adds that one point and moves no other.
 */
function mapFromLineOne(code: string): string {
  return code.replace(MAP, (_all, head: string, data: string) => {
    const map = JSON.parse(Buffer.from(data, "base64").toString()) as { mappings: string };
    map.mappings = `AAAA,${map.mappings}`;
    return head + Buffer.from(JSON.stringify(map)).toString("base64");
  });
}

registerHooks({
  load(url, context, nextLoad) {
    const loaded = nextLoad(url, context);
    return url.includes("/src/") && loaded.source
      ? { ...loaded, source: mapFromLineOne(String(loaded.source)) }
      : loaded;
  },
});

const view = new JSDOM("<!doctype html><html><body></body></html>", { url: "http://127.0.0.1/" })
  .window;

function install(name: string, value: unknown): void {
  Object.defineProperty(globalThis, name, { value, configurable: true, writable: true });
}

// jsdom has no media queries. The tests see a system with a light theme.
Object.defineProperty(view, "matchMedia", {
  value: () => Object.assign(new view.EventTarget(), { matches: false }),
});

// jsdom has no layout, so there is nothing to scroll.
Object.defineProperty(view, "scrollTo", {
  value: () => undefined,
  configurable: true,
  writable: true,
});

view.Element.prototype.scrollIntoView = () => undefined;

install("window", view);
install("document", view.document);
install("navigator", view.navigator);
install("sessionStorage", view.sessionStorage);
install("Element", view.Element);
install("HTMLElement", view.HTMLElement);
install("HTMLInputElement", view.HTMLInputElement);
install("HTMLFormElement", view.HTMLFormElement);
install("HTMLButtonElement", view.HTMLButtonElement);
install("Event", view.Event);
install("Node", view.Node);
install("IS_REACT_ACT_ENVIRONMENT", true);
