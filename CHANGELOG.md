# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Changed

- The worker runs a full sync every 48 hours and a refresh of near events every 24 hours. `SYNC_INTERVAL_HOURS` and `REFRESH_INTERVAL_HOURS` change that. It was daily and every 6 hours.
- The worker sends `If-None-Match` and reuses the stored body on a 304.
- Compose passes the `LLM_*`, `SCRAPER_PRIVATE_NONCOMMERCIAL`, delay, and interval settings to the worker.

### Fixed

- A response other than 200 fails the run. Its body is no longer parsed as a calendar.
- Subdomains of a denied host are denied, and `cronosport.pt` is now on the list.
- An unreachable robots.txt, or one that answers 429 or 5xx, refuses the host for 30 minutes. Robots redirects are followed and `Crawl-delay` is honoured up to 60 seconds.

## [1.0.1] - 2026-12-18

### Fixed

- Configured distroless multi-arch `verify_command` in `images.yml` (`/usr/local/bin/python --version` and `/usr/sbin/nginx -v`) so signed `linux/amd64` + `linux/arm64` GHCR publishing verifies without `/bin/true`.
- Switched `release.yml` supply-chain job to a digest-pinned public GHCR Ubuntu image so tag releases attach SBOMs without private package access.

## [1.0.0] - 2026-12-18

### Breaking Changes

- Focused `sports-scraper` on the zero-PII Portuguese running and trail running event catalog. Removed `race_results`, `result_links`, `historical_event_stats`, `tracked_entities`, `/api/v1/results/*`, `/api/v1/tracked/*`, and the `/tracked` web route (owned by the separate Team & Athlete component).
- Unified `has_results` / `has_results_link` filters into `has_results_link` and bumped OpenAPI `info.version` to `1.0.0`.

### Added

- Event metadata (`guia_do_atleta_url`, `news_url`, `results_published_at`, `coords_precision`, `series_key`), full distance attributes (`start_datetime`, `max_altitude_m`, `surface_type`, `course_map_url`, `max_participants`, `is_active`), and multi-tier pricing windows with `federated_price_cents` and `insurance_cents`.
- `event_changes` table and `GET /api/v1/events/changes?since=...&event_ids=...` feed for downstream notifications.
- Batch UUID and incremental sync parameters (`ids=`, `updated_since=`) on `GET /api/v1/events`.
- Moderated community race submissions (`POST /api/v1/submissions`, `/api/v1/admin/submissions*`) and `/api/v1/admin/runs`.
- Complete 308 Portuguese municipality centroids (Mainland Portugal, Madeira, and Azores) with alias normalization.
- Tier 1A calendar adapters (`atrp`, `islands`, `lap2go`, `trilhoperdido`, `recordepessoal`, `xistarca`, `fpatletismo`), opt-in Tier 1B adapters gated by `SCRAPER_PRIVATE_NONCOMMERCIAL=true`, full modality and sub-discipline classification, and hash-cached server-side LLM structured extraction with offline evaluation.
- Overhauled Tailwind web explorer with responsive mobile filter drawer, live facet counts, toggle-off chips, debounced inputs, month-navigation calendar, clustered municipality map popups, upgraded detail & SVG elevation chart, batch `/agenda`, `/prazos`, memory-only `/ops` status dashboard, and `/submit` form.

### Fixed

- Eliminated N+1 queries and full-table scans in `present.py`, `health.py`, and `pipeline_status.py`; added PostgreSQL GIN/B-tree indexes.
- Soft-deactivated removed distances instead of hard-deleting them, properly tracked `ScrapeRun.events_seen`/`events_new` and `Event.source_count`, reused a single SQLAlchemy engine in the worker, and separated Alembic migrations into a Compose init service.
- Hardened `SafeClient` with streaming `body_limit_bytes` enforcement, strict `http`/`https` URL validation, DNS IP pinning, `DENY_HOSTS` on `robots.txt`, TDM opt-out detection, rate limiting on elevation/admin endpoints, and nginx security headers.

## [0.1.0] - 2026-12-16

### Added

- API and web app for a calendar of road and trail running events in Portugal.
- PostgreSQL schema, scheduled ingestion, OpenAPI response models, and a generated web client.
