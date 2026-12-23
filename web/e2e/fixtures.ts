/**
 * Every browser test runs through this `test`. It fails a test on a console error, an uncaught
 * page error, or a failed request, and it answers map tiles itself, so no test reaches the
 * network (APP-TEST-002, WEB-TEST-002). A CSP violation is a console error, so a blocked inline
 * style fails the test too.
 */
import AxeBuilder from "@axe-core/playwright";
import { expect, test as base, type Page } from "@playwright/test";

export { expect };

const TILE_HOST = "https://tile.openstreetmap.org/";
// A transparent 1x1 PNG.
const TILE = Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=", "base64");
// A navigation cancels the requests of the page it leaves. That is not a failure of the page.
const LEFT_BEHIND = "net::ERR_ABORTED";

const WCAG_TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"];

/**
 * The seeded race keeps its GPX at example.invalid, so the API never reaches the network for it
 * and answers its elevation with 502. The page shows no profile then. Only that answer is let
 * through: the console names the status, and the location names the address.
 */
const SEEDED_GPX = /status of 502 .*\/api\/v1\/distances\/[^/]+\/elevation$/;

interface Options {
  /** Console errors that this test causes on purpose, such as a refused key. */
  expectedErrors: readonly RegExp[];
}

interface Fixtures {
  /** The tile requests the page made. */
  tiles: string[];
  watchPage: void;
}

export const test = base.extend<Options & Fixtures>({
  expectedErrors: [[], { option: true }],
  tiles: async ({ page }, use) => {
    const asked: string[] = [];
    await page.route(`${TILE_HOST}**`, async (route) => {
      asked.push(route.request().url());
      await route.fulfill({ status: 200, contentType: "image/png", body: TILE });
    });
    await use(asked);
  },
  watchPage: [
    async ({ page, tiles, expectedErrors }, use) => {
      void tiles;
      const problems: string[] = [];
      const allowed = [SEEDED_GPX, ...expectedErrors];
      page.on("console", (message) => {
        const said = `${message.text()} ${message.location().url}`;
        if (message.type() === "error" && !allowed.some((pattern) => pattern.test(said))) {
          problems.push(`console: ${said}`);
        }
      });
      page.on("pageerror", (error) => problems.push(`page error: ${error.message}`));
      page.on("requestfailed", (request) => {
        const reason = request.failure()?.errorText ?? "";
        if (reason !== LEFT_BEHIND) {
          problems.push(`request failed: ${request.method()} ${request.url()} ${reason}`);
        }
      });
      await use();
      expect(problems, "the page logged errors or lost requests").toEqual([]);
    },
    { auto: true },
  ],
});

/** WCAG 2.2 AA, every impact. */
export async function expectAccessible(page: Page, where: string, rules: Record<string, { enabled: boolean }> = {}): Promise<void> {
  const { violations } = await new AxeBuilder({ page }).withTags(WCAG_TAGS).options({ rules }).analyze();
  expect(violations.map((item) => `${item.id} (${item.impact}): ${item.nodes.map((node) => node.target.join(" ")).join(", ")}`), `a11y violations on ${where}`).toEqual([]);
}

/** Press Tab until `selector` has the focus. Only the keyboard moves. */
export async function tabTo(page: Page, selector: string, limit = 120): Promise<void> {
  for (let step = 0; step < limit; step += 1) {
    await page.keyboard.press("Tab");
    if (await page.evaluate((wanted) => document.activeElement?.matches(wanted) === true, selector)) {
      return;
    }
  }
  throw new Error(`Tab never reached ${selector}`);
}
