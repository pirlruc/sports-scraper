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
| Web pack and complexity (`RACE-043`) | Done: complexity 8, headers, safe links, operator session, map consent, WCAG 2.2 AA browser tests |
| Guardrails 1.23.0 and ops pins (`RACE-OPS-001`, `RACE-OPS-002`, `RACE-POLICY-001`, `PYDEVOPS-001`) | Done (PR #239) |
| Review fixes and change feed (`RACE-042`, `RACE-044`) | Done (PR #251). `APP-HTTP-006` is a deviation until 2.0.0 (`RACE-037-T6`) |
| Release (`RACE-045`) | Done: `v1.6.0`, images published from the tag push, `release.env` attached |
| Hosted proxy check, Dependabot registry, Stryker, shared Python mutation (`RACE-046`, `RACE-047`, `RACE-049`, `PYDEVOPS-002`) | Done |
| Model profiles (`RACE-048`) | Done: a model, key, and budget per use, in `/ops/modelos` or `.env` |
| Cards with photos (`RACE-050`) | Done |
| Operator page and filters (`RACE-051`) | Done |
| Release v1.7.0 (`RACE-052`) | Done: review fixes, national calendars, library updates, `v1.7.0` |
| Release v1.7.1 (`RACE-055`) | Done: the API image without SQLite, TypeScript hold (`RACE-054`), `v1.7.1` |
| Model variable names (`RACE-056`) | Done: `LLM_DEFAULT_*` and `LLM_REGULAMENTO_*`, `v1.8.0`. The old names go away in 2.0.0 (`RACE-056-T2`) |
| Wave 9: review fixes, circuits in the edit page, weekly rescan (`RACE-057`–`RACE-060`) | Done: `v1.9.0` |
| Next Python and Node lines (`RACE-053`) | Open. Python 3.13 stays until the `PY-RUN-003` review in 2027-04 |

## Commands / CI

```sh
sh scripts/check-ci-local.sh
```

Only the last line, `check-ci-local passed`, means success. The gate uses its own Compose project (`sports-gate`), ports, and volumes.

It runs, in this order: the test Postgres; `git fetch origin main`; the pin, threshold-drift, and workflow-caller checks; Gitleaks over the history; the scaffold checks from the pinned commondevops; the suppression diff; `scripts/run-ops-local.sh` for `ops.yml` (docs, policy, migration round trip, pins, scaffold-verify, threshold-drift, suppressions) and for `release.yml` (version preflight); the OpenAPI comparison with the base through the pinned script; the API gates as pydevops 4.1.0 runs them (`ruff`, `mypy`, `pylint` with `PYTHONPATH=src:tests`, `interrogate`, `pydoclint`, `bandit`, `radon`, vulture, deptry, the `ci` Hypothesis profile, `pip-audit`, `alembic check`, `pytest` with 95% branch coverage); the web gates in `node:24-bookworm-slim` (`npm audit`, ESLint, Prettier `format:check`, knip, `tsc`, the unit tests with 95% line and branch coverage, schema drift, strict tsconfig); hadolint, base age, size, dive, Trivy, and dockle (no exemption) for both images; the Compose file for a virtual machine; the root Compose stack with the header checks of `images.yml`; the backup and restore scripts (ShellCheck and shfmt in pinned images, the same stores as the Compose volumes, and a round trip of the seeded stack that compares the rows of every table); and the Playwright projects plus the axe check of `node-e2e`, from the pinned nodedevops scripts and image. It ends by checking that every job of `.github/workflows` was run or printed as `skipped: <job> (reason)`. The skipped ones are image-guard, the two publish jobs, dependency-review, CodeQL, Scorecard, and the weekly mutation jobs.

Pinned reusable workflows:
- `commondevops`: `v6.33.0` (`f7932e71ccde0323e83423dc58a2633d8d1a6341`)
- `containerdevops`: `6.27.0` (`ddad4e921bbc52089d9b18ca6f1886cf6a3065ef`)
- `pydevops`: `4.1.0` (`c062711dfefb96233b34f7ed4cd115f080213a96`)
- `nodedevops`: `1.11.0` (`1a9ec968f5df5572ad839592a792e703b1f1d4de`)
- Guardrails `1.23.0` (`dbf920f`) and scaffold `1.23.0` (`6147210`); `docs/pins.yml` holds them.

Required checks to expect on a pull request: `ci / python-quality`, `web-ci / node-quality`, `web-ci / browser`, `web-ci / schema-drift`, `openapi / openapi-diff`, `images / required`, and `ops / required`. The default-branch ruleset names them.

## Known pitfalls

- Verify release images with `gh attestation verify oci://ghcr.io/pirlruc/sports-scraper-<api|web>:<version> --owner pirlruc`. `--repo pirlruc/sports-scraper` fails with "verifying with issuer sigstore.dev", also for older releases.
- `docker-compose.prod.yml` pins both images by `SPORTS_VERSION` plus `SPORTS_API_DIGEST` and `SPORTS_WEB_DIGEST`. The `release-env` job of `release.yml` attaches them as `release.env`, and the operator runs with `COMPOSE_ENV_FILES=.env,release.env`. The local gate runs the locally built images through `.cache/prod-local-images.yml`, which swaps in their tags.
- `scripts/backup.sh` and `scripts/restore.sh` list `STORES` (backed up) and `EXCLUDED` (`sports_cache`, rebuildable). A new named volume in either Compose file fails `scripts/check-backup.sh` until it is in one list. `scripts/restore-check.sh`, called by the shared restore workflow, restores a backup of the seeded stack into an empty one and compares rows and triggers. A restore never disables triggers.
- `.git-blame-ignore-revs` lists the two Prettier commits. Add a later formatting-only commit there.
- A release made with the workflow token raises no `release: published` event, so `release.yml` calls `images.yml` itself on the tag push and `common-release-digests` writes the digests into the release notes. Nobody republishes by hand.
- A page line such as `20 km: Água + Powerade`, a glued line (`1 loopx42,195 km`), or a T-shirt line used to become a distance (finishers.com, Maratona do Porto). `adapters_lines` now skips them (`_SUPPLY`, `_GLUED`, `_NOT_A_RACE`); `tests/fixtures/finishers_event.html` is a trimmed copy of the page. A new such line shape needs a fixture and a pattern there.
- The change feed is stamped at commit time, not at insert. Deferred constraint triggers on `event_changes` and `events` take `pg_advisory_xact_lock(814002)` (`LOCK_KEYS["event_feed"]`) and set `feed_seq` from the sequence `event_feed_seq` (starts at 2^32; older rows keep values below it). Cursors are `v2|<feed_seq>|<fingerprint>`; the old `(detected_at, id)` cursor still decodes. `resume_cursor` is additive; `skadi-api` should store it. Tests that must set `updated_at` or `detected_at` by hand use `backdate()` in `tests/rows.py`, because the triggers overwrite those columns. A restore with triggers disabled keeps the provisional values; run the stamping statement of migration `a3c7e9f1b254` afterwards.
- Migrations run with `lock_timeout=5000` (`alembic/env.py`). Backfills commit in batches inside `autocommit_block`; keep them restartable.
- API keys must be at least 24 characters (`MIN_KEY_LENGTH`). The test key is `test-api-key-0123456789ab`; `docker-compose.smoke.yml` needs the same value.
- `guard` is a FastAPI dependency (`GUARDED`): a wrong key gets 401 before field validation, and only refused keys count toward `REFUSED_PER_MINUTE`. The API sets its own security headers (`security_headers.py`); a proxy that adds the same ones can duplicate them.
- The pre-fill reads the page without the cache, stops at 25 s with 504 `prefill_timeout`, and spends its own daily budget (`LLM_PREFILL_DAILY_BUDGET`, default 10). Keep nginx's limit for that route above 25 s. `python -m sports_api.cache_prune` (also a daily tick of the worker) deletes the rows that nobody fetched for 180 days, and every body without a row.
- Per-host and per-origin memory (`httpclient`, robots rules, elevation clients, schema refusals) lives in `BoundedMap` (size cap, TTL). Do not add a plain module-level dict that grows with input.
- Request length limits are validators (`schema_limits.at_most`), not `Field(max_length=...)`: the oasdiff gate counts a published request `maxLength` as breaking. Opening a code list in a response (removing its enum) is breaking too, so `vocab.py` lists stay closed.
- The `merged` change's `new_value` is JSON: `{"event_id": <kept>, "distances": {<gone distance>: <kept distance>}}`.
- The demo race's GPX URL is `https://example.invalid/serra.gpx`; `elevation.py` serves the bundled `data/serra.gpx` for that exact URL only, so the browser tests need no allowed 502.
- `tests/` has no `__init__.py`: pydevops puts `tests/` itself on the path, so a test imports a helper as `from rows import make_event`, and `pythonpath = ["."]` lets tests import `scripts/`. A helper must not be named like a stdlib module. vulture skips a path with `build` or `dist` in it, so no module is named that way. Keep `httpx2` in the dev group: Starlette's test client warns without it, and the warning breaks the Hypothesis check.
- Docker on the development machine: Docker Desktop for Linux stops the engine whenever its window process exits, which happened six times on 2026-12-23. Use the host engine: `DOCKER_CONTEXT=default sh scripts/check-ci-local.sh`. If its containers cannot reach the Trivy database, set `CONTAINER_LOCAL_TRIVY_DOCKER_ARGS="--network host"`.
- The weekly `mutation-node.yml` runs Stryker with the command runner, which has no per-test coverage: every mutant runs the whole test command. `npm run test:mutation` therefore runs only the unit tests next to the mutated modules, in one process (`--experimental-test-isolation=none`; Node 22 does not know the short flag), with `concurrency: 4` as on the hosted runner. Stryker counts a timeout as killed, so a run where every mutant times out reports 100%: read the `# timeout` column, not only the score. The first dispatch (2026-12-23) timed out every mutant with the full `npm test` and was cancelled at 60 minutes; the fixed setup scores 88.8% (floor 70) in about 4 minutes locally. Stryker needs `ps`, which the slim Node image lacks: run it in `node:24-bookworm`. `fc.assert` of fast-check 5 returns a promise, so await it; the lint rule `no-floating-promises` fails otherwise.
- The weekly `mutation-python.yml` calls the pydevops `python-mutation.yml`, which starts the database of `api/docker-compose.test.yml` and mutates `textutil`, `gazetteer`, and `prose`. The shared job has no token for the private guardrails submodule, so `api/mutation-profile.yml` holds a copy of the floor and `scripts/check-threshold-drift.sh` compares them. mutmut starts one process per CPU, so `tests/conftest.py` gives each one a database of its own. With a shared one they wait for each other, and mutmut counts the wait as a timeout, which it scores as a kill.
- `rescan.yml` runs weekly on `ghcr.io/pirlruc/sports-scraper-<api|web>:latest`, which a release pushes. A red run means that the released image has a new finding with a fix: release a patch. It does not scan the PostgreSQL image, whose `gosu` binary has findings that only a new upstream image can clear.
- `sleep` in a changed line counts as a suppression for `scripts/check_suppressions.py`, which reads commits and not the working tree. Wait for the thread or drive the clock in a test (`tests/test_deadlines.py`).
- A browser test waits for an element before it presses a key. `goto` can return before React draws the page.
- `eol-watch.yml` runs monthly and opens an issue 90 days before the Python or Node release in use reaches its end of life. Dependabot ignores TypeScript 6 and later, because `openapi-typescript` accepts only 5.x (deviation `SC-DEP-003`, `RACE-054`). A Dependabot pull request that moves only the Node image or `@types/node` is not merged as it is (`RACE-053`): take its other updates by hand.
- `common-migration` seeds one row in every table from `api/scripts/migration_rows.py`, which reads the schema itself. A new CHECK that compares two columns needs a line in `SECOND` there.
- Every index of a migration is also declared in the models, because `alembic check` compares them.
- Host Node may be 22; web checks run inside `node:24-bookworm-slim`. `rollup` is overridden to `4.70.2` and Vite pinned to `6.4.6` for `npm audit`.
- `pydevops` 4.1.0 enforces **branch-only coverage >= 95%**, `radon` max CC <= 8, avg MI >= 60 / min MI >= 40, and mypy `any-exprs < 1.0` per 1k `cloc` SLOC. Never use `del param`, `json.loads()`, or `= Field(...)` without default (`Annotated[T, Field(...)]` keeps 0 `Any`s).
- The browser uses one origin. nginx forwards `/api/` to the address in `api-upstream.conf`, which a deployment can mount. The CSP allows only `'self'` and the one tile host, `tile.openstreetmap.org`.
- The API document publishes closed code lists. Adding a code to a list in a response is a breaking change for the gate, and `x-extensible-enum` does not clear it. A new calendar source needs a plan for `source_id` in `/api/v1/admin/runs`, such as a new field or a major version.
- Web tests need Node 24. On Node 22 several files fail to load.
- Run `issues-sync.py` right after a merge that marks issues as done. `scaffold-verify` fails on `main` while the backlog and GitHub differ.
- A test must not depend on the current day. Pass the day in, or build dates from it.
- Operator API key on `/ops` is strictly in-memory (`web/src/session.ts`); never reintroduce `sessionStorage` or `localStorage` persistence for secrets. Read it with `useOperator()`, and key operator queries with `operatorKey(session, ...)`, never with the key. The client middleware in `api/client.ts` forgets a key on any 401; `isRefused()` (401 or 403) is the only reason to show "A chave não foi aceite".
- ESLint fails any function, tests included, above cyclomatic complexity 8 (`NODE-CPLX-001`). `?.`, `??`, `||`, `&&`, default values, and JSX ternaries all count. Tests read the page through `src/test/dom.ts` (`text`, `attr`, `find`, `click`, `fill`, `unlock`) so they hold no branch of their own.
- Browser tests import `test` from `web/e2e/fixtures.ts`, never from `@playwright/test`. It fails a test on a console error, a page error, or a failed request, and answers map tiles itself. A test that causes an error on purpose lists it with `test.use({ expectedErrors: [...] })`.
- The CSP has no `style-src 'unsafe-inline'`. A style set with `setAttribute("style")` or a `style="..."` in HTML is blocked and fails the browser tests; set styles through `element.style` or a class.
- Map tiles load only after "Mostrar mapa" (`web/src/map/consent.ts`, memory only). Unit tests in one file share that state: the first test that clicks `show-map` allows the map for the rest of the file.
- `common-openapi-diff` (the pinned `openapi-diff.sh`) honors `APP-HTTP-004` major-version bump exemptions when `info.version` major increments. The repository keeps no copy.
- The API and the worker mount one volume at `/opt/sports/.cache`. The root filesystem is read-only in `docker-compose.prod.yml`, so a new writable path needs a volume or `tmpfs`.
- The two worker lanes share one advisory lock on purpose. The delay per site lives in process memory, and `expire_orphans` relies on nothing else running while the lock is held.
- The gate mounts the checkout into containers. Docker Desktop refuses folders under `/tmp`, so keep a second worktree under the ignored `.cache/`.
- `ops` needs the secret `GUARDRAILS_READ_TOKEN`, or `DEPENDABOT_GITHUB_TOKEN` as the fallback, because guardrails is private. When `policy`, `scaffold-verify`, and `threshold-drift` fail together with "could not read Username", the token has expired.
- Live multi-discipline event pages (e.g. road + walk sharing `10 km` / `21.1 km`) are disambiguated in `pipeline_children.py` and DB upserts in `pipeline.py`/`worker.py` run inside `session.begin_nested()` savepoints so one bad row cannot poison the worker session.
- `trilhoperdido.com` and `recordepessoal.pt` can exceed Docker Desktop's 5s DNS resolver timeout (`[Errno -3] Try again`).

- `portugal_running` is an EventON calendar (`adapters_eventon.py`): days are UTC seconds in `data-time`, and each kind of label has its own `data-filter`. `aminhacorrida` is one JSON list (`adapters_aminhacorrida.py`) with `has_pages = False`, so no race page is read. A source whose calendar has every fact sets the same flag.
- `dependency-review` refuses `pylint` 4.2.1: it reads GPL-2.0-or-later as the denied GPL-2.0-only. The lock holds 4.2.0 until the shared workflow tells them apart.
- `@playwright/test` and the browser image in `web-ci.yml` must have the same version. Dependabot moves only the first.
- Search providers (`SEARCH_API_KEY`) are tested offline only. Check the first live run in `/ops`.
- Discovery without a key found no new race on the first live run: 45 candidates, mostly past or already listed races.
- `pipeline_changes.py` alone writes the change feed and moves `updated_at`. Wrap a new writer of events in `tracked()`.
- `settle_dates` in `pipeline.py` decides which source moves a date. Each link stores what its source said last.
- `phases.py` decides which enrollment phases count. Use `is_offered()` in SQL and `offered(event)` in Python, never `EnrollmentWindow` alone, or a withdrawn distance opens the sign-up.
- With two or more sources, the prices come from the stored phases (`_agree_on_prices`), and no source renames or resizes a stored distance (`_apply_distance_fields`).
- The next edition of a finished race is a new event. `is_next_edition` in `pipeline.py` decides: the stored race is over and the date is 180 days or more later.
- `matching.py` decides whether two events are one race. Its labelled pairs are in `test_matching.py`. Add a pair there before changing a rule. A plain score is not enough: "Mogadouro" and "Mourão" score 90.
- A merge takes the lock of the worker and answers 409 `catalog_busy` during a crawl. A merge cannot be undone.
- A new table that points at an event needs a line in `merging.py`, or its rows are deleted with the duplicate.
- `llm_wire.py` builds the schema for the model from `llm_schema.py`. Raise `_EXTRACTION_VERSION` in `llm.py` when either changes, so stored documents are read again. Gemini has been called live through the `openai` provider. Anthropic has not.
- `events.locked_fields` and `race_distances.is_locked` hold what the operator corrected. `tracked()` puts locked values back after every writer, so a writer needs no check of its own. `locks.py` lists the locks. A new editable field needs a line there, in `schema_edit.py`, and in `web/src/ui/edit/fields.ts`.
- `tracked()` locks the row of the event until the transaction ends. A correction waits 3 seconds for it and then answers 409 `event_busy`.
- `llm_evidence.keep_quoted` drops every fact in `QUOTED_FACTS`, distance, and phase whose quote is not in the text the model read. A new event fact that a model fills needs a line in `QUOTED_FACTS`, or it passes unchecked. Quotes are compared after `fold()`: NFKC, plain quotes and dashes, case, and spaces.
- `llm_profiles.model_profile(session, settings, use)` is the only place that decides which model answers (`worker`, `analysis`, `prefill`): the row in `llm_profiles`, then `LLM_WORKER_*`, `LLM_REGULAMENTO_*` (use `analysis`), or `LLM_PREFILL_*`, then `LLM_DEFAULT_*`. The names from before 1.8.0 (`LLM_*`, `LLM_ANALYSIS_*`) are read by `config._renamed` and by both Compose files until 2.0.0. A key goes only to the address it was given for. Keys are sealed with `SETTINGS_KEY` (`settings_vault.py`), and 422 answers never repeat the request (`_invalid_request`).
- With a worker key, every new or changed race page passes through the model once (`read_document`, digest per URL and model). A race without a page of its own is read from its calendar entry under the URL `listing:<source>:<id>`. The worker reads regulations by rules only.
- `read_document` asks the model before any row is locked, and `apply_reading` stores the answer. Keep the call outside `tracked()`: `ask_about` commits the session before it asks.
- `display_name` of an event or a distance is a tidied spelling. Show `title`, never `name`, and match by `name`: `tidy.shown_name` drops a spelling with other letters or numbers.
- `circuits.py` is the only list of named circuits. A new series needs a line in `_SERIES`; an association needs none when its name ends in its district.
- `circuits` is a list with a lock like any single field. The form sends one name per line (kind `lines` in `Field.tsx`), `typed_circuits` keeps names that no rule knows, and the analysis only adds.
- `places.py` settles the municipality and the village: "concelho de X" in the text wins over the name of the race, because names such as Lousa exist in several municipalities.
- `cardFacts.ts` decides what a card shows, and `places/photos.ts` which photo. The photos are a reviewed choice in `api/scripts/place_photos.csv`, not the first hit of a search. Commons answers 429 to fast clients, so the script waits.
- `web/src/ui/ops/queries.ts` holds every read of the operator pages. A new panel uses a hook from there, so the tabs and the panels share one request.
- `review.py` backs `GET /api/v1/admin/review`. `missing` is a list of strings, not an enum, so a new code does not break the contract.
- `web/src/storage.ts` wraps `localStorage`. Use `browserStorage()`, never `window.localStorage`, because blocked site data throws and leaves a blank page. `CrashPanel` catches any other page failure.
- A download never waits with a lock or a transaction: a request passes `release=True` to `fetch_cached`, and the crawler commits before `crawl.fetch`. `download_deadline(seconds)` in `httpclient.py` bounds redirects, policy files, and waits together. `DownloadDeadlineError` is never kept as the policy of a site.
- `analysis.py` ends its transaction before it calls the model, and it writes nothing to the event. Keep it so.
- `guard.py` is the only place that checks who calls an operator route.

- The regulation links of lap2go lead to a page that only holds a link to the document, so the analysis finds nothing there. Upload the PDF instead.
- Gemini (`gemini-3.5-flash-lite`) answered three real regulations in 3 to 5 seconds. Prices and dates were right, but it once stated chip timing that the document does not mention.
- On 15 race pages of 8 sources (2026-12-24), `gemini-3.1-flash-lite` found all 36 distances that at least two of three models agreed on, in 3.3 s (median). `gemini-helium` also found 36, in 22.6 s. `gemini-3.5-flash-lite` found 13, and none on six pages where the others found some. Use 3.1 for `worker` and `prefill`. It wrote a price of 0 where a page has none, so `keep_quoted` asks for a quote that says free. `gemini-2.5-flash-lite` answers 404 with this key.
- `gemini-helium` on the same regulations took 28 to 34 seconds against 3.5 to 5.5, found 4 to 5 quoted facts against 2 to 5, and gave the same 12 Lisboa phases on every run where Flash-Lite once gave 6. It costs about five times more per token. It cannot answer the pre-fill within 25 s, so give `prefill` a faster model.
- Island districts in the gazetteer are named after the island ("Ilha da Madeira"). `place.ts` `districtRegion` maps them to the "Madeira" and "Açores" entries of the district list.
- Docker Desktop's DNS drops lookups for minutes at a time. Image builds then fail on `uv sync`, and e2e map pages time out waiting for tiles. Check with `docker run --rm busybox nslookup pypi.org`, wait, and build the gate images alone before the gate.
- `e2e/edit.spec.ts` must not type long digit runs: the personal-data guard reads nine digits starting with 2 or 9 as a phone number.
- The machine's default `node` may be 22; the web tests need Node 24 (`engines`) and fail under 22 with `ERR_INVALID_RETURN_PROPERTY_VALUE` from the test load hook. The local gate runs the web gates in `node:24-bookworm-slim`; put a Node 24 first on `PATH` for direct `npm test` or Stryker runs.
- The API image is built without SQLite: `api/Dockerfile` writes the package list of the Python base image again without it. If the base image changes the name `.python-rundeps`, the build stops there.
- Dependabot needs `registries` on every entry of `dependabot.yml` to clone the private `github-scaffold` submodule. `@stryker-mutator/core` pins `minimatch` and, through `typed-rest-client`, `qs`, so `web/package.json` overrides both under it.
- The response code lists are closed enums until 2.0.0 (deviation `APP-HTTP-006`). A new source, job kind, or rejection code is added to its enum in a minor release; the oasdiff gate treats removing a code or opening a list as breaking.
- The API trusts `X-Forwarded-For` only from the `proxy` network (`PROXY_SUBNET`, default 10.213.77.0/28, web and api only; APP-HTTP-007). Never set `FORWARDED_ALLOW_IPS` to `*`. The `proxy-trust` job of `ops.yml` and the local gate run `scripts/check-proxy-trust.sh` on the production Compose file.
- Each stack on a machine needs its own `PROXY_SUBNET`. The local gate uses 10.213.77.16/28, the restore check .32 and .48, and the proxy check .64, so a stack on the default can stay up.
- A production upgrade needs `release.env` from the release next to `.env`: `docker-compose.prod.yml` requires `SPORTS_VERSION` and both image digests. Take a backup with `scripts/backup.sh` and check it before upgrading.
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

- Gemini quotas are per Google Cloud project, so the pre-fill key needs its own project to be limited on its own.
- Deploy `v1.9.0` to the test VM with the guide in the README. It needs the `LLM_DEFAULT_*` names in `.env` by 2.0.0.
- Login, `RACE-037`. Until then, do not publish a port of the test VM.
- `skadi-api` reads the change feed with a timestamp watermark. It can store `resume_cursor` instead; that work belongs to its repository.

- Run Tavily, and Brave if a key exists, on the same 20 queries. Keep the one that finds more new official pages.
- `RACE-053`: move Node, and in 2027-04 Python, in CI, tests, types, and images in one change.
- Find more Azores sources. Coverage there is thin.
- Watch the weekly runs (`security.yml` Scorecard) and live Tier 1A worker syncs.
- The separate team service (`skadi-api`) consumes `GET /api/v1/events?ids=...&updated_since=...` and `GET /api/v1/events/changes`.

## Recent history

- `feature-release-1-9-0` (`RACE-060`): `rescan.yml`, PostgreSQL 18.7, pylint comments that were no longer needed, and `v1.9.0`.
- `feature-model-variable-names` (`RACE-056`): clearer names for the model variables, and `v1.8.0`.
- `feature-release-1-7-1` (`RACE-055`): `v1.7.1`, after PR #296 took SQLite out of the API image and recorded the TypeScript hold.
- `feature-release-1-7-0` (`RACE-052`): review fixes (values that cannot be stored, races of several days, malformed links), both national calendars, library updates in place of Dependabot PR #286, and `v1.7.0`.
- `feature-operator-ui` (`RACE-051`, `RACE-048-T2`): tabs in `/ops`, the padlock in the header, "Editar" on every race, one filter panel, and the circuit filter.
- `feature-event-cards` (`RACE-050`): days, village, deadline, and named circuits in the summary; new cards with a photo of the municipality.
- PR #287 (`RACE-048`): one model, key, and budget per use, and the crawler's mandatory model step.
- `feature-wave8-closeout` (`RACE-046`, `RACE-047`, `RACE-049`, `PYDEVOPS-002`): ops pins moved, the shared restore check and mutation gate replace local copies, and dependencies are upgraded in place of Dependabot PR #252.
- `v1.6.0` (`RACE-045`): PRs #239 (guardrails 1.23.0, ops pins), #251 (review fixes, change feed, backups), and the release PR (`build(web)` overrides for the minimatch and qs advisories, `APP-HTTP-006` deviation). The ruleset now requires `policy / policy`, `migration / roundtrip`, `browser / e2e`, and `image-guard / guard`.
- `feature-review-fixes` (`RACE-042`, `RACE-044`): `fix(api)` for the commit-time change feed, redirect and per-host memory bounds, prefill limits and budget, approval locking, the price-sort cursor, security headers, key checks, PII screening, pinned extensions and indexes; `feat(api)` for the merged change's distance map; `test(api)` for the Claude wire format.
- `feature-guardrails-1-23`: `chore(scaffold)` to 1.23.0, `docs(issues)` adopting the ops issues, `ci(python)` to pydevops 4.1.0, `ci` to commondevops v6.33.0 and containerdevops 6.27.0, `ci(web)` to nodedevops 1.11.0, `ci(mutation)`, and `ci(local)`.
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

*Last updated: 2026-12-24 — wave 9 is done and shipped as v1.9.0. RACE-037 (login), RACE-053 (next Python and Node lines), RACE-054 (TypeScript hold), and RACE-056-T2 (old names, in 2.0.0) are open.*
