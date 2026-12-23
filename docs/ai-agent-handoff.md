# AI Agent Handoff

Living snapshot for the next agent. The authored backlog is [`docs/issues.yml`](docs/issues.yml). Guardrails are the `docs/guardrails` submodule. Do not copy either file here.

## Delivery status

| Item | Status |
|------|--------|
| Wave 1 (`RACE-001`–`RACE-005`) | Done. `RACE-006` (athlete watchlist) rejected and superseded by `RACE-014` zero-PII scope |
| Wave 3 (`RACE-007`–`RACE-013`) | Done (`RACE-011` rejected/superseded by `RACE-014`) |
| Wave 4 (`RACE-014`–`RACE-020`) | Done. Zero-PII catalog v1.0.0, change feed, batch sync, moderated submissions, 308 CAOP centroids, Tier 1A/1B adapters, server-side LLM enrichment, Tailwind UI overhaul + `/ops` + `/submit`, ops workflow repins, and `v1.0.0` release |
| Wave 5 (`RACE-021`–`RACE-028`) | Done. Working parsers for every Tier 1A source (270 events on the first live run), new sources, catalog fields, series, parishes, search discovery, same-origin web proxy, dark mode, UI review, and `v1.1.0` |
| Wave 6 (`RACE-029`–`RACE-030`) | Done. Editions kept apart, one change tracker, visible refresh errors, and `v1.2.0` |
| Wave 7 (`RACE-031`–`RACE-036`) | Done. Matching and merging, extraction, worker and VM file, type colours and screens, corrections and regulations, and `v1.3.0` |
| Quotes and review (`RACE-038`–`RACE-039`) | `RACE-038` done: quotes per fact, `LLM_WORKER`, meeting place, review list, distance table, error page. `RACE-039` done: `v1.4.0` |
| Near sort and submit (`RACE-040`–`RACE-041`) | Done: `sort=near`, `POST /api/v1/submissions/prefill`, the submit form, the year and month filter, the single place line, and `v1.5.0` |
| Login (`RACE-037`) | Open. It waits for a domain name with HTTPS |
| Web pack and complexity (`RACE-043`) | In progress on `feature-web-review-fixes`: complexity 8, headers, safe links, operator session, map consent, WCAG 2.2 AA browser tests |

## Commands / CI

```sh
sh scripts/check-ci-local.sh
```

Only the last line, `check-ci-local passed`, means success. The gate uses its own Compose project (`sports-gate`), ports, and volumes.

Runs test Postgres, pin/threshold/policy/suppression/scaffold/caller checks, API gates (`ruff`, `mypy`, `pylint`, `interrogate`, `import-linter`, `bandit`, `any-exprs`, `radon`, `pytest` with 95% branch coverage, `pip-audit`), OpenAPI breaking-change comparison with `origin/main`, TypeScript client drift, web gates (`tsc`, `eslint`, `knip`, Node unit tests with 95% line/branch coverage) in `node:24-bookworm-slim`, API/Web Docker builds, Compose stack smoke (`migrate` init + `api` + `worker` + `web`), Postgres dump/restore, and desktop, mobile, and 320 px Playwright projects with `@axe-core/playwright` (WCAG 2.2 AA, every impact) through `web/e2e/fixtures.ts`.

Pinned reusable workflows:
- `commondevops`: `v6.20.1` (`b42163fe5b4b922f545fb1811d0397ac1d70af08`)
- `containerdevops`: `6.17.1` (`0932e93c135aff3a2fc90c358cd45a8cdbc13f4a`) — PR image build + scan enabled (`CDO-DOCKLE-002` resolved upstream `apt-get dist-clean` and nginx `KEY_SHA512`)
- `pydevops`: `3.11.4` (`7fa606a1fea58cd82dd221a0befe37925bac22a5`)
- `nodedevops`: `1.4.0` (`7b21c748677de117970eaf8dfdc06b0c2c7fcc48`)

## Known pitfalls

