# AI Agent Handoff

Living snapshot for the next agent. The authored backlog is [`docs/issues.yml`](docs/issues.yml). Guardrails are the `docs/guardrails` submodule. Do not copy either file here.

## Delivery status

| Item | Status |
|------|--------|
| RACE-001 Bootstrap | Merged to `main` in pull request 30. Milestone `Wave 1` exists |
| RACE-002 Schema | Alembic migration, integer cents, `event_sources` |
| RACE-003 Ingestion | Safe HTTP, ATRP, islands YAML. Stop and Go is a skip: terms clause 11.2 f) forbids scrapers. Events sync at 06:00 Europe/Lisbon under advisory lock `814001`. Results hosts `results.stopandgo.pro` and `resultados.stopandgo.pro` are denied. There is no results job |
| RACE-004 API | Public reads, `X-API-Key` on tracked routes and admin sync (`202`), `api/openapi.json` |
| RACE-005 Web | Explorer sends district, month, enrollment, certification, and distance/elevation sliders. Detail has the distance facts, enrollment timeline, results tab, and GPX elevation preview. Calendar lists opening-soon and closing-this-week. Playwright: 1 passed |
| RACE-006 Tracker | Alias matcher, watchlist form, and `/tracked/:id` summary dashboard. The operator key stays in `sessionStorage` |

## Commands / CI

```sh
sh scripts/check-ci-local.sh
```

That script starts `api/docker-compose.test.yml`, checks the gitlink pins and the coverage numbers, runs the API gates, regenerates `web/src/api/schema.d.ts` and diffs it, runs the web gates inside the Node 24 image, builds both images, checks the API image against `image_max_size_mb`, starts the root Compose stack, dumps and restores Postgres, and runs Playwright. `.github/workflows/ops.yml` calls commondevops `v6.19.0` for docs, ignore-horizon, workflow-policy, pins, scaffold, threshold drift, suppressions, and required. `security.yml` calls dependency review, CodeQL, and Scorecard. `images.yml` lints, builds, scans, and smokes the stack on containerdevops `6.16.2`, and publishes signed images only from a release. Weekly mutation workflows read `mutation_score_min` from the matching profile. They are not pull-request gates.

Last green local run: `sh scripts/check-ci-local.sh` passed on 2026-12-13, including Playwright 1 passed. GitHub CI on pull request 30 (run 49922890263) passed Job 5 after the branch-coverage tests and the pydevops 3.11.4 pin. GitHub CI runs pytest inside the pydevops container, so tests probe `127.0.0.1` and then `host.docker.internal`. `api/docker-compose.test.yml` publishes `54330` on every interface for that path. The root Compose file still binds `127.0.0.1` only. Job 5 measures coverage with `--cov=.` from `api/`, so local pytest must use the same scope.

## Known pitfalls

- The host Node is 22. Web typecheck, lint, and coverage run in `node:24-bookworm-slim`. `rollup@4.71.0` has no tarball, so `web/package.json` overrides Rollup to 4.70.2. Vite is 6.4.6 because 6.4.1 fails `npm audit --audit-level=high`.
- `web-lint` and `api-lint` run in parallel. containerdevops 6.16.2 includes the working directory in the lint concurrency group.
- Python CI pulls private `ghcr.io/pirlruc/ci-lint` and `ghcr.io/pirlruc/ci-python`. Those packages list this repo under Manage Actions access. `gitleaks detect` scans history, so `.gitleaks.toml` allowlists the synthetic fixture key `test-api-key-0123456789`.
- pydevops 3.11.4 audits the consumer lock (`uv export --frozen` then `pip-audit -r`) when `uv.lock` is present. `ci.yml` pins `7fa606a1fea58cd82dd221a0befe37925bac22a5`.
- The High any-expression gate is under 1 per 1k SLOC. One `Any` remains: `TestClient.request` in `api/tests/callapi.py`. Do not cast through `Any` and do not lower `strictness_level`.
- `scripts/check-ci-local.sh` runs mypy, radon, and the any-expression density check on `api/` the way Job 2 and Job 5 do, excluding `.venv`, `.devops`, and `docs/guardrails`. The local density counter is a non-blank non-comment line count. CI uses cloc.
- Virtualenv console scripts keep the build-stage interpreter path. Compose and the image command use `python -m alembic` and `python -m uvicorn`.
- `pdfplumber` pulled pdfium, Pillow, and cryptography over the 300 MB image cap. Text extraction uses `pypdf`.
- The worker reads `job_ticks` and must start after migrations. Compose waits for the API healthcheck.
- `API_KEY=change-me` makes the API exit. The local script exports a test key. Do not commit a `.env`.
- Leaflet under jsdom leaves timers. The web test script passes `--test-force-exit` after the coverage report.
- The demo seeder refreshes its enrollment window on startup. A persisted Compose volume otherwise keeps a close date outside the calendar's seven-day window, and Playwright treats the empty list as hidden.
- The OpenAPI breaking check runs `scripts/openapi-diff.sh` from this repo. commondevops does not check out `scripts_ref`. The first pull request against a `main` that already has `api/openapi.json` fails with exit 127 until that script is present.
- nginx runs as user `nginx` with its pid and temp paths under `/tmp`.
- `images.yml` does not build on a pull request. The API image fails dockle `DKL-DI-0005` on the `python:3.13-slim` `apt-get dist-clean` layer. The web image pin is `nginx:1.30-alpine` `83cc137be609` (about 8 days old on 2026-12-18). That image still fails dockle `CIS-DI-0010` on `KEY_SHA512` in the upstream layer. The reusable dockle script does not take a caller ignore. Build, scan, and publish run on a release.

## Suggested next work

- `v0.1.0` is the annotated tag on `70a3bf0`. Schema v2 is on `main` through pull request 49.
- Pull request 96 is merged at `9e268e8`. RACE-007 through RACE-013 are in `docs/issues.yml`.
- Pull request 97 is merged at `dcda4cc`. The results contract is in `api/README.md`.
- Pull request 98 is merged at `e76577b`. The month grid, near-me, and concelho list are on `main`.
- Pull request 99 is merged at `52c7261`. The web image pins nginx 1.30-alpine.
- A site is collected only when its terms or privacy policy allow copying event fields. ATRP now prefers iCal, then one detail page, and stops at 30 list pages. The source record is `docs/sources.md`.
- RACE-009-T5 and RACE-009-T6 are done. RACE-005-T2, RACE-005-T3, and RACE-005-T4 stay open.
- `v0.2.0` waits on containerdevops CDO-DOCKLE-002. Dockle still fails the official nginx and Python layers. The Azores and Madeira are not in the CAOP collection.

## Recent history

- Source record in `docs/sources.md`. Portugal Running returns to a skip because it has no terms-of-use page. World's Marathons, Recorde Pessoal, Trilho Perdido, and A Minha Corrida are not collected.
- Pull request 99 merged to `main` (`52c7261`): source-terms pass and the nginx 1.30-alpine pin. The Portugal Running parser from that pull request was withdrawn when the no-terms rule was confirmed.
- Pull request 98 merged to `main` (`e76577b`): month grid, near-me, and the concelho list.
- Pull request 97 merged to `main` (`dcda4cc`): the results contract names the athlete component.
- Pull request 96 merged to `main` (`9e268e8`): wave 3 epics RACE-007 through RACE-013.
- Pull request 60 merged to `main` (`fa92d7f`): shared pin, security, image, and release workflows.

*Last updated: 2026-12-18 — ATRP prefers iCal. docs/sources.md links the clauses that forbid copying. v0.2.0 waits on dockle.*
