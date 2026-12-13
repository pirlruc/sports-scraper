# AI Agent Handoff

Living snapshot for the next agent. The authored backlog is [`docs/issues.yml`](docs/issues.yml). Guardrails are the `docs/guardrails` submodule. Do not copy either file here.

## Delivery status

| Item | Status |
|------|--------|
| RACE-001 Bootstrap | Code, Compose, callers, and issue sync are on `feature-wave-1`. Milestone `Wave 1` exists. Epics RACE-001 through RACE-006 are synced |
| RACE-002 Schema | Alembic migration, integer cents, `event_sources` |
| RACE-003 Ingestion | Safe HTTP, ATRP, StopAndGo, islands YAML, worker advisory lock `814001` |
| RACE-004 API | Public reads, `X-API-Key` on tracked routes and admin sync (`202`), `api/openapi.json` |
| RACE-005 Web | Generated client, pt-PT explorer, calendar, map. Playwright: 1 passed |
| RACE-006 Tracker | Alias matcher and watchlist form. The operator key stays in `sessionStorage` |

## Commands / CI

```sh
sh scripts/check-ci-local.sh
```

That script starts `api/docker-compose.test.yml`, runs the API gates, then the web gates inside the Node 24 image, builds both images, checks the API image is at or under 300 MiB, starts the root Compose stack, dumps and restores Postgres, and runs Playwright. Weekly mutation workflows are `.github/workflows/mutation-python.yml` and `.github/workflows/mutation-node.yml`. They are not pull-request gates.

Last green local run: API pytest 37 passed, 96.10% branch coverage; web 97.41% lines and 98.06% branches; API image `275362565` bytes; `pg_dump`/`pg_restore` `27126` bytes; Playwright 1 passed.

## Known pitfalls

- The host Node is 22. Web typecheck, lint, and coverage run in `node:24-bookworm-slim`. `rollup@4.71.0` has no tarball, so `web/package.json` overrides Rollup to 4.70.2. Vite is 6.4.6 because 6.4.1 fails `npm audit --audit-level=high`.
- `web-lint` needs `api-lint`. containerdevops 6.16.0 keys concurrency on `dockerfile`, and both jobs pass `Dockerfile`, so a parallel start cancels the API lint job.
- Python CI pulls private `ghcr.io/pirlruc/ci-lint` and `ghcr.io/pirlruc/ci-python`. A new repo gets `manifest unknown` until it is added under each package's Manage Actions access with Read. There is no API for that list.
- Virtualenv console scripts keep the build-stage interpreter path. Compose and the image command use `python -m alembic` and `python -m uvicorn`.
- `pdfplumber` pulled pdfium, Pillow, and cryptography over the 300 MB image cap. Text extraction uses `pypdf`.
- The worker reads `job_ticks` and must start after migrations. Compose waits for the API healthcheck.
- `API_KEY=change-me` makes the API exit. The local script exports a test key. Do not commit a `.env`.
- Leaflet under jsdom leaves timers. The web test script passes `--test-force-exit` after the coverage report.
- nginx runs as user `nginx` with its pid and temp paths under `/tmp`.

## Suggested next work

- Let the weekly mutation workflows run and raise the mutated path list if the score is above 70.
- Add the remaining source adapters. Their ids already skip with `AdapterNotImplemented`.

## Recent history

- `feature-wave-1` holds the wave 1 calendar: API, web, Compose, and the synced `Wave 1` issues. Pull request 30 is open. GitHub Actions is not green until `pirlruc/sports-scraper` can pull the private `ci-lint` and `ci-python` images.

*Last updated: 2026-12-13 — Vite 6.4.6, container lint serialized, Python CI blocked on GHCR Actions access.*
