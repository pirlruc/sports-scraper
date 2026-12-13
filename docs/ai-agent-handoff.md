# AI Agent Handoff

Living snapshot for the next agent. The authored backlog is [`docs/issues.yml`](docs/issues.yml). Guardrails are the `docs/guardrails` submodule. Do not copy either file here.

## Delivery status

| Item | Status |
|------|--------|
| RACE-001 Bootstrap | Code, Compose, callers, and issue sync are on `feature-wave-1`. Milestone `Wave 1` exists. Epics RACE-001 through RACE-006 are synced |
| RACE-002 Schema | Alembic migration, integer cents, `event_sources` |
| RACE-003 Ingestion | Safe HTTP, ATRP, StopAndGo, islands YAML. Events sync at 06:00 Europe/Lisbon under advisory lock `814001`. Results sync hourly under `814002`, only for events that ended within 14 days, and stop per event after a checksum is unchanged for 24 hours |
| RACE-004 API | Public reads, `X-API-Key` on tracked routes and admin sync (`202`), `api/openapi.json` |
| RACE-005 Web | Explorer sends district, month, enrollment, certification, and distance/elevation sliders. Detail has the distance facts, enrollment timeline, results tab, and GPX elevation preview. Calendar lists opening-soon and closing-this-week. Playwright: 1 passed |
| RACE-006 Tracker | Alias matcher, watchlist form, and `/tracked/:id` summary dashboard. The operator key stays in `sessionStorage` |

## Commands / CI

```sh
sh scripts/check-ci-local.sh
```

That script starts `api/docker-compose.test.yml`, checks coverage and radon numbers against `docs/guardrails/*/profile.thresholds.yml`, runs the API gates, regenerates `web/src/api/schema.d.ts` and diffs it, runs the web gates inside the Node 24 image, builds both images, checks the API image against `image_max_size_mb`, starts the root Compose stack, dumps and restores Postgres, and runs Playwright. `.github/workflows/ops.yml` calls commondevops `v6.19.0` doc-verify, ignore-horizon, workflow-policy, and required. Weekly mutation workflows read `mutation_score_min` from the matching profile. They are not pull-request gates.

Last green local run: `sh scripts/check-ci-local.sh` passed on 2026-12-13, including pytest 56 passed at 99.25% coverage and Playwright 1 passed. GitHub CI runs pytest inside the pydevops container, so tests probe `127.0.0.1` and then `host.docker.internal`. `api/docker-compose.test.yml` publishes `54330` on every interface for that path. The root Compose file still binds `127.0.0.1` only.

## Known pitfalls

- The host Node is 22. Web typecheck, lint, and coverage run in `node:24-bookworm-slim`. `rollup@4.71.0` has no tarball, so `web/package.json` overrides Rollup to 4.70.2. Vite is 6.4.6 because 6.4.1 fails `npm audit --audit-level=high`.
- `web-lint` needs `api-lint` and its `if` includes `!cancelled()` plus `needs.api-lint.result == 'success'`. containerdevops 6.16.0 keys concurrency on `dockerfile`, and both jobs pass `Dockerfile`, so a parallel start cancels the API lint job.
- Python CI pulls private `ghcr.io/pirlruc/ci-lint` and `ghcr.io/pirlruc/ci-python`. Those packages list this repo under Manage Actions access. `gitleaks detect` scans history, so `.gitleaks.toml` allowlists the synthetic fixture key `test-api-key-0123456789`.
- pydevops `pip-audit` scans its own virtualenv before the app lock. `uvx pip-audit` against the exported `api` lock on 2026-12-13 reported no known vulnerabilities, and `filelock` is absent from `api/uv.lock`. Job 5 still reports 4 high and 26 medium from the pydevops environment (`filelock` 4.2.1). Do not edit `ops/pydevops` unless asked. Do not ignore the findings here.
- The High any-expression gate is under 1 per 1k SLOC. After removing the explicit `Any` annotations, `uv run mypy . --exclude '(\.devops|\.venv|docs/guardrails)' --any-exprs-report` from `api/` reports 95 Any expressions (was 143) and 99.00% any-expr coverage. Density stays above 1 per 1k. The remaining expressions are inferred, mostly in `routes.py`, `adapters.py`, and `prose.py`. Do not cast through `Any` and do not lower `strictness_level`. Pull request 30 stays open until this row and the vulnerability row are green.
- Local `scripts/check-ci-local.sh` typechecks `src` only. GitHub mypy, pylint, and radon include `tests` and `alembic`. Reproduce mypy with `uv run mypy . --exclude '(\.devops|\.venv|docs/guardrails)'` from `api/`.
- Virtualenv console scripts keep the build-stage interpreter path. Compose and the image command use `python -m alembic` and `python -m uvicorn`.
- `pdfplumber` pulled pdfium, Pillow, and cryptography over the 300 MB image cap. Text extraction uses `pypdf`.
- The worker reads `job_ticks` and must start after migrations. Compose waits for the API healthcheck.
- `API_KEY=change-me` makes the API exit. The local script exports a test key. Do not commit a `.env`.
- Leaflet under jsdom leaves timers. The web test script passes `--test-force-exit` after the coverage report.
- nginx runs as user `nginx` with its pid and temp paths under `/tmp`.

## Suggested next work

- Decide whether to change pydevops so `pip-audit` reads the consumer lock, and whether the High any-expression density can be met without a deviation. Pull request 30 is not merged while Job 5 is red. Issue status in `docs/issues.yml` stays open until that merge.
- Let the weekly mutation workflows run. Stryker mutates `filters.ts`, `session.ts`, `bounds.ts`, `gpx.ts`, and `windows.ts`. The floor is `mutation_score_min` from the node profile.
- Add the remaining source adapters. Their ids already skip with `AdapterNotImplemented`.

## Recent history

- `feature-wave-1` holds wave 1 plus the wave 2 worker schedule, explorer and detail UI, ops caller, and threshold reads. Pull request 30 is open. Local `sh scripts/check-ci-local.sh` passed.

*Last updated: 2026-12-13 — wave 2 schedule, UI, and CI callers. Job 5 still blocks the merge.*
