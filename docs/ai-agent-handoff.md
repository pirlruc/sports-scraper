# AI Agent Handoff

Living snapshot for the next agent. The authored backlog is [`docs/issues.yml`](docs/issues.yml). Guardrails are the `docs/guardrails` submodule. Do not copy either file here.

## Delivery status

| Item | Status |
|------|--------|
| Wave 1 (`RACE-001`–`RACE-005`) | Done. `RACE-006` (athlete watchlist) rejected and superseded by `RACE-014` zero-PII scope |
| Wave 3 (`RACE-007`–`RACE-013`) | Done (`RACE-011` rejected/superseded by `RACE-014`) |
| Wave 4 (`RACE-014`–`RACE-020`) | Done. Zero-PII catalog v1.0.0, change feed, batch sync, moderated submissions, 308 CAOP centroids, Tier 1A/1B adapters, server-side LLM enrichment, Tailwind UI overhaul + `/ops` + `/submit`, ops workflow repins, and `v1.0.0` release |

## Commands / CI

```sh
sh scripts/check-ci-local.sh
```

Runs test Postgres, pin/threshold/policy/suppression/scaffold/caller checks, API gates (`ruff`, `mypy`, `pylint`, `interrogate`, `import-linter`, `bandit`, `any-exprs`, `radon`, `pytest` with 95% branch coverage, `pip-audit`), OpenAPI & TypeScript client drift, web gates (`tsc`, `eslint`, `knip`, Node unit tests with 95% line/branch coverage) in `node:24-bookworm-slim`, API/Web Docker builds, Compose stack smoke (`migrate` init + `api` + `worker` + `web`), Postgres dump/restore, and desktop + mobile Playwright + `@axe-core/playwright` (20 tests).

Pinned reusable workflows:
- `commondevops`: `v6.20.1` (`b42163fe5b4b922f545fb1811d0397ac1d70af08`)
- `containerdevops`: `6.17.1` (`0932e93c135aff3a2fc90c358cd45a8cdbc13f4a`) — PR image build + scan enabled (`CDO-DOCKLE-002` resolved upstream `apt-get dist-clean` and nginx `KEY_SHA512`)
- `pydevops`: `3.11.4` (`7fa606a1fea58cd82dd221a0befe37925bac22a5`)
- `nodedevops`: `1.4.0` (`7b21c748677de117970eaf8dfdc06b0c2c7fcc48`)

## Known pitfalls

- Host Node may be 22; web checks run inside `node:24-bookworm-slim`. `rollup` is overridden to `4.70.2` and Vite pinned to `6.4.6` for `npm audit`.
- `pydevops` Job 5 enforces **branch-only coverage >= 95%**, `radon` max CC <= 8, avg MI >= 60 / min MI >= 40, and mypy `any-exprs < 1.0` per 1k `cloc` SLOC. Never use `del param`, `json.loads()`, or `= Field(...)` without default (`Annotated[T, Field(...)]` keeps 0 `Any`s).
- `web/nginx.conf` CSP includes `http://127.0.0.1:8000 http://localhost:8000` in `connect-src` for local Compose + Playwright cross-port calls.
- Operator API key on `/ops` is strictly in-memory (`web/src/session.ts`); never reintroduce `sessionStorage` or `localStorage` persistence for secrets.
- `scripts/openapi-diff.sh` honors `APP-HTTP-004` major-version bump exemptions when `info.version` major increments.
- `api/Dockerfile` runs as UID 10001 with `CACHE_DIR=/tmp/sports-cache` so GPX elevation caching works under a read-only rootfs.
- Live multi-discipline event pages (e.g. road + walk sharing `10 km` / `21.1 km`) are disambiguated in `pipeline_children.py` and DB upserts in `pipeline.py`/`worker.py` run inside `session.begin_nested()` savepoints so one bad row cannot poison the worker session.
- `trilhoperdido.com` and `recordepessoal.pt` can exceed Docker Desktop's 5s DNS resolver timeout (`[Errno -3] Try again`); `lap2go`, `miutmadeira`, and `fpatletismo` live HTML currently yield 0 deterministic drafts without site-specific HTML selectors or LLM enrichment enabled.

## Suggested next work

- Tune deterministic HTML selectors (or enable server-side LLM enrichment) for `lap2go`, `atrp`, `miutmadeira`, `fpatletismo`, plus municipality extraction from `xistarca` titles/details and per-distance sub-discipline classification.
- Monitor weekly scheduled runs (`security.yml` Scorecard, `mutation-node.yml` StrykerJS) and live Tier 1A worker syncs.
- Build the separate Team & Athlete service consuming `GET /api/v1/events?ids=...&updated_since=...` and `GET /api/v1/events/changes`.

## Recent history

- Wave 4 PRs #122–#127 merged to `main`: zero-PII v1.0.0 catalog schema & API, backend/HTTP/Compose hardening, Tier 1A/1B sources + server-side LLM enrichment, Tailwind explorer overhaul, and detail/calendar/map/agenda/ops/submit views with 20 Playwright + axe-core checks.
- Ops repins (`commondevops v6.20.1`, `containerdevops 6.17.1`, `nodedevops 1.4.0`), PR image build+scan re-enabled, backlog reconciled, and `v1.0.0` / `v1.0.1` released.
- Live Docker scrape fix: disambiguated duplicate `normalized_name` distances per event, extracted `pipeline_windows.py`, and isolated per-event/detail/job DB writes with SQLAlchemy savepoints.

*Last updated: 2026-12-19 — Live Docker scrape verified; duplicate-distance & savepoint fix applied.*