- Verify release images with `gh attestation verify oci://ghcr.io/pirlruc/sports-scraper-<api|web>:<version> --owner pirlruc`. `--repo pirlruc/sports-scraper` fails with "verifying with issuer sigstore.dev", also for older releases.
- The release workflow publishes with the workflow token, which starts no other workflow. Publish the release again from a person (`gh release edit vX --draft`, then `--draft=false --latest`) so `images` runs on `release: published`.
- One source gave every option of the Maratona do Porto (drinks, T-shirt) a distance and the same three phases. The detail table and the "Rever" list show such races; fix them by hand or in the adapter.
- Host Node may be 22; web checks run inside `node:24-bookworm-slim`. `rollup` is overridden to `4.70.2` and Vite pinned to `6.4.6` for `npm audit`.
- `pydevops` Job 5 enforces **branch-only coverage >= 95%**, `radon` max CC <= 8, avg MI >= 60 / min MI >= 40, and mypy `any-exprs < 1.0` per 1k `cloc` SLOC. Never use `del param`, `json.loads()`, or `= Field(...)` without default (`Annotated[T, Field(...)]` keeps 0 `Any`s).
- The browser uses one origin. nginx forwards `/api/` to the address in `api-upstream.conf`, which a deployment can mount. The CSP allows only `'self'` and the one tile host, `tile.openstreetmap.org`.
- The API document publishes closed code lists. Adding a code to a list in a response is a breaking change for the gate, and `x-extensible-enum` does not clear it. A new calendar source needs a plan for `source_id` in `/api/v1/admin/runs`, such as a new field or a major version.
- Web tests need Node 24. On Node 22 several files fail to load.
- The release that `release.yml` creates does not start the image publish, because its token raises no event. A manual `images` run on the tag cancels one of its two lint jobs ([containerdevops #303](https://github.com/pirlruc/containerdevops/issues/303)). Until that is fixed, publish the release with a user token: `gh release edit <tag> --draft`, then `gh release edit <tag> --draft=false`.
- Run `issues-sync.py` right after a merge that marks issues as done. `scaffold-verify` fails on `main` while the backlog and GitHub differ.
- A test must not depend on the current day. Pass the day in, or build dates from it.
- Operator API key on `/ops` is strictly in-memory (`web/src/session.ts`); never reintroduce `sessionStorage` or `localStorage` persistence for secrets. Read it with `useOperator()`, and key operator queries with `operatorKey(session, ...)`, never with the key. The client middleware in `api/client.ts` forgets a key on any 401; `isRefused()` (401 or 403) is the only reason to show "A chave não foi aceite".
- ESLint fails any function, tests included, above cyclomatic complexity 8 (`NODE-CPLX-001`). `?.`, `??`, `||`, `&&`, default values, and JSX ternaries all count. Tests read the page through `src/test/dom.ts` (`text`, `attr`, `find`, `click`, `fill`, `unlock`) so they hold no branch of their own.
- Browser tests import `test` from `web/e2e/fixtures.ts`, never from `@playwright/test`. It fails a test on a console error, a page error, or a failed request, and answers map tiles itself. A test that causes an error on purpose lists it with `test.use({ expectedErrors: [...] })`. The seeded race's GPX is at `example.invalid`, so its elevation answers 502; the fixture lets only that one through.
- The CSP has no `style-src 'unsafe-inline'`. A style set with `setAttribute("style")` or a `style="..."` in HTML is blocked and fails the browser tests; set styles through `element.style` or a class.
- Map tiles load only after "Mostrar mapa" (`web/src/map/consent.ts`, memory only). Unit tests in one file share that state: the first test that clicks `show-map` allows the map for the rest of the file.
- `scripts/openapi-diff.sh` honors `APP-HTTP-004` major-version bump exemptions when `info.version` major increments.
- The API and the worker mount one volume at `/opt/sports/.cache`. The root filesystem is read-only in `docker-compose.prod.yml`, so a new writable path needs a volume or `tmpfs`.
- The two worker lanes share one advisory lock on purpose. The delay per site lives in process memory, and `expire_orphans` relies on nothing else running while the lock is held.
- The gate mounts the checkout into containers. Docker Desktop refuses folders under `/tmp`, so keep a second worktree under the ignored `.cache/`.
- `ops` needs the secret `GUARDRAILS_READ_TOKEN`, because guardrails is private. When `ignore-horizon`, `scaffold-verify`, and `threshold-drift` fail together with "could not read Username", the token has expired.
- Live multi-discipline event pages (e.g. road + walk sharing `10 km` / `21.1 km`) are disambiguated in `pipeline_children.py` and DB upserts in `pipeline.py`/`worker.py` run inside `session.begin_nested()` savepoints so one bad row cannot poison the worker session.
- `trilhoperdido.com` and `recordepessoal.pt` can exceed Docker Desktop's 5s DNS resolver timeout (`[Errno -3] Try again`).

- Search providers (`SEARCH_API_KEY`) are tested offline only. Check the first live run in `/ops`.
- Discovery without a key found no new race on the first live run: 45 candidates, mostly past or already listed races.
- `pipeline_changes.py` alone writes the change feed and moves `updated_at`. Wrap a new writer of events in `tracked()`.
- `settle_dates` in `pipeline.py` decides which source moves a date. Each link stores what its source said last.
- The next edition of a finished race is a new event. `is_next_edition` in `pipeline.py` decides: the stored race is over and the date is 180 days or more later.
- `matching.py` decides whether two events are one race. Its labelled pairs are in `test_matching.py`. Add a pair there before changing a rule. A plain score is not enough: "Mogadouro" and "Mourão" score 90.
- A merge takes the lock of the worker and answers 409 `catalog_busy` during a crawl. A merge cannot be undone.
- A new table that points at an event needs a line in `merging.py`, or its rows are deleted with the duplicate.
- `llm_wire.py` builds the schema for the model from `llm_schema.py`. Raise `_EXTRACTION_VERSION` in `llm.py` when either changes, so stored documents are read again. Gemini has been called live through the `openai` provider. Anthropic has not.
- `events.locked_fields` and `race_distances.is_locked` hold what the operator corrected. `tracked()` puts locked values back after every writer, so a writer needs no check of its own. `locks.py` lists the locks. A new editable field needs a line there, in `schema_edit.py`, and in `web/src/ui/edit/fields.ts`.
- `tracked()` locks the row of the event until the transaction ends. A correction waits 3 seconds for it and then answers 409 `event_busy`.
- `llm_evidence.keep_quoted` drops every fact in `QUOTED_FACTS`, distance, and phase whose quote is not in the text the model read. A new event fact that a model fills needs a line in `QUOTED_FACTS`, or it passes unchecked. Quotes are compared after `fold()`: NFKC, plain quotes and dashes, case, and spaces.
- The worker calls the model only with `LLM_WORKER=true` (`Settings.llm_for_worker`). The analysis of the operator ignores the switch.
- `review.py` backs `GET /api/v1/admin/review`. `missing` is a list of strings, not an enum, so a new code does not break the contract.
- `web/src/storage.ts` wraps `localStorage`. Use `browserStorage()`, never `window.localStorage`, because blocked site data throws and leaves a blank page. `CrashPanel` catches any other page failure.
- `analysis.py` ends its transaction before it calls the model, and it writes nothing to the event. Keep it so.
- `guard.py` is the only place that checks who calls an operator route.

- The regulation links of lap2go lead to a page that only holds a link to the document, so the analysis finds nothing there. Upload the PDF instead.
- Gemini (`gemini-3.5-flash-lite`) answered three real regulations in 3 to 5 seconds. Prices and dates were right, but it once stated chip timing that the document does not mention.
- `gemini-helium` on the same regulations took 28 to 34 seconds against 3.5 to 5.5, found 4 to 5 quoted facts against 2 to 5, and gave the same 12 Lisboa phases on every run where Flash-Lite once gave 6. It costs about five times more per token. The model is the operator's choice, `LLM_MODEL`; the local stack uses `gemini-helium` since 2026-12-22.
- Island districts in the gazetteer are named after the island ("Ilha da Madeira"). `place.ts` `districtRegion` maps them to the "Madeira" and "Açores" entries of the district list.
- Docker Desktop's DNS drops lookups for minutes at a time. Image builds then fail on `uv sync`, and e2e map pages time out waiting for tiles. Check with `docker run --rm busybox nslookup pypi.org`, wait, and build the gate images alone before the gate.
- `e2e/edit.spec.ts` must not type long digit runs: the personal-data guard reads nine digits starting with 2 or 9 as a phone number.
- `POST /api/v1/submissions/prefill` is public and may spend the model budget. It is limited to 5 a minute per client; keep the app unpublished until `RACE-037`.

## Browser storage

| Where | Key | Holds | Lifetime |
|-------|-----|-------|----------|
| `localStorage` | `favoritas.v1` | Ids of saved races, no personal data | Until the reader removes them or clears site data |
| `localStorage` | `tema.v1` | `light` or `dark`; absent means the system theme | Until the reader changes it or clears site data |
| Memory (`session.ts`) | operator key | The operator API key, a secret | Until "Sair", a 401, or a reload |
| Memory (`map/consent.ts`) | map consent | Whether the reader asked for the map | Until a reload |

The web app uses no `sessionStorage`, IndexedDB, cookie, or service worker. A new key needs a row here.

## Suggested next work

- Finish `RACE-043`: push `feature-web-review-fixes`, open the PR, and wire the hosted browser tests through `nodedevops` `node-e2e` on every pull request.
- The seeded race could serve a local GPX, so the browser tests need no allowed 502 for its elevation. That change belongs to `api/`.
- Deploy `v1.5.0` to the test VM with the guide in the README.
- Login, `RACE-037`. Until then, do not publish a port of the test VM.
- `skadi-api` keeps the id of a merged race. Its team data can move to the new id when it reads `merged` in the change feed. That work belongs to its repository.

- Run Tavily, and Brave if a key exists, on the same 20 queries. Keep the one that finds more new official pages.
- Find more Azores sources. Coverage there is thin.
- Monitor weekly scheduled runs (`security.yml` Scorecard, `mutation-node.yml` StrykerJS) and live Tier 1A worker syncs.
- The separate team service (`skadi-api`) consumes `GET /api/v1/events?ids=...&updated_since=...` and `GET /api/v1/events/changes`.

## Recent history

- `feature-web-review-fixes` (`RACE-043`): `feat(web): meet the complexity limit and close the web pack gaps`, `fix(web): hide the server version and tighten the page headers`, `test(e2e): check WCAG 2.2 AA, the keyboard, the headers, and a clean console`.

- PRs #222 and #226 (`RACE-040`) shipped as `v1.5.0`: nearest-first sort, submit pre-fill from a page address, required marks, dates picked year, month, then day, and one place line linked to Google Maps.
- CodeQL alert 85 (`py/full-ssrf`, the pre-fill) was dismissed as a false positive with the maintainer's approval: the fetch goes through `SafeClient`.
- PR #214 (quotes, review list, meeting place) shipped as `v1.4.0`. It was asked as v1.3.1; new fields make it a minor release.
- Wave 7 PRs #186–#191 merged to `main` and shipped as `v1.3.0`. `main` takes merge commits only, from a branch that is up to date.
- Wave 5 PRs #155–#168 merged to `main`. The 12 events of v1.0.x came from broken selectors, not from missing pages.
- Discovery runs have their own list, `/api/v1/admin/discovery-runs`, so the contract of `/api/v1/admin/runs` did not change.
- Wave 4 PRs #122–#127 merged to `main`: zero-PII v1.0.0 catalog schema & API, backend/HTTP/Compose hardening, Tier 1A/1B sources + server-side LLM enrichment, Tailwind explorer overhaul, and detail/calendar/map/agenda/ops/submit views with 20 Playwright + axe-core checks.
- Ops repins (`commondevops v6.20.1`, `containerdevops 6.17.1`, `nodedevops 1.4.0`), PR image build+scan re-enabled, backlog reconciled, and `v1.0.0` / `v1.0.1` released.
- Live Docker scrape fix: disambiguated duplicate `normalized_name` distances per event, extracted `pipeline_windows.py`, and isolated per-event/detail/job DB writes with SQLAlchemy savepoints.

*Last updated: 2026-12-23 — RACE-043 web pack work on `feature-web-review-fixes`.*
